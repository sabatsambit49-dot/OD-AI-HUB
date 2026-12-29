"""Team Daily Plan API. Every route checks access on the server (services/daily_plan/access.py)."""
import datetime as dt
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.routing import APIRoute
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.models.audit_log import AuditLog
from app.models.daily_plan import (DpAgentRun, DpJob, DpManagerNote, DpNotification, DpPerson, DpPlan,
                                   DpRole, DpTask, DpTaskEvent, DpTeam)
from app.models.user import User
from app.schemas import daily_plan as s
from app.services.daily_plan import clock, metrics, notify, planner, plans, sync, worker
from app.services.daily_plan.access import Actor, deny, get_actor
from app.services.daily_plan.plans import audit, fail

class ConflictRoute(APIRoute):
    """Two identical saves at the same moment: the loser gets a clear 409, not a server error."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def wrapped(request: Request):
            try:
                return await handler(request)
            except IntegrityError:
                raise HTTPException(status_code=409, detail="That was just saved by someone else. Refresh and check.")

        return wrapped


router = APIRouter(prefix="/daily-plan", tags=["Team Daily Plan"], route_class=ConflictRoute)
PROFILE_LISTS = ("responsibilities", "allowed_task_types", "typical_tasks", "tools", "done_rules", "not_this_role")


def _get(db: Session, model, row_id: int):
    row = db.get(model, row_id)
    if row is None:
        fail("Not found.", 404)
    return row


def _staff(actor: Actor):
    if actor.level is None:
        deny("Your account has not been added to a team.")


def _supervisor(actor: Actor):
    if actor.level not in ("owner", "manager", "lead"):
        deny()


def _owner_or_manager(actor: Actor):
    if actor.level not in ("owner", "manager"):
        deny("Only the owner or a manager can do that.")


def _visible_teams(db: Session, actor: Actor) -> list:
    teams = db.query(DpTeam).order_by(DpTeam.name).all()
    own = actor.person.team_id if actor.person else None
    return [t for t in teams if actor.sees_team(t.id) or t.id == own]


def _scope(db: Session, actor: Actor, team_id: Optional[int]):
    """(team ids, person filter) for progress and trends."""
    _staff(actor)
    if actor.level == "member":
        if team_id not in (None, actor.person.team_id):
            deny("You can only see your own tasks.")
        return ([actor.person.team_id] if actor.person.team_id else []), actor.person.id
    if team_id is not None:
        actor.need_view(team_id)
        return [team_id], None
    return [t.id for t in db.query(DpTeam) if actor.sees_team(t.id)], None


def team_view(t: DpTeam, actor: Actor) -> dict:
    return {"id": t.id, "name": t.name, "manager_person_id": t.manager_person_id,
            "lead_person_id": t.lead_person_id, "lead_can_plan": t.lead_can_plan, "active": t.active,
            "can_view": actor.sees_team(t.id), "can_plan": actor.plans_team(t.id),
            "can_manage": actor.manages_team(t.id)}


def person_view(db: Session, p: DpPerson, contact: bool = False) -> dict:
    role = db.get(DpRole, p.role_id) if p.role_id else None
    out = {"id": p.id, "name": p.name, "team_id": p.team_id, "role_id": p.role_id,
           "role_name": role.name if role else None, "daily_capacity_hours": p.daily_capacity_hours,
           "capacity": plans.capacity(db, p), "access_level": p.access_level, "active": p.active,
           "eligible": plans.is_active(db, p)}
    if contact:
        user = db.get(User, p.user_id) if p.user_id else None
        out.update(user_id=p.user_id, username=user.username if user else None, phone=p.phone,
                   notify_email=p.notify_email)
    return out


@router.get("/me")
def me(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    return {
        "level": actor.level,
        "person": person_view(db, actor.person, contact=True) if actor.person else None,
        "teams": [team_view(t, actor) for t in _visible_teams(db, actor)] if actor.level else [],
        "today": clock.today().isoformat(), "timezone": settings.DAILY_PLAN_TIMEZONE,
        "ai_configured": planner.is_configured(), "email_configured": notify.email_configured(),
        "sync": "inbox" if sync.enabled() else "off",
        "unread": db.query(DpNotification).filter(DpNotification.user_id == actor.user.id,
                                                  DpNotification.read_at.is_(None)).count(),
    }


# ------------------------------------------------------------ roles

def _can_edit_role(db: Session, actor: Actor, role: DpRole) -> bool:
    if actor.is_owner or (actor.level == "manager" and role.created_by_user_id == actor.user.id):
        return True
    return bool(actor.managed and db.query(DpPerson.id).filter(
        DpPerson.role_id == role.id, DpPerson.team_id.in_(actor.managed)).first())


def role_view(db: Session, role: DpRole, actor: Actor) -> dict:
    profile = plans.current_profile(db, role.id)
    return {"id": role.id, "name": role.name, "manager_role_id": role.manager_role_id, "active": role.active,
            "can_edit": _can_edit_role(db, actor, role),
            "profile": None if profile is None else {
                "version": profile.version, "default_daily_hours": profile.default_daily_hours,
                **{k: json.loads(getattr(profile, k)) for k in PROFILE_LISTS}}}


def _unique_name(db: Session, model, name: str, current_id: int = None) -> tuple:
    name = " ".join(name.split())
    other = db.query(model).filter(model.name_key == name.lower()).first()
    if not name:
        fail("A name is required.")
    if other and other.id != current_id:
        fail(f"'{name}' already exists.", 409)
    return name, name.lower()


@router.get("/roles")
def list_roles(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _supervisor(actor)
    return [role_view(db, r, actor) for r in db.query(DpRole).order_by(DpRole.name)]


@router.post("/roles", status_code=201)
def create_role(body: s.RoleIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _owner_or_manager(actor)
    name, key = _unique_name(db, DpRole, body.name)
    role = DpRole(name=name, name_key=key, manager_role_id=body.manager_role_id, created_by_user_id=actor.user.id)
    db.add(role)
    db.flush()
    audit(db, actor, "CREATE", "role", role.id, name)
    db.commit()
    return role_view(db, role, actor)


@router.patch("/roles/{role_id}")
def update_role(role_id: int, body: s.RolePatch, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    role = _get(db, DpRole, role_id)
    if not _can_edit_role(db, actor, role):
        deny("You can only edit your own roles.")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("name"):
        role.name, role.name_key = _unique_name(db, DpRole, changes["name"], role.id)
    if "manager_role_id" in changes and changes["manager_role_id"] != role.id:
        role.manager_role_id = changes["manager_role_id"]
    if changes.get("active") is not None:
        role.active = changes["active"]
    audit(db, actor, "UPDATE", "role", role.id, role.name, changes)
    db.commit()
    return role_view(db, role, actor)


@router.put("/roles/{role_id}/profile")
def save_profile(role_id: int, body: s.ProfileIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    from app.models.daily_plan import DpRoleProfile
    role = _get(db, DpRole, role_id)
    if not _can_edit_role(db, actor, role):
        deny("You can only edit your own roles. Team leads can send a suggestion.")
    current = plans.current_profile(db, role_id)
    values = {k: json.dumps([x.strip() for x in getattr(body, k) if x.strip()]) for k in PROFILE_LISTS}
    profile = DpRoleProfile(role_id=role_id, version=(current.version if current else 0) + 1,
                            default_daily_hours=body.default_daily_hours, updated_by_user_id=actor.user.id, **values)
    db.add(profile)
    db.flush()
    audit(db, actor, "UPDATE", "role_profile", role_id, role.name, {"version": profile.version})
    db.commit()
    return role_view(db, role, actor)


@router.post("/roles/{role_id}/suggest")
def suggest_profile_change(role_id: int, body: s.TextIn, db: Session = Depends(get_db),
                           actor: Actor = Depends(get_actor)):
    _supervisor(actor)
    role = _get(db, DpRole, role_id)
    team_id = actor.person.team_id if actor.person else None
    recipients = notify.supervisors(db, team_id) if team_id else []
    stamp = clock.now().isoformat()
    notify.notify(db, recipients, "suggestion", f"Suggested change to the {role.name} profile",
                  f"suggest:{role.id}:{actor.user.id}:{stamp}", body=f"{actor.name}: {body.message}")
    audit(db, actor, "SUGGEST", "role_profile", role.id, role.name, {"message": body.message})
    db.commit()
    return {"sent": True}


# ------------------------------------------------------------ teams and people

@router.get("/accounts")
def linkable_accounts(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """Approved logins that are not yet linked to a team member (read from the existing users table)."""
    _owner_or_manager(actor)
    linked = {r[0] for r in db.query(DpPerson.user_id)}
    return [{"id": a["external_id"], "username": a["username"]}
            for a in sync.adapter.list_people(db) if a["external_id"] not in linked]


@router.get("/teams")
def list_teams(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _staff(actor)
    return [team_view(t, actor) for t in _visible_teams(db, actor)]


def _check_heads(db: Session, manager_id, lead_id):
    if manager_id is not None and _get(db, DpPerson, manager_id).access_level != "manager":
        fail("The team manager must be a person with manager access.")
    if lead_id is not None:
        _get(db, DpPerson, lead_id)


@router.post("/teams", status_code=201)
def create_team(body: s.TeamIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    if not actor.is_owner:
        deny("Only the owner can create teams.")
    name, key = _unique_name(db, DpTeam, body.name)
    _check_heads(db, body.manager_person_id, body.lead_person_id)
    team = DpTeam(name=name, name_key=key, manager_person_id=body.manager_person_id,
                  lead_person_id=body.lead_person_id, lead_can_plan=body.lead_can_plan)
    db.add(team)
    db.flush()
    audit(db, actor, "CREATE", "team", team.id, name)
    db.commit()
    return team_view(team, actor)


@router.patch("/teams/{team_id}")
def update_team(team_id: int, body: s.TeamPatch, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    team = _get(db, DpTeam, team_id)
    actor.need_manage(team_id)
    changes = body.model_dump(exclude_unset=True)
    if not actor.is_owner and ({"manager_person_id", "active"} & set(changes)):
        deny("Only the owner can change a team's manager or retire it.")
    _check_heads(db, changes.get("manager_person_id"), changes.get("lead_person_id"))
    if changes.get("lead_person_id") is not None and \
            db.get(DpPerson, changes["lead_person_id"]).team_id != team.id:
        fail("The team lead must be a member of the team.")
    if changes.get("name"):
        team.name, team.name_key = _unique_name(db, DpTeam, changes["name"], team.id)
    for key in ("manager_person_id", "lead_person_id"):
        if key in changes:
            setattr(team, key, changes[key])
    for key in ("lead_can_plan", "active"):
        if changes.get(key) is not None:
            setattr(team, key, changes[key])
    audit(db, actor, "UPDATE", "team", team.id, team.name, changes)
    db.commit()
    return team_view(team, actor)


@router.post("/teams/{team_id}/announce")
def announce(team_id: int, body: s.TextIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    actor.need_plan(team_id)
    users = [p.user_id for p in db.query(DpPerson).filter(DpPerson.team_id == team_id, DpPerson.active.is_(True))]
    notify.notify(db, users, "manager_update", f"Update from {actor.name}",
                  f"announce:{team_id}:{clock.now().isoformat()}", body=body.message)
    audit(db, actor, "ANNOUNCE", "team", team_id, None, {"message": body.message})
    db.commit()
    return {"sent_to": len({u for u in users if u})}


@router.get("/people")
def list_people(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _supervisor(actor)
    query = db.query(DpPerson).order_by(DpPerson.name)
    out = []
    for p in query:
        if actor.is_owner or (p.team_id and actor.sees_team(p.team_id)):
            out.append(person_view(db, p, contact=actor.is_owner or actor.manages_team(p.team_id)))
    return out


def _check_person(db: Session, actor: Actor, team_id, role_id, access_level):
    if team_id is not None:
        _get(db, DpTeam, team_id)
    if role_id is not None:
        _get(db, DpRole, role_id)
    if not actor.is_owner:
        if team_id is None or not actor.manages_team(team_id):
            deny("Managers can only add people to their own teams.")
        if access_level == "manager":
            deny("Only the owner can give manager access.")


@router.post("/people", status_code=201)
def create_person(body: s.PersonIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _owner_or_manager(actor)
    _check_person(db, actor, body.team_id, body.role_id, body.access_level)
    user = db.get(User, body.user_id)
    if user is None or not user.is_approved:
        fail("Choose an approved login account. New staff register first and an admin approves them.")
    if db.query(DpPerson.id).filter(DpPerson.user_id == user.id).first():
        fail("That account is already a team member.", 409)
    person = DpPerson(**body.model_dump())
    db.add(person)
    db.flush()
    audit(db, actor, "CREATE", "person", person.id, person.name)
    db.commit()
    return person_view(db, person, contact=True)


@router.patch("/people/{person_id}")
def update_person(person_id: int, body: s.PersonPatch, db: Session = Depends(get_db),
                  actor: Actor = Depends(get_actor)):
    _owner_or_manager(actor)
    person = _get(db, DpPerson, person_id)
    if not actor.is_owner:
        if person.access_level == "manager" or not (person.team_id and actor.manages_team(person.team_id)):
            deny("You can only edit members of your own teams.")
    changes = body.model_dump(exclude_unset=True)
    _check_person(db, actor, changes.get("team_id", person.team_id), changes.get("role_id", person.role_id),
                  changes.get("access_level") or person.access_level)
    for key, value in changes.items():
        if value is None and key not in ("phone", "team_id", "role_id", "daily_capacity_hours"):
            continue
        setattr(person, key, value)
    audit(db, actor, "UPDATE", "person", person.id, person.name, {k: v for k, v in changes.items() if k != "phone"})
    db.commit()
    return person_view(db, person, contact=True)


# ------------------------------------------------------------ plans and tasks

@router.get("/plan")
def read_plan(team_id: int, date: Optional[dt.date] = None, db: Session = Depends(get_db),
              actor: Actor = Depends(get_actor)):
    actor.need_view(team_id)
    day = date or clock.today()
    plan = plans.get_plan(db, team_id, day)
    roster = []
    for p in db.query(DpPerson).filter(DpPerson.team_id == team_id, DpPerson.active.is_(True)).order_by(DpPerson.name):
        hours = plans.assigned_hours(db, p.id, day)
        roster.append({**person_view(db, p), "hours_planned": hours,
                       "overloaded": hours > plans.capacity(db, p) * plans.OVERLOAD})
    result = {"date": day.isoformat(), "team_id": team_id, "plan": None, "tasks": [], "warnings": [],
              "roster": roster, "notes": [], "history": []}
    if plan is None:
        return result
    tasks = db.query(DpTask).filter(DpTask.plan_id == plan.id, DpTask.state != "removed").order_by(DpTask.id).all()
    events = plans.latest_events(db, [t.id for t in tasks])
    result["plan"] = {"id": plan.id, "status": plan.status, "approved_by": plan.approved_by,
                      "approved_at": clock.iso(plan.approved_at), "closed_at": clock.iso(plan.closed_at),
                      "summary": plans.summary(db, plan) if plan.status != "draft" else None}
    result["tasks"] = [plans.task_view(db, t, events) for t in tasks]
    result["warnings"] = plans.load_warnings(db, plan)
    for note in db.query(DpManagerNote).filter(DpManagerNote.team_id == team_id,
                                               DpManagerNote.date == day).order_by(DpManagerNote.id.desc()):
        run = db.query(DpAgentRun).filter(DpAgentRun.note_id == note.id).order_by(DpAgentRun.id.desc()).first()
        # A failed redraft must not hide what the last successful one asked or refused.
        shown = db.query(DpAgentRun).filter(DpAgentRun.note_id == note.id, DpAgentRun.status == "completed").order_by(
            DpAgentRun.id.desc()).first()
        output = json.loads(shown.output_json) if shown and shown.output_json else {}
        result["notes"].append({
            "id": note.id, "author": note.author_name, "text": note.text, "created_at": clock.iso(note.created_at),
            "run": None if run is None else {
                "id": run.id, "status": run.status, "error": run.error, "answers": run.answers,
                "objective": output.get("objective"), "deadline": output.get("deadline"),
                "questions": output.get("questions", []), "rejected": output.get("rejected", []),
                "excluded": output.get("excluded", []), "edits": len(json.loads(run.edits_json))}})
    result["history"] = [
        {"action": a.action, "by": a.performed_by_username, "at": clock.iso(a.created_at)}
        for a in db.query(AuditLog).filter(AuditLog.entity_type == "dp_plan", AuditLog.entity_id == plan.id)
        .order_by(AuditLog.id)]
    return result


@router.post("/tasks", status_code=201)
def add_task(body: s.TaskIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    actor.need_plan(body.team_id)
    if body.source_note_id is not None:
        note = db.get(DpManagerNote, body.source_note_id)
        if note is None or note.team_id != body.team_id:
            fail("That note belongs to another team.")
    plan = plans.get_plan(db, body.team_id, body.date, create=True)
    task = plans.create_task(db, plan, actor, body.model_dump(exclude={"team_id", "date"}))
    warning = plans.role_warning(db, db.get(DpPerson, task.person_id), task.task_type)
    db.commit()
    return {**plans.task_view(db, task), "warning": warning}


def _planned_task(db: Session, actor: Actor, task_id: int) -> DpTask:
    task = _get(db, DpTask, task_id)
    actor.need_plan(db.get(DpPlan, task.plan_id).team_id)
    return task


@router.patch("/tasks/{task_id}")
def edit_task(task_id: int, body: s.TaskPatch, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    task = plans.update_task(db, _planned_task(db, actor, task_id), actor, body.model_dump(exclude_unset=True))
    db.commit()
    return plans.task_view(db, task)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    plans.remove_task(db, _planned_task(db, actor, task_id), actor)
    db.commit()


def _plan(db: Session, plan_id: int, check) -> DpPlan:
    plan = _get(db, DpPlan, plan_id)
    check(plan.team_id)
    return plan


@router.post("/plans/{plan_id}/publish")
def publish(plan_id: int, body: s.PublishIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    plan = _plan(db, plan_id, actor.need_plan)
    result = plans.publish(db, plan, actor, body.task_ids, body.acknowledge_overload)
    db.commit()
    return result


@router.post("/plans/{plan_id}/close")
def close_day(plan_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    result = plans.close(db, _plan(db, plan_id, actor.need_plan), actor)
    db.commit()
    return result


@router.post("/plans/{plan_id}/carry-over")
def carry_over(plan_id: int, body: s.CarryIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    plan = _plan(db, plan_id, actor.need_plan)
    created = plans.carry_over(db, plan, actor, body.task_ids, body.to_date)
    db.commit()
    return {"created": len(created), "to_date": body.to_date.isoformat()}


# ------------------------------------------------------------ AI drafting (drafts only)

def _save_note(db: Session, actor: Actor, body: s.NoteIn):
    actor.need_plan(body.team_id)
    plan = plans.get_plan(db, body.team_id, body.date, create=True)
    plans.open_plan(db, plan)
    note = DpManagerNote(author_user_id=actor.user.id, author_name=actor.name, team_id=body.team_id,
                         date=body.date, text=body.text.strip(), person_ids=json.dumps(body.person_ids))
    db.add(note)
    db.flush()
    audit(db, actor, "CREATE", "note", note.id, None, {"team_id": body.team_id, "date": body.date})
    return plan, note


@router.post("/notes", status_code=201)
def save_note(body: s.NoteIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """A manager note on its own: no AI involved."""
    _, note = _save_note(db, actor, body)
    db.commit()
    return {"id": note.id}


@router.post("/draft")
def draft_from_note(body: s.NoteIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    plan, note = _save_note(db, actor, body)
    result = planner.draft(db, plan, note, actor)
    db.commit()
    return result


@router.post("/notes/{note_id}/redraft")
def redraft(note_id: int, body: s.AnswersIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """Draft from a saved note, or draft again with the manager's answers."""
    note = _get(db, DpManagerNote, note_id)
    actor.need_plan(note.team_id)
    plan = plans.get_plan(db, note.team_id, note.date, create=True)
    result = planner.draft(db, plan, note, actor, answers=(body.answers or "").strip() or None)
    db.commit()
    return result


