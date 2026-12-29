"""Daily Plan service: the only code that writes tasks."""
import json
from datetime import date, datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.models.daily_plan import (DpAgentRun, DpPerson, DpPlan, DpRole, DpRoleProfile, DpTask,
                                   DpTaskEvent)
from app.models.user import User
from app.services.audit_service import record_audit_log
from app.services.daily_plan import clock, notify, sync

PRIORITIES = ("low", "medium", "high")
STATUS_LABEL = {"assigned": "Assigned", "started": "Started", "progress": "In Progress",
                "blocked": "Blocked", "completed": "Completed"}
OVERLOAD = 1.10


def fail(detail: str, code: int = 400):
    raise HTTPException(status_code=code, detail=detail)


def audit(db, actor, action: str, entity: str, entity_id: int, name: str = None, details=None):
    record_audit_log(db, f"dp_{entity}", action, actor.user, entity_id, name, details, commit=False)


# ---------------------------------------------------------------- people and roles

def current_profile(db: Session, role_id: int) -> Optional[DpRoleProfile]:
    return (db.query(DpRoleProfile).filter(DpRoleProfile.role_id == role_id)
            .order_by(DpRoleProfile.version.desc()).first())


def is_active(db: Session, person: DpPerson) -> bool:
    """Active here and still backed by an approved login account."""
    user = db.get(User, person.user_id) if person.user_id else None
    return bool(person.active and user and user.is_approved)


def capacity(db: Session, person: DpPerson) -> float:
    if person.daily_capacity_hours:
        return person.daily_capacity_hours
    profile = current_profile(db, person.role_id) if person.role_id else None
    return profile.default_daily_hours if profile else 7.0


def assigned_hours(db: Session, person_id: int, day: date, include_drafts: bool = True) -> float:
    states = ("published", "draft") if include_drafts else ("published",)
    rows = (db.query(DpTask.estimate_h).join(DpPlan)
            .filter(DpTask.person_id == person_id, DpPlan.date == day, DpTask.state.in_(states)))
    return round(sum(r[0] for r in rows), 2)


def eligible(db: Session, person_id: int, team_id: int) -> DpPerson:
    person = db.get(DpPerson, person_id)
    if person is None or person.team_id != team_id:
        fail("That person is not in this team.")
    if not is_active(db, person):
        fail(f"{person.name} is inactive and cannot be given tasks.")
    return person


def role_warning(db: Session, person: DpPerson, task_type: Optional[str]) -> Optional[str]:
    profile = current_profile(db, person.role_id) if person.role_id else None
    allowed = json.loads(profile.allowed_task_types) if profile else []
    if task_type and allowed and task_type.lower() not in [a.lower() for a in allowed]:
        role = db.get(DpRole, person.role_id)
        return f"'{task_type}' is not an allowed task type for {role.name}."
    return None


# ---------------------------------------------------------------- events

def latest_events(db: Session, task_ids) -> dict:
    """task_id -> {'status': event, 'last': event}."""
    out = {}
    ids = list(task_ids)
    for start in range(0, len(ids), 500):
        for e in (db.query(DpTaskEvent).filter(DpTaskEvent.task_id.in_(ids[start:start + 500]))
                  .order_by(DpTaskEvent.id)):
            slot = out.setdefault(e.task_id, {"status": None, "last": None})
            slot["last"] = e
            if e.kind in STATUS_LABEL:
                slot["status"] = e
    return out


def add_event(db: Session, task: DpTask, kind: str, actor, comment: str = None, pct: int = None) -> DpTaskEvent:
    e = DpTaskEvent(task_id=task.id, kind=kind, pct=pct, comment=(comment or "").strip() or None,
                    actor_user_id=actor.user.id, actor_name=actor.name, at=clock.now())
    db.add(e)
    db.flush()
    return e


