"""OD Intelligence endpoints: ask, wait in the queue, review, and act on an approved answer."""
import json
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.ai import documents, engine, training
from app.models.od_training import Training, Upload
from app.ai.agents import AGENTS, OPTIONAL_INPUT
from app.models.marketing import Brand, CONTENT_TYPES, PLATFORMS, ContentEvent, ContentItem
from app.models.od import Project, ProjectTask
from app.models.od_ai import AiJob, AiPreference
from app.models.user import User
from app.models.work import PRIORITIES, WorkTask
from app.routers.od_projects import involved, leads
from app.routers.od_records import _bad, _deny, current, visible
from app.services.marketing_access import marketing_rights
from app.services.od_access import Who, audit, holders, notify

router = APIRouter(prefix="/os/ai", tags=["OD Intelligence"])

LIMITS = {
    "my_day": int(os.getenv("OD_AI_USER_DAILY", "20")), "my_week": int(os.getenv("OD_AI_USER_WEEKLY", "100")),
    "org_day": int(os.getenv("OD_AI_ORG_DAILY", "200")), "org_week": int(os.getenv("OD_AI_ORG_WEEKLY", "1000")),
    "waiting": int(os.getenv("OD_AI_MAX_WAITING", "2")),
}


def staff(who: Who = Depends(current)) -> Who:
    if not who.staff:
        _deny("OD Intelligence is for team members.")
    return who


def _starts():
    """Today's and this week's first moment (server's local time), as stored UTC."""
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    utc = lambda d: d.astimezone(timezone.utc).replace(tzinfo=None)
    return utc(midnight), utc(midnight - timedelta(days=midnight.weekday()))


def usage(who: Who) -> dict:
    day, week = _starts()
    counted = who.db.query(AiJob).filter(AiJob.status.in_(("waiting", "running", "done")), AiJob.taught.isnot(True))
    mine = counted.filter(AiJob.user_id == who.user.id)
    return {"my_day": mine.filter(AiJob.created_at >= day).count(), "my_week": mine.filter(AiJob.created_at >= week).count(),
            "org_day": counted.filter(AiJob.created_at >= day).count(),
            "org_week": counted.filter(AiJob.created_at >= week).count(),
            "waiting": mine.filter(AiJob.status == "waiting").count()}


def _row(who: Who, job: AiJob) -> dict:
    ahead = (who.db.query(AiJob).filter(AiJob.status.in_(("waiting", "running")), AiJob.id < job.id).count()
             if job.status == "waiting" else 0)
    return {"id": job.id, "agent": job.agent, "skill": job.skill, "scope": job.scope, "input": job.input,
            "status": job.status, "output": job.output, "error": job.error, "sources": job.sources, "ahead": ahead,
            "thread_id": job.thread_id or job.id, "knowledge": job.knowledge, "rating": job.rating,
            "review": job.review, "revision": job.revision, "review_note": job.review_note, "applied": job.applied,
            "mine": job.user_id == who.user.id, "by": job.user.username,
            "reviewer": job.reviewer.username if job.reviewer else None,
            "can_review": _can_decide(who, job), "created_at": job.created_at.isoformat() + "Z"}


def _can_decide(who, job):
    return (job.status == "done" and job.review != "approved" and engine.may_review(who, job.agent)
            and engine.scope_allowed(who, job.agent, job.scope)
            and (who.admin or (job.user_id != who.user.id and job.review == "submitted")))


def _job(who: Who, job_id: int, owner=False) -> AiJob:
    job = who.db.get(AiJob, job_id)
    mine = job and job.user_id == who.user.id
    # other people's requests stay private until they send them for review
    shared = job and job.review and engine.may_review(who, job.agent) and engine.scope_allowed(who, job.agent, job.scope)
    if not job or not (mine or (shared and not owner)):
        raise HTTPException(status_code=404, detail="Request not found")
    return job


@router.get("/status")
def status(who: Who = Depends(staff)):
    agents = {key: {"name": a["name"], "scope": a["scope"], "skills": a["skills"]}
              for key, a in AGENTS.items() if engine.may_use(who, key)}
    preference = who.db.get(AiPreference, who.user.id)
    projects = [p for p in who.db.query(Project) if involved(who, p)]
    folders = sorted({r.data.get("folder") for r in visible(who, "document") if r.data.get("folder")}
                     | {"Ciinzo", "OD AI Hub", "Academy"})
    return {"folders": folders, "admin": who.admin,
            "engine": engine.engine_state(), "model": engine.MODEL, "agents": agents, "usage": usage(who), "limits": LIMITS,
            "preference": preference.text if preference else "",
            "brands": [{"id": b.id, "name": b.name} for b in who.db.query(Brand).order_by(Brand.id)] if "marketing" in agents else [],
            "projects": [{"id": p.id, "name": p.name, "can_lead": leads(who, p)} for p in projects],
            "can_review": any(engine.may_review(who, k) for k in AGENTS),
            "platforms": PLATFORMS, "content_types": CONTENT_TYPES}


