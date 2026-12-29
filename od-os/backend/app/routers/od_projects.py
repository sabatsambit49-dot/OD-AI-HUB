"""Projects: team, milestones, sprints and a Kanban board built on the ordinary work tasks."""
from datetime import date
from typing import List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.models import od as m
from app.models.user import User
from app.models.work import ORGANISATIONS, PRIORITIES, WorkTask
from app.routers.od_records import _bad, _deny, current
from app.services.od_access import Who, audit, notify

router = APIRouter(prefix="/os/projects", tags=["OD OS projects"])


def _one(value, allowed):
    if value not in allowed:
        raise ValueError(f"Must be one of: {', '.join(allowed)}")
    return value


class ProjectIn(BaseModel):
    key: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9]{1,7}$")
    name: str = Field(min_length=1, max_length=150)
    organisation: str
    description: Optional[str] = Field(None, max_length=8000)
    status: str = "planning"
    priority: str = "medium"
    lead_id: Optional[int] = None
    member_ids: List[int] = []
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    budget: Optional[int] = Field(None, ge=0, le=1_000_000_000)
    repo_url: Optional[str] = Field(None, max_length=500)

    _o = field_validator("organisation")(lambda v: _one(v, ORGANISATIONS))
    _s = field_validator("status")(lambda v: _one(v, m.PROJECT_STATUSES))
    _p = field_validator("priority")(lambda v: _one(v, PRIORITIES))

    @field_validator("repo_url")
    def _link(cls, v):
        if v and urlparse(v).scheme not in ("http", "https"):
            raise ValueError("Links must start with http:// or https://")
        return v or None


class CardIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=8000)
    priority: str = "medium"
    due_date: Optional[date] = None
    assignee_id: Optional[int] = None
    reviewer_id: Optional[int] = None
    estimate_hours: Optional[int] = Field(None, ge=0, le=10000)
    sprint_id: Optional[int] = None
    milestone_id: Optional[int] = None

    _p = field_validator("priority")(lambda v: _one(v, PRIORITIES))


class ColumnIn(BaseModel):
    column: str

    _c = field_validator("column")(lambda v: _one(v, m.BOARD))


class MilestoneIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: Optional[date] = None
    done: bool = False


class SprintIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    goal: Optional[str] = Field(None, max_length=500)
    start_date: Optional[date] = None
    end_date: Optional[date] = None


def involved(who: Who, p) -> bool:
    return who.has("projects.manage") or p.lead_id == who.user.id or any(x.user_id == who.user.id for x in p.members)


def leads(who: Who, p) -> bool:
    return who.has("projects.manage") or p.lead_id == who.user.id


def _project(who, project_id, lead=False):
    p = who.db.get(m.Project, project_id)
    if not p or not involved(who, p):
        raise HTTPException(status_code=404, detail="Project not found")
    if lead and not leads(who, p):
        _deny("Only the project lead or a project manager can do that.")
    return p


def _summary(who, p):
    columns = [c.board_column for c in p.cards]
    return {"id": p.id, "key": p.key, "name": p.name, "organisation": p.organisation, "description": p.description,
            "status": p.status, "priority": p.priority, "lead_id": p.lead_id, "lead": p.lead.username if p.lead else None,
            "start_date": p.start_date, "due_date": p.due_date, "repo_url": p.repo_url,
            "budget": p.budget if leads(who, p) else None,
            "members": [{"id": x.user_id, "username": x.user.username} for x in p.members],
            "tasks_total": len(columns), "tasks_done": columns.count("completed"), "can_lead": leads(who, p)}


@router.get("")
def projects(who: Who = Depends(current)):
    rows = who.db.query(m.Project).order_by(m.Project.id.desc())
    return {"projects": [_summary(who, p) for p in rows if involved(who, p)], "can_create": who.has("projects.manage")}


def _person(db: Session, user_id):
    if user_id and not (db.get(User, user_id) and Who(db, db.get(User, user_id)).staff):
        _bad("Choose people who are in a team.")


def _save(who, p, body: ProjectIn):
    clash = who.db.query(m.Project).filter(m.Project.key == body.key.upper()).first()
    if clash and clash.id != p.id:
        raise HTTPException(status_code=409, detail="Another project already uses that short code.")
    if body.start_date and body.due_date and body.due_date < body.start_date:
        _bad("The deadline can't be before the start.")
    ids = set(body.member_ids) | ({body.lead_id} if body.lead_id else set())
    for user_id in ids:
        _person(who.db, user_id)
    for key, value in body.model_dump(exclude={"member_ids", "key"}).items():
        setattr(p, key, value)
    p.key = body.key.upper()
    have = {x.user_id for x in p.members}
    p.members[:] = [x for x in p.members if x.user_id in ids] + [m.ProjectMember(user_id=i) for i in ids - have]
    who.db.add(p)
    who.db.flush()
    notify(who.db, who.user, ids - have, f"added you to the project {p.name}", f"/os/projects/{p.id}")
    audit(who.db, who.user, f"Saved project {p.name}", "project", p.id)
    who.db.commit()
    return _summary(who, p)


@router.post("", status_code=201)
def add_project(body: ProjectIn, who: Who = Depends(current)):
    if not who.has("projects.manage"):
        _deny()
    return _save(who, m.Project(next_number=101), body)


@router.put("/{project_id}")
def edit_project(project_id: int, body: ProjectIn, who: Who = Depends(current)):
    return _save(who, _project(who, project_id, lead=True), body)