def task_view(db: Session, task: DpTask, events: dict = None) -> dict:
    events = events if events is not None else latest_events(db, [task.id])
    slot = events.get(task.id, {})
    status_event = slot.get("status")
    status = status_event.kind if status_event else None
    person = db.get(DpPerson, task.person_id)
    plan = db.get(DpPlan, task.plan_id)
    return {
        "id": task.id, "plan_id": task.plan_id, "plan_date": plan.date.isoformat(), "team_id": plan.team_id,
        "person_id": task.person_id, "person_name": person.name, "title": task.title,
        "description": task.description, "done_when": task.done_when, "task_type": task.task_type,
        "estimate_h": task.estimate_h, "due_at": clock.iso(task.due_at), "priority": task.priority,
        "source_quote": task.source_quote, "source_note_id": task.source_note_id,
        "agent_run_id": task.agent_run_id, "state": task.state, "edited": task.edited,
        "carried_from_task_id": task.carried_from_task_id, "carry_count": task.carry_count,
        "status": status, "status_label": STATUS_LABEL.get(status, "Draft"),
        "blocker": status_event.comment if status == "blocked" else None,
        "last_update": clock.iso(slot["last"].at) if slot.get("last") else None,
        "overdue": bool(task.state == "published" and status != "completed" and task.due_at < clock.now()),
    }


# ---------------------------------------------------------------- plans and tasks

def get_plan(db: Session, team_id: int, day: date, create: bool = False) -> Optional[DpPlan]:
    plan = db.query(DpPlan).filter(DpPlan.team_id == team_id, DpPlan.date == day).first()
    if plan is None and create:
        # Two people saving at once must not collide on (team, date).
        insert = (postgresql if db.get_bind().dialect.name == "postgresql" else sqlite).insert
        db.execute(insert(DpPlan).values(team_id=team_id, date=day, status="draft")
                   .on_conflict_do_nothing(index_elements=["team_id", "date"]))
        plan = db.query(DpPlan).filter(DpPlan.team_id == team_id, DpPlan.date == day).one()
    return plan


def open_plan(db: Session, plan: DpPlan):
    if plan.status == "closed":
        fail("This day is closed. Carry unfinished work to another day instead.", 409)


def record_edit(db: Session, task: DpTask, actor, action: str, before: dict = None, after: dict = None):
    """Keeps what the manager changed in an AI draft."""
    if not task.agent_run_id:
        return
    run = db.get(DpAgentRun, task.agent_run_id)
    edits = json.loads(run.edits_json or "[]")
    edits.append({"task_id": task.id, "action": action, "before": before, "after": after,
                  "by": actor.name, "at": clock.iso(clock.now())})
    run.edits_json = json.dumps(edits, default=str)


def create_task(db: Session, plan: DpPlan, actor, data: dict) -> DpTask:
    open_plan(db, plan)
    person = eligible(db, data["person_id"], plan.team_id)
    title, done_when = (data.get("title") or "").strip(), (data.get("done_when") or "").strip()
    if not title or not done_when:
        fail("A task needs a title and a completion condition.")
    due = clock.to_utc(data["due_at"]) if data.get("due_at") else clock.end_of_work(plan.date)
    task = DpTask(
        plan_id=plan.id, person_id=person.id, title=title[:300], done_when=done_when,
        description=data.get("description"), task_type=data.get("task_type") or None,
        estimate_h=data["estimate_h"], due_at=due, priority=data.get("priority") or "medium",
        source_note_id=data.get("source_note_id"), source_quote=data.get("source_quote"),
        agent_run_id=data.get("agent_run_id"), carried_from_task_id=data.get("carried_from_task_id"),
        carry_count=data.get("carry_count", 0), state="draft", created_by=actor.name,
    )
    db.add(task)
    db.flush()
    audit(db, actor, "CREATE", "task", task.id, task.title, {"plan_id": plan.id, "person_id": person.id})
    return task


EDITABLE = ("person_id", "title", "description", "done_when", "task_type", "estimate_h", "due_at", "priority")


def update_task(db: Session, task: DpTask, actor, changes: dict) -> DpTask:
    plan = db.get(DpPlan, task.plan_id)
    open_plan(db, plan)
    if task.state == "removed":
        fail("This task was removed.", 409)
    before, after = {}, {}
    for key in EDITABLE:
        if key not in changes or (changes[key] is None and key not in ("description", "task_type")):
            continue
        value = changes[key]
        if key == "person_id":
            eligible(db, value, plan.team_id)
        elif key == "due_at":
            value = clock.to_utc(value)
        elif key in ("title", "done_when"):
            value = value.strip()
            if not value:
                fail("A task needs a title and a completion condition.")
        if getattr(task, key) != value:
            before[key], after[key] = getattr(task, key), value
            setattr(task, key, value)
    if not after:
        return task
    task.edited = True
    action = "moved" if "person_id" in after else "edited"
    record_edit(db, task, actor, action, before, after)
    audit(db, actor, "UPDATE", "task", task.id, task.title, {"before": before, "after": after})
    db.flush()
    if task.state == "published":
        add_event(db, task, "changed", actor, "Changed: " + ", ".join(sorted(after)))
        person = db.get(DpPerson, task.person_id)
        stamp = clock.now().isoformat()
        if "person_id" in after:
            previous = db.get(DpPerson, before["person_id"])
            notify.notify(db, [previous.user_id], "manager_update", f"Moved off your list: {task.title}",
                          f"moved-off:{task.id}:{stamp}", task_id=task.id)
        notify.notify(db, [person.user_id], "manager_update", f"Task updated: {task.title}",
                      f"updated:{task.id}:{stamp}", task_id=task.id)
        sync.queue_push(db, task)
    return task