class AskIn(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    agent: str
    skill: str
    scope: str = Field("", max_length=40)
    input: str = Field("", max_length=2000)
    knowledge: str = Field("", max_length=100)
    thread_id: Optional[int] = None      # set to continue a chat
    task_id: Optional[int] = None
    upload_id: Optional[int] = None


@router.post("/jobs", status_code=201)
def ask(body: AskIn, who: Who = Depends(staff)):
    if body.agent not in AGENTS or body.skill not in AGENTS[body.agent]["skills"]:
        _bad("No such agent.")
    if not engine.may_use(who, body.agent):
        _deny("Your role doesn't include this agent.")
    if not engine.scope_allowed(who, body.agent, body.scope):
        _deny("You can't use that brand or project here.")
    if body.agent == "marketing" and not body.scope:
        _bad("Choose the brand.")
    if body.skill == "progress" and not body.scope:
        _bad("Choose the project.")
    text = body.input.strip()
    task = who.db.get(Training, body.task_id) if body.task_id else None
    if body.task_id and not (task and task.kind == "task" and task.active):
        _bad("That task isn't available.")
    if body.upload_id:
        doc = who.db.get(Upload, body.upload_id)
        if not doc or doc.user_id != who.user.id:
            _bad("Attach the file again.")
    if (body.task_id or body.upload_id) and body.agent != "trained":
        _bad("Files and taught tasks belong to the trained assistant.")
    if body.task_id and not body.upload_id:
        _bad("Attach the document for this task.")
    if not text and not body.upload_id and body.skill not in OPTIONAL_INPUT and f"{body.skill}:{body.agent}" not in OPTIONAL_INPUT:
        _bad("Write what you need.")
    if body.thread_id:
        first = who.db.get(AiJob, body.thread_id)
        if not first or first.user_id != who.user.id or (first.thread_id or first.id) != first.id:
            _bad("That chat isn't yours.")
        if (first.agent, first.scope) != (body.agent, body.scope):
            _bad("Start a new chat to change the agent, brand or project.")
    again = who.db.query(AiJob).filter_by(user_id=who.user.id, request_id=body.request_id).first()
    if again:
        return _row(who, again)
    job = AiJob(request_id=body.request_id, user_id=who.user.id, agent=body.agent, skill=body.skill,
                scope=body.scope, task_id=body.task_id, upload_id=body.upload_id, input=text, knowledge=body.knowledge.strip() or None, thread_id=body.thread_id)
    who.db.add(job)
    who.db.flush()          # takes the write lock, so the count below includes this request and nobody slips past
    found_without_model = (body.agent == "trained" and not body.upload_id) or training.search(who.db, text, body.agent)[0] >= training.SURE \
        and (body.agent, body.skill) in training.DIRECT
    used = usage(who)
    messages = {"my_day": "You have used today's requests.", "my_week": "You have used this week's requests.",
                "org_day": "The team has used today's requests.", "org_week": "The team has used this week's requests.",
                "waiting": "Wait for your earlier requests to finish."}
    for key, message in messages.items():
        if used[key] > LIMITS[key] and not found_without_model:
            who.db.rollback()
            raise HTTPException(status_code=429, detail=message)
    job.thread_id = job.thread_id or job.id
    if body.upload_id and not body.task_id:      # the words may name a taught task
        match, named = training.search(who.db, text, "trained", "task")
        if named is not None and match >= training.SURE:
            job.task_id = named.id
    if job.task_id:
        who.db.get(Training, job.task_id).used += 1
    found = None if body.upload_id else training.reply(who.db, job.agent, job.skill, text, who.user.id)
    if found:       # taught answers are instant and don't use up the daily limit
        job.output, job.sources = found
        job.status, job.taught, job.finished_at = "done", True, datetime.utcnow()
    who.db.commit()
    return _row(who, job)


class RatingIn(BaseModel):
    rating: int = Field(ge=-1, le=1)


@router.post("/jobs/{job_id}/rating")
def rate(job_id: int, body: RatingIn, who: Who = Depends(staff)):
    job = _job(who, job_id, owner=True)
    job.rating = body.rating or None
    who.db.commit()
    return _row(who, job)


@router.post("/attach", status_code=201)
def attach(file: UploadFile = File(...), who: Who = Depends(staff)):
    """Keeps the text of a PDF, Word or text file so a chat can work on it."""
    raw = file.file.read(documents.MAX_BYTES + 1)
    if len(raw) > documents.MAX_BYTES:
        _bad("The file is larger than 10 MB.")
    try:
        text, pages = documents.extract(file.filename or "", raw)
    except Exception:
        _bad("That file couldn't be read. Use a PDF, Word or text file without a password.")
    if not text:
        _bad("No text was found. A scanned or photographed page can't be read.")
    doc = Upload(user_id=who.user.id, name=(file.filename or "file")[:200], pages=pages, text=text)
    who.db.add(doc)
    who.db.flush()
    for old in who.db.query(Upload).filter(Upload.user_id == who.user.id).order_by(Upload.id.desc()).offset(10):
        who.db.delete(old)
    who.db.commit()
    return {"id": doc.id, "name": doc.name, "pages": doc.pages, "words": len(text.split())}


@router.get("/tasks-taught")
def taught_tasks(who: Who = Depends(staff)):
    rows = who.db.query(Training).filter(Training.kind == "task", Training.active.is_(True)).order_by(Training.question)
    return [{"id": t.id, "name": t.question} for t in rows]


@router.get("/dataset")
def dataset(who: Who = Depends(staff)):
    """Approved work as JSON lines, for evaluating or fine-tuning a model elsewhere."""
    if not who.admin:
        _deny()
    rows = who.db.query(AiJob).filter(AiJob.review == "approved").order_by(AiJob.id)
    lines = [json.dumps({"agent": j.agent, "skill": j.skill, "prompt": j.input, "answer": j.revision}, ensure_ascii=False)
             for j in rows]
    audit(who.db, who.user, f"Exported {len(lines)} approved examples", "ai")
    who.db.commit()
    return Response("\n".join(lines), media_type="application/x-ndjson",
                    headers={"Content-Disposition": 'attachment; filename="approved-examples.jsonl"'})


@router.get("/jobs")
def my_jobs(who: Who = Depends(staff)):
    rows = who.db.query(AiJob).filter(AiJob.user_id == who.user.id).order_by(AiJob.id.desc()).limit(150)
    return [_row(who, j) for j in rows]


@router.get("/review")
def to_review(who: Who = Depends(staff)):
    rows = who.db.query(AiJob).filter(AiJob.review == "submitted").order_by(AiJob.id).limit(200)
    return [_row(who, j) for j in rows if _can_decide(who, j)]


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: int, who: Who = Depends(staff)):
    _job(who, job_id, owner=True)
    changed = (who.db.query(AiJob).filter(AiJob.id == job_id, AiJob.status == "waiting")
               .update({"status": "cancelled"}, synchronize_session=False))
    who.db.commit()
    if not changed:
        _bad("It has already started.")
    return {"ok": True}