@router.get("/runs/{run_id}")
def read_run(run_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    run = _get(db, DpAgentRun, run_id)
    actor.need_plan(db.get(DpManagerNote, run.note_id).team_id)
    return {"id": run.id, "model": run.model, "status": run.status, "input_hash": run.input_hash,
            "output": json.loads(run.output_json or "null"), "edits": json.loads(run.edits_json)}


# ------------------------------------------------------------ team member

@router.get("/my/tasks")
def my_tasks(date: Optional[dt.date] = None, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    if actor.person is None:
        deny("Your account has not been added to a team.")
    day = date or clock.today()
    rows = (db.query(DpTask).join(DpPlan)
            .filter(DpTask.person_id == actor.person.id, DpTask.state == "published", DpPlan.date <= day,
                    (DpPlan.date == day) | (DpPlan.status != "closed")).order_by(DpTask.due_at).all())
    events = plans.latest_events(db, [t.id for t in rows])
    views = [plans.task_view(db, t, events) for t in rows]
    rank = {"high": 0, "medium": 1, "low": 2}
    views.sort(key=lambda v: (v["status"] == "completed", rank[v["priority"]], v["due_at"]))
    return {"date": day.isoformat(),
            "today": [v for v in views if v["plan_date"] == day.isoformat()],
            "earlier": [v for v in views if v["plan_date"] != day.isoformat() and v["status"] != "completed"]}


def _readable_task(db: Session, actor: Actor, task_id: int) -> DpTask:
    """Members reach only their own published tasks; supervisors their teams'."""
    task = db.get(DpTask, task_id)
    if task is not None:
        team_id = db.get(DpPlan, task.plan_id).team_id
        own = actor.person is not None and task.person_id == actor.person.id and task.state != "draft"
        if own or actor.sees_team(team_id):
            return task
    fail("Not found.", 404)   # same answer whether it is missing or not yours


@router.get("/tasks/{task_id}/events")
def task_history(task_id: int, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _readable_task(db, actor, task_id)
    return [{"id": e.id, "kind": e.kind, "label": plans.STATUS_LABEL.get(e.kind, e.kind.title()), "pct": e.pct,
             "comment": e.comment, "actor": e.actor_name, "at": clock.iso(e.at)}
            for e in db.query(DpTaskEvent).filter(DpTaskEvent.task_id == task_id).order_by(DpTaskEvent.id)]


@router.post("/tasks/{task_id}/events", status_code=201)
def add_task_event(task_id: int, body: s.EventIn, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    task = _readable_task(db, actor, task_id)
    own = actor.person is not None and task.person_id == actor.person.id
    if not own and not actor.sees_team(db.get(DpPlan, task.plan_id).team_id):
        deny()
    plans.set_status(db, task, actor, body.kind, body.comment, body.pct)
    db.commit()
    return plans.task_view(db, task)


# ------------------------------------------------------------ progress

@router.get("/progress")
def progress(team_id: Optional[int] = None, date: Optional[dt.date] = None, db: Session = Depends(get_db),
             actor: Actor = Depends(get_actor)):
    team_ids, person_id = _scope(db, actor, team_id)
    return metrics.progress(db, team_ids, date or clock.today(), person_id)


@router.get("/trends")
def trends(team_id: Optional[int] = None, weeks: int = Query(6, ge=1, le=26), db: Session = Depends(get_db),
           actor: Actor = Depends(get_actor)):
    team_ids, person_id = _scope(db, actor, team_id)
    return metrics.trends(db, team_ids, weeks, person_id)


@router.get("/overview")
def overview(date: Optional[dt.date] = None, db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """One line per authorised team, plus everything blocked across them."""
    _supervisor(actor)
    day = date or clock.today()
    teams, blocked = [], []
    for team in db.query(DpTeam).filter(DpTeam.active.is_(True)).order_by(DpTeam.name):
        if not actor.sees_team(team.id):
            continue
        data = metrics.progress(db, [team.id], day)
        plan = plans.get_plan(db, team.id, day)
        drafts = db.query(DpTask.id).filter(DpTask.plan_id == plan.id, DpTask.state == "draft").count() if plan else 0
        teams.append({"id": team.id, "name": team.name, "plan_status": plan.status if plan else None,
                      "drafts": drafts, "members": sum(1 for p in data["people"] if p["active"]),
                      "needs_help": [p["name"] for p in data["people"] if p["needs_help"]], **data["totals"]})
        blocked.extend({**v, "team_name": team.name} for v in data["blocked"])
    return {"date": day.isoformat(), "teams": teams, "blocked": blocked}


@router.get("/people/{person_id}/tasks")
def person_history(person_id: int, limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0),
                   db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """An employee's task history, limited to the teams the caller may see (or their own)."""
    _staff(actor)
    person = db.get(DpPerson, person_id)
    own = actor.person is not None and actor.person.id == person_id
    query = db.query(DpTask).join(DpPlan).filter(DpTask.person_id == person_id, DpTask.state != "draft")
    if not (own or actor.is_owner):
        visible = actor.managed | actor.led
        query = query.filter(DpPlan.team_id.in_(visible))
        in_scope = person is not None and person.team_id in visible
        if not in_scope and (person is None or not visible or query.count() == 0):
            fail("Not found.", 404)
    if person is None:
        fail("Not found.", 404)
    total = query.count()
    rows = query.order_by(DpPlan.date.desc(), DpTask.id.desc()).offset(skip).limit(limit).all()
    events = plans.latest_events(db, [t.id for t in rows])
    return {"person": {"id": person.id, "name": person.name}, "total": total,
            "items": [plans.task_view(db, t, events) for t in rows]}


# ------------------------------------------------------------ notifications

@router.get("/notifications")
def notifications(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    rows = (db.query(DpNotification).filter(DpNotification.user_id == actor.user.id)
            .order_by(DpNotification.id.desc()).limit(50))
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "task_id": n.task_id,
             "read": n.read_at is not None, "at": clock.iso(n.created_at)} for n in rows]


@router.post("/notifications/read")
def mark_read(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    db.query(DpNotification).filter(DpNotification.user_id == actor.user.id, DpNotification.read_at.is_(None)) \
        .update({"read_at": clock.now()}, synchronize_session=False)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------ integration (owner only)

def _need_owner(actor: Actor):
    if not actor.is_owner:
        deny("Only the owner can see or change integrations.")


def _integration(db: Session) -> dict:
    jobs = db.query(DpJob).filter(DpJob.status.in_(("pending", "failed"))).order_by(DpJob.id.desc()).limit(50)
    return {"sync": "inbox" if sync.enabled() else "off", "ai_configured": planner.is_configured(),
            "ai_model": planner.model_name(), "email_configured": notify.email_configured(),
            "whatsapp_configured": False, "approved_accounts": len(sync.adapter.list_people(db)),
            "jobs": [{"id": j.id, "kind": j.kind, "status": j.status, "attempts": j.attempts,
                      "error": j.last_error} for j in jobs]}


@router.get("/integration")
def integration(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    _need_owner(actor)
    return _integration(db)


@router.post("/integration/run")
def integration_run(db: Session = Depends(get_db), actor: Actor = Depends(get_actor)):
    """Pull status, run the nightly comparison and process the queue now; retries failed jobs."""
    _need_owner(actor)
    db.query(DpJob).filter(DpJob.status.in_(("pending", "failed"))).update(
        {"status": "pending", "attempts": 0, "run_after": clock.now()}, synchronize_session=False)
    db.commit()
    pulled, resent = sync.pull_changes(db), sync.reconcile(db)
    worker.run_checks(db)
    done = worker.run_due_jobs(db, limit=500)
    return {"pulled": pulled, "resent": resent, "jobs_done": done, **_integration(db)}