def remove_task(db: Session, task: DpTask, actor):
    """Drafts are deleted; published tasks are kept (history) and marked removed."""
    open_plan(db, db.get(DpPlan, task.plan_id))
    record_edit(db, task, actor, "deleted", {"title": task.title, "person_id": task.person_id})
    audit(db, actor, "DELETE", "task", task.id, task.title, {"state": task.state})
    if task.state == "draft":
        db.delete(task)
    else:
        task.state = "removed"
        add_event(db, task, "removed", actor)
        notify.notify(db, [db.get(DpPerson, task.person_id).user_id], "manager_update",
                      f"Task removed: {task.title}", f"removed:{task.id}", task_id=task.id)
        sync.queue_push(db, task)
    db.flush()


def load_warnings(db: Session, plan: DpPlan, person_ids=None) -> list:
    """Overload warnings for everyone on the plan, or only for `person_ids`."""
    out = []
    ids = {r[0] for r in db.query(DpTask.person_id).filter(DpTask.plan_id == plan.id, DpTask.state != "removed")}
    if person_ids is not None:
        ids &= set(person_ids)
    for person_id in ids:
        person = db.get(DpPerson, person_id)
        hours, cap = assigned_hours(db, person_id, plan.date), capacity(db, person)
        if hours > cap * OVERLOAD + 1e-9:
            out.append(f"{person.name} has {hours:g} h planned against a capacity of {cap:g} h.")
    return sorted(out)


def publish(db: Session, plan: DpPlan, actor, task_ids=None, acknowledge_overload: bool = False) -> dict:
    """Manager approval. Publishing the same tasks again changes nothing."""
    open_plan(db, plan)
    query = db.query(DpTask).filter(DpTask.plan_id == plan.id, DpTask.state == "draft")
    if task_ids is not None:
        query = query.filter(DpTask.id.in_(task_ids))
    drafts = query.all()
    if not drafts:
        return {"published": 0, "warnings": load_warnings(db, plan)}
    for task in drafts:
        eligible(db, task.person_id, plan.team_id)
    warnings = load_warnings(db, plan, {t.person_id for t in drafts})
    if warnings and not acknowledge_overload:
        raise HTTPException(status_code=409, detail="Over capacity: " + " ".join(warnings))

    count, people = 0, set()
    stamp = clock.now()
    for task in drafts:
        claimed = (db.query(DpTask).filter(DpTask.id == task.id, DpTask.state == "draft")
                   .update({"state": "published", "published_at": stamp}, synchronize_session=False))
        if not claimed:
            continue
        db.refresh(task)
        add_event(db, task, "assigned", actor)
        person = db.get(DpPerson, task.person_id)
        people.add(person.user_id)
        notify.notify(db, [person.user_id], "assigned", f"New task: {task.title}", f"assigned:{task.id}",
                      body=f"Done when: {task.done_when}", task_id=task.id)
        sync.queue_push(db, task)
        count += 1
    plan.status, plan.approved_by, plan.approved_at = "approved", actor.name, stamp
    notify.notify(db, people, "plan_published", f"Your plan for {plan.date.isoformat()} is published",
                  f"plan:{plan.id}:{stamp.isoformat()}")
    audit(db, actor, "PUBLISH", "plan", plan.id, plan.date.isoformat(),
          {"task_ids": [t.id for t in drafts], "overload_acknowledged": bool(warnings)})
    db.flush()
    return {"published": count, "warnings": warnings}