class TextIn(BaseModel):
    text: str = Field("", max_length=8000)


@router.post("/jobs/{job_id}/submit")
def submit(job_id: int, body: TextIn, who: Who = Depends(staff)):
    job = _job(who, job_id, owner=True)
    if job.status != "done" or job.review == "approved":
        _bad("There is nothing to send.")
    job.revision, job.review, job.review_note = body.text.strip() or job.output, "submitted", None
    reviewers = [i for p in AGENTS[job.agent]["review"] for i in holders(who.db, p)]
    notify(who.db, who.user, reviewers, f"sent an AI draft for review: {job.input[:60]}", "/os/ai?tab=review")
    who.db.commit()
    return _row(who, job)


class ReviewIn(TextIn):
    approve: bool
    note: str = Field("", max_length=1000)


@router.post("/jobs/{job_id}/review")
def review(job_id: int, body: ReviewIn, who: Who = Depends(staff)):
    job = _job(who, job_id)
    if not _can_decide(who, job):
        _deny("Someone else with review rights has to decide this.")
    job.review = "approved" if body.approve else "rejected"
    job.revision = body.text.strip() or job.revision or job.output   # the correction becomes the example
    job.review_note, job.reviewer_id = body.note.strip() or None, who.user.id
    notify(who.db, who.user, [job.user_id], f"{job.review} your AI draft: {job.input[:60]}", "/os/ai")
    audit(who.db, who.user, f"AI draft {job.id} {job.review}", "ai", job.id)
    who.db.commit()
    return _row(who, job)