def _card(who, p, c):
    t = c.task
    mine = who.user.id in (t.assignee_id, c.reviewer_id)
    return {"id": c.id, "code": f"{p.key}-{c.number}", "title": t.title, "description": t.description,
            "priority": t.priority, "due_date": t.due_date, "column": c.board_column, "assignee_id": t.assignee_id,
            "assignee": t.assignee.username if t.assignee else None, "reviewer_id": c.reviewer_id,
            "estimate_hours": c.estimate_hours, "sprint_id": c.sprint_id, "milestone_id": c.milestone_id,
            "can_move": leads(who, p) or mine}


@router.get("/{project_id}")
def project(project_id: int, who: Who = Depends(current)):
    p = _project(who, project_id)
    return {**_summary(who, p), "cards": [_card(who, p, c) for c in p.cards],
            "milestones": [{"id": x.id, "title": x.title, "due_date": x.due_date, "done": bool(x.done)} for x in p.milestones],
            "sprints": [{"id": x.id, "name": x.name, "goal": x.goal, "start_date": x.start_date, "end_date": x.end_date}
                        for x in p.sprints]}


def _check_card(who, p, body: CardIn):
    team = {x.user_id for x in p.members}
    for user_id in (body.assignee_id, body.reviewer_id):
        if user_id and user_id not in team:
            _bad("Choose someone on this project.")
    if body.sprint_id and body.sprint_id not in {s.id for s in p.sprints}:
        _bad("That sprint belongs to another project.")
    if body.milestone_id and body.milestone_id not in {s.id for s in p.milestones}:
        _bad("That milestone belongs to another project.")


@router.post("/{project_id}/cards", status_code=201)
def add_card(project_id: int, body: CardIn, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    _check_card(who, p, body)
    task = WorkTask(title=body.title, description=body.description, priority=body.priority, due_date=body.due_date,
                    assignee_id=body.assignee_id, created_by_id=who.user.id)
    card = m.ProjectTask(task=task, number=p.next_number, reviewer_id=body.reviewer_id,
                         estimate_hours=body.estimate_hours, sprint_id=body.sprint_id, milestone_id=body.milestone_id)
    p.next_number += 1
    p.cards.append(card)
    who.db.flush()
    notify(who.db, who.user, [body.assignee_id], f"gave you {p.key}-{card.number}: {body.title}", f"/os/projects/{p.id}")
    who.db.commit()
    return _card(who, p, card)


def _find(p, card_id):
    card = next((c for c in p.cards if c.id == card_id), None)
    if not card:
        raise HTTPException(status_code=404, detail="Task not found")
    return card


@router.put("/{project_id}/cards/{card_id}")
def edit_card(project_id: int, card_id: int, body: CardIn, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    card = _find(p, card_id)
    _check_card(who, p, body)
    if body.assignee_id != card.task.assignee_id:
        notify(who.db, who.user, [body.assignee_id], f"gave you {p.key}-{card.number}: {body.title}", f"/os/projects/{p.id}")
    for key in ("title", "description", "priority", "due_date", "assignee_id"):
        setattr(card.task, key, getattr(body, key))
    for key in ("reviewer_id", "estimate_hours", "sprint_id", "milestone_id"):
        setattr(card, key, getattr(body, key))
    who.db.commit()
    return _card(who, p, card)


@router.post("/{project_id}/cards/{card_id}/move")
def move_card(project_id: int, card_id: int, body: ColumnIn, who: Who = Depends(current)):
    p = _project(who, project_id)
    card = _find(p, card_id)
    if not _card(who, p, card)["can_move"]:
        _deny("Only the person doing it, its reviewer or the lead can move it.")
    boss = leads(who, p) or card.reviewer_id == who.user.id
    if body.column == "completed" and card.reviewer_id and not boss:
        _deny("The reviewer has to complete this one.")
    card.column = body.column
    card.task.status = "done" if body.column == "completed" else "todo" if body.column in ("backlog", "todo") else "in_progress"
    card.task.completed_at = card.task.completed_at or __import__("datetime").datetime.utcnow() if body.column == "completed" else None
    if body.column == "review":
        notify(who.db, who.user, [card.reviewer_id or p.lead_id], f"wants a review of {p.key}-{card.number}", f"/os/projects/{p.id}")
    audit(who.db, who.user, f"{p.key}-{card.number} -> {body.column}", "project", p.id)
    who.db.commit()
    return _card(who, p, card)


@router.delete("/{project_id}/cards/{card_id}", status_code=204)
def delete_card(project_id: int, card_id: int, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    card = _find(p, card_id)
    task = card.task
    p.cards.remove(card)
    who.db.flush()
    who.db.delete(task)
    who.db.commit()


@router.post("/{project_id}/milestones", status_code=201)
def add_milestone(project_id: int, body: MilestoneIn, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    p.milestones.append(m.Milestone(title=body.title, due_date=body.due_date, done=int(body.done)))
    who.db.commit()
    return {"ok": True}


@router.put("/{project_id}/milestones/{item_id}")
def edit_milestone(project_id: int, item_id: int, body: MilestoneIn, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    item = next((x for x in p.milestones if x.id == item_id), None) or _bad("Milestone not found")
    item.title, item.due_date, item.done = body.title, body.due_date, int(body.done)
    who.db.commit()
    return {"ok": True}


@router.post("/{project_id}/sprints", status_code=201)
def add_sprint(project_id: int, body: SprintIn, who: Who = Depends(current)):
    p = _project(who, project_id, lead=True)
    if body.start_date and body.end_date and body.end_date < body.start_date:
        _bad("The sprint can't end before it starts.")
    p.sprints.append(m.Sprint(**body.model_dump()))
    who.db.commit()
    return {"ok": True}