def set_status(db: Session, task: DpTask, actor, kind: str, comment: str = None, pct: int = None):
    plan = db.get(DpPlan, task.plan_id)
    if task.state != "published":
        fail("Only published tasks can be updated.", 409)
    if plan.status == "closed":
        fail("This day is closed.", 409)
    if kind == "blocked" and not (comment or "").strip():
        fail("Say what is blocking the task.")
    if kind == "comment" and not (comment or "").strip():
        fail("Write a comment first.")
    e = add_event(db, task, kind, actor, comment, 100 if kind == "completed" else pct)
    person = db.get(DpPerson, task.person_id)
    bosses = [u for u in notify.supervisors(db, plan.team_id) if u != actor.user.id]
    if kind == "blocked":
        notify.notify(db, bosses, "blocked", f"{person.name} is blocked: {task.title}", f"blocked:{e.id}",
                      body=e.comment, task_id=task.id)
    elif kind == "completed":
        notify.notify(db, bosses, "completed", f"{person.name} completed: {task.title}",
                      f"completed:{e.id}", task_id=task.id)
    if person.user_id != actor.user.id:
        notify.notify(db, [person.user_id], "manager_update", f"{actor.name} updated: {task.title}",
                      f"update:{e.id}", body=e.comment, task_id=task.id)
    if kind != "comment":
        sync.queue_push(db, task)
    return e


# ---------------------------------------------------------------- roll-up

def summary(db: Session, plan: DpPlan) -> dict:
    tasks = db.query(DpTask).filter(DpTask.plan_id == plan.id).all()
    published = [t for t in tasks if t.state == "published"]
    events = latest_events(db, [t.id for t in published])
    views = [task_view(db, t, events) for t in published]
    carried = {r[0] for r in db.query(DpTask.carried_from_task_id)
               .filter(DpTask.carried_from_task_id.in_([t.id for t in published]))}
    unfinished = [v for v in views if v["status"] != "completed"]
    brief = lambda v: {"task_id": v["id"], "title": v["title"], "person": v["person_name"],
                       "status": v["status_label"], "blocker": v["blocker"], "carry_count": v["carry_count"],
                       "carried": v["id"] in carried}
    return {
        "date": plan.date.isoformat(), "assigned": len(views), "completed": len(views) - len(unfinished),
        "completed_tasks": [brief(v) for v in views if v["status"] == "completed"],
        "unfinished_tasks": [brief(v) for v in unfinished],
        "blocked_tasks": [brief(v) for v in unfinished if v["status"] == "blocked"],
        "unpublished_drafts": sum(1 for t in tasks if t.state == "draft"),
    }


def close(db: Session, plan: DpPlan, actor) -> dict:
    if plan.status != "approved":
        fail("Only a published, open day can be closed.", 409)
    result = summary(db, plan)
    plan.status, plan.closed_by, plan.closed_at = "closed", actor.name, clock.now()
    plan.summary_json = json.dumps(result)
    audit(db, actor, "CLOSE", "plan", plan.id, plan.date.isoformat(),
          {"assigned": result["assigned"], "completed": result["completed"]})
    db.flush()
    return result


def carry_over(db: Session, plan: DpPlan, actor, task_ids: list, to_date: date) -> list:
    """Unfinished tasks become *drafts* on a later day; a task can be carried only once."""
    if plan.status != "closed":
        fail("Close the day before carrying work forward.", 409)
    if to_date <= plan.date:
        fail("Choose a later date.")
    target = get_plan(db, plan.team_id, to_date, create=True)
    open_plan(db, target)
    events = latest_events(db, task_ids)
    created = []
    for task_id in task_ids:
        old = db.get(DpTask, task_id)
        if old is None or old.plan_id != plan.id or old.state != "published":
            fail("That task is not part of this day.")
        status = events.get(task_id, {}).get("status")
        if status is not None and status.kind == "completed":
            continue
        if db.query(DpTask.id).filter(DpTask.carried_from_task_id == old.id).first():
            continue
        new = create_task(db, target, actor, {
            "person_id": old.person_id, "title": old.title, "description": old.description,
            "done_when": old.done_when, "task_type": old.task_type, "estimate_h": old.estimate_h,
            "priority": old.priority, "source_note_id": old.source_note_id, "source_quote": old.source_quote,
            "carried_from_task_id": old.id, "carry_count": old.carry_count + 1,
        })
        add_event(db, old, "carried", actor, f"Carried to {to_date.isoformat()}")
        created.append(new)
    return created