class PreferenceIn(BaseModel):
    text: str = Field("", max_length=600)


@router.put("/preference")
def save_preference(body: PreferenceIn, who: Who = Depends(staff)):
    row = who.db.get(AiPreference, who.user.id) or AiPreference(user_id=who.user.id)
    row.text = body.text.strip()
    who.db.add(row)
    who.db.commit()
    return {"ok": True}


# ------------------------------------------------- actions: only when the person confirms, with their own rights

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    priority: str = "medium"
    assignee_id: Optional[int] = None


class TasksIn(BaseModel):
    tasks: List[TaskIn] = Field(min_length=1, max_length=12)


def _claim(who: Who, job: AiJob, what: str):
    """Marks the job as used, in one statement, so a double click can't act twice."""
    if job.status != "done":
        _bad("The answer isn't ready.")
    changed = (who.db.query(AiJob).filter(AiJob.id == job.id, AiJob.applied.is_(None))
               .update({"applied": what}, synchronize_session=False))
    if not changed:
        _bad("This has already been added.")


@router.post("/jobs/{job_id}/tasks")
def create_tasks(job_id: int, body: TasksIn, who: Who = Depends(staff)):
    job = _job(who, job_id, owner=True)
    if job.skill not in ("tasks", "assign", "onboarding"):
        _bad("This answer isn't a task list.")
    project = None
    if job.scope.startswith("project:"):
        project = who.db.get(Project, int(job.scope.split(":")[1]))
        if not project or not leads(who, project):
            _deny("Only the project lead or a project manager can add tasks to it.")
    if any(t.priority not in PRIORITIES for t in body.tasks):
        _bad("Priority must be low, medium or high.")
    members = {m.user_id for m in project.members} if project else set()
    for t in body.tasks:
        if not t.assignee_id or t.assignee_id == who.user.id:
            continue
        person = who.db.get(User, t.assignee_id)
        if not person or not person.is_approved:
            _bad("Choose a person.")
        if project and t.assignee_id not in members:
            _bad("Choose someone on the project.")
        if not project and not (who.has("hr.manage") or who.has("projects.manage")):
            _deny("Only HR or a project manager can give tasks to others here.")
    _claim(who, job, f"{len(body.tasks)} tasks")
    for t in body.tasks:
        task = WorkTask(title=t.title.strip(), priority=t.priority, created_by_id=who.user.id,
                        assignee_id=t.assignee_id or (None if project else who.user.id))
        notify(who.db, who.user, [task.assignee_id], f"gave you a task: {task.title}", "/work?tab=mine")
        if project:
            project.cards.append(ProjectTask(task=task, number=project.next_number))
            project.next_number += 1
        else:
            who.db.add(task)
    audit(who.db, who.user, f"Created {len(body.tasks)} tasks from AI draft {job.id}", "ai", job.id)
    who.db.commit()
    return {"created": len(body.tasks)}


class ContentFromAi(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    platform: str = "Instagram"
    content_type: str = "Post"
    text: Optional[str] = Field(None, max_length=8000)


@router.post("/jobs/{job_id}/content")
def add_to_calendar(job_id: int, body: ContentFromAi, who: Who = Depends(staff)):
    job = _job(who, job_id, owner=True)
    if job.agent != "marketing" or not job.scope.startswith("brand:"):
        _bad("Only marketing drafts go to the content calendar.")
    if "marketing.create" not in marketing_rights(who.db, who.user):
        _deny()
    if body.platform not in PLATFORMS or body.content_type not in CONTENT_TYPES:
        _bad("Choose a platform and content type.")
    _claim(who, job, "content draft")
    text = (body.text or job.revision or job.output).strip()
    item = ContentItem(brand_id=int(job.scope.split(":")[1]), title=body.title.strip(), platform=body.platform,
                       content_type=body.content_type, status="draft", created_by_id=who.user.id, brief=job.input,
                       caption=None if job.skill == "hashtags" else text, hashtags=text[:2000] if job.skill == "hashtags" else None)
    item.history.append(ContentEvent(user_id=who.user.id, action="Created from an AI draft"))
    who.db.add(item)
    who.db.commit()
    return {"id": item.id}
