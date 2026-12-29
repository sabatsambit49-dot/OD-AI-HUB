"""Staff work system: my tasks, team work, bug reports, and (admin) people, teams and roles."""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.crud import user_crud
from app.crud.unique import ensure_unique
from app.database.session import get_db
from app.models.user import User
from app.models.work import (ORGANISATIONS, PERMISSIONS, WorkBug, WorkBugComment, WorkMember,
                             WorkNotification, WorkRole, WorkTask, WorkTaskComment, WorkTeam)
from app.schemas import work as s
from app.schemas.user import UserCreate
from app.services.work_access import Access
from app.services.work_notify import bug_alert, task_alert
from app.utils.auth_utils import get_current_user, require_role

router = APIRouter(prefix="/work", tags=["Work"])
admin_only = require_role(["admin"])


def access(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Access:
    return Access(db, user)


def _get(db: Session, model, item_id: int, label: str):
    item = db.get(model, item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return item


def _deny(message: str = "You don't have permission to do that."):
    raise HTTPException(status_code=403, detail=message)


def _person(user):
    return {"id": user.id, "username": user.username} if user else None


def _team(team):
    return {"id": team.id, "name": team.name, "organisation": team.organisation} if team else None


def _iso(value):
    return value.isoformat() if value else None


def _is_member(db: Session, user_id: int, team_id: int) -> bool:
    return db.query(WorkMember).filter_by(user_id=user_id, team_id=team_id).first() is not None


def _active_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if not user or not user.is_approved:
        raise HTTPException(status_code=404, detail="Person not found")
    return user


# ------------------------------------------------------------------ who am I
@router.get("/me")
def me(a: Access = Depends(access), db: Session = Depends(get_db)):
    teams = {t.id: t for t in db.query(WorkTeam).order_by(WorkTeam.organisation, WorkTeam.name)}
    assignable = a.teams_with("tasks.assign")
    visible = a.teams_with("tasks.view_team")
    reportable = [t for t in teams.values()
                  if a.is_admin or (t.id in a.team_ids and t.id in a.teams_with("bugs.report"))]

    members = {}
    for member in db.query(WorkMember).filter(WorkMember.team_id.in_(assignable)):
        if member.user.is_approved:
            members.setdefault(member.team_id, []).append(_person(member.user))

    bug_orgs = a.bug_orgs("bugs.view")
    fixers = {}
    if a.bug_orgs("bugs.manage"):
        for member in db.query(WorkMember):
            if member.user.is_approved and "bugs.manage" in (member.role.permissions or []):
                fixers.setdefault(member.team.organisation, {})[member.user_id] = _person(member.user)

    return {
        "is_admin": a.is_admin,
        "memberships": [{"team": _team(x.team), "role": x.role.name} for x in a.memberships],
        "can_view_team": bool(a.is_admin or visible),
        "assign_teams": [{**_team(teams[i]), "members": members.get(i, [])} for i in teams if i in assignable],
        "bug_view": sorted(bug_orgs),
        "bug_manage": sorted(a.bug_orgs("bugs.manage")),
        "report_teams": [_team(t) for t in reportable],
        "fixers": {org: list(people.values()) for org, people in fixers.items()},
    }


# ------------------------------------------------------------------ tasks
def _comment(c):
    return {"id": c.id, "body": c.body, "author": _person(c.author), "created_at": _iso(c.created_at)}


def _task(t: WorkTask, a: Access):
    return {
        "id": t.id, "title": t.title, "description": t.description, "priority": t.priority,
        "status": t.status, "due_date": _iso(t.due_date), "team": _team(t.team),
        "assignee": _person(t.assignee), "created_by": _person(t.created_by),
        "created_at": _iso(t.created_at), "completed_at": _iso(t.completed_at),
        "can_edit": a.can_edit_task(t),
        "can_progress": a.can_edit_task(t) or t.assignee_id == a.user.id,
        "can_delete": a.is_admin or t.created_by_id == a.user.id,
        "comments": [_comment(c) for c in t.comments],
    }


def _visible_tasks(db: Session, a: Access):
    query = db.query(WorkTask)
    if not a.is_admin:
        query = query.filter(or_(WorkTask.assignee_id == a.user.id, WorkTask.created_by_id == a.user.id,
                                 WorkTask.team_id.in_(a.teams_with("tasks.view_team"))))
    return query


@router.get("/tasks")
def list_tasks(scope: str = "mine", a: Access = Depends(access), db: Session = Depends(get_db)):
    query = _visible_tasks(db, a)
    if scope == "mine":
        query = query.filter(WorkTask.assignee_id == a.user.id)
    elif not a.is_admin:  # "team": only what the role lets this person oversee
        query = query.filter(WorkTask.team_id.in_(a.teams_with("tasks.view_team")))
    return [_task(t, a) for t in query.order_by(WorkTask.id.desc())]


@router.post("/tasks", status_code=201)
def create_task(body: s.TaskCreate, a: Access = Depends(access), db: Session = Depends(get_db)):
    if body.team_id:
        _get(db, WorkTeam, body.team_id, "Team")
    may_assign = bool(body.team_id) and body.team_id in a.teams_with("tasks.assign")

    if body.everyone_in_team:
        if not may_assign:
            _deny("You can't give tasks to that team.")
        people = [x.user for x in db.query(WorkMember).filter_by(team_id=body.team_id) if x.user.is_approved]
        if not people:
            raise HTTPException(status_code=400, detail="That team has no members yet.")
        ids = [p.id for p in people]
    else:
        target = body.assignee_id or a.user.id
        _active_user(db, target)
        if target != a.user.id and not (a.is_admin or may_assign):
            _deny("You can only add tasks for yourself.")
        # A team task must be for someone in that team (admins may also note their own).
        if body.team_id and not _is_member(db, target, body.team_id) and not (a.is_admin and target == a.user.id):
            raise HTTPException(status_code=400, detail="That person is not in the chosen team.")
        ids = [target]

    fields = body.model_dump(exclude={"everyone_in_team", "assignee_id"})
    tasks = [WorkTask(**fields, assignee_id=i, created_by_id=a.user.id) for i in ids]
    db.add_all(tasks)
    db.flush()
    for task in tasks:
        task_alert(db, task, a.user, "gave you a task", [task.assignee_id])
    db.commit()
    return [_task(t, a) for t in tasks]


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, body: s.TaskUpdate, a: Access = Depends(access), db: Session = Depends(get_db)):
    task = _get(db, WorkTask, task_id, "Task")
    if not a.can_see_task(task):
        raise HTTPException(status_code=404, detail="Task not found")
    changes = body.model_dump(exclude_unset=True)
    if set(changes) - {"status"} and not a.can_edit_task(task):
        _deny("You can only change the progress of this task.")
    if "status" in changes and not (a.can_edit_task(task) or task.assignee_id == a.user.id):
        _deny("Only the person doing this task can change its progress.")
    if changes.get("assignee_id") and changes["assignee_id"] != task.assignee_id:
        _active_user(db, changes["assignee_id"])
        if task.team_id and not _is_member(db, changes["assignee_id"], task.team_id):
            raise HTTPException(status_code=400, detail="That person is not in the task's team.")
        if not task.team_id and not a.is_admin:
            _deny("A personal task can't be handed to someone else.")
    before = (task.assignee_id, task.status, task.due_date)
    for key, value in changes.items():
        if value is None and key in ("title", "priority", "status", "assignee_id"):
            continue
        setattr(task, key, value)
    if task.status != before[1]:
        task.completed_at = datetime.utcnow() if task.status == "done" else None
    db.flush()
    db.expire(task, ["assignee"])
    if task.assignee_id != before[0]:
        task_alert(db, task, a.user, "gave you a task", [task.assignee_id])
    if task.status != before[1]:
        task_alert(db, task, a.user, f"marked a task {task.status.replace('_', ' ')}")
    if task.due_date != before[2]:
        task_alert(db, task, a.user, "changed the due date of")
    db.commit()
    return _task(task, a)


@router.post("/tasks/{task_id}/comments", status_code=201)
def task_comment(task_id: int, body: s.CommentCreate, a: Access = Depends(access), db: Session = Depends(get_db)):
    task = _get(db, WorkTask, task_id, "Task")
    if not a.can_see_task(task):
        raise HTTPException(status_code=404, detail="Task not found")
    task.comments.append(WorkTaskComment(body=body.body, author_id=a.user.id))
    task_alert(db, task, a.user, "replied on")
    db.commit()
    return _task(task, a)


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, a: Access = Depends(access), db: Session = Depends(get_db)):
    task = _get(db, WorkTask, task_id, "Task")
    if not a.can_see_task(task):
        raise HTTPException(status_code=404, detail="Task not found")
    if not (a.is_admin or task.created_by_id == a.user.id):
        _deny("Only the person who created a task, or an admin, can delete it.")
    db.delete(task)
    db.commit()
    return Response(status_code=204)


@router.get("/overview")
def overview(a: Access = Depends(access), db: Session = Depends(get_db)):
    """Open and finished work per person, for admins and team leads."""
    teams = a.teams_with("tasks.view_team")
    if not (a.is_admin or teams):
        _deny()
    today = datetime.now().date()
    rows = {}

    def row(user):
        return rows.setdefault(user.id, {"person": _person(user), "teams": set(), "todo": 0,
                                         "in_progress": 0, "done": 0, "overdue": 0})

    for member in db.query(WorkMember).filter(WorkMember.team_id.in_(teams)):
        if member.user.is_approved:
            row(member.user)["teams"].add(member.team.name)
    tasks = _visible_tasks(db, a) if a.is_admin else db.query(WorkTask).filter(WorkTask.team_id.in_(teams))
    for task in tasks:
        if not task.assignee:
            continue
        entry = row(task.assignee)
        entry[task.status] += 1
        if task.status != "done" and task.due_date and task.due_date < today:
            entry["overdue"] += 1
    return sorted(({**r, "teams": sorted(r["teams"])} for r in rows.values()),
                  key=lambda r: r["person"]["username"].lower())


@router.get("/dashboard")
def dashboard(team_id: Optional[int] = None, days: int = 7, a: Access = Depends(access),
              db: Session = Depends(get_db)):
    """Team figures for admins (every team) and leads (their own). Personal to-dos are not counted."""
    allowed = a.teams_with("tasks.view_team")
    if not (a.is_admin or allowed):
        _deny()
    if team_id and team_id not in allowed:
        _deny("You can't see that team.")
    chosen = {team_id} if team_id else set(allowed)
    today = datetime.now().date()
    since = datetime.utcnow() - timedelta(days=min(max(days, 1), 366))

    teams = db.query(WorkTeam).filter(WorkTeam.id.in_(allowed)).order_by(WorkTeam.organisation, WorkTeam.name).all()
    cards = {t.id: {**_team(t), "open": 0, "overdue": 0, "done": 0, "bugs": 0, "critical": 0}
             for t in teams if t.id in chosen}
    people = {}

    def person(user):
        return people.setdefault(user.id, {"person": _person(user), "open": 0, "overdue": 0, "done": 0, "bugs": 0})

    for member in db.query(WorkMember).filter(WorkMember.team_id.in_(chosen)):
        if member.user.is_approved:
            person(member.user)

    open_tasks, overdue, done = [], [], []
    for task in db.query(WorkTask).filter(WorkTask.team_id.in_(chosen)).order_by(WorkTask.due_date, WorkTask.id):
        item = {"id": task.id, "title": task.title, "who": task.assignee.username if task.assignee else None,
                "team": task.team.name, "due_date": _iso(task.due_date), "link": f"/work?tab=team&task={task.id}"}
        card, row = cards[task.team_id], person(task.assignee) if task.assignee else None
        buckets = []
        if task.status == "done":
            if task.completed_at and task.completed_at >= since:
                buckets = [("done", done)]
        else:
            buckets = [("open", open_tasks)]
            if task.due_date and task.due_date < today:
                item["days_late"] = (today - task.due_date).days
                buckets.append(("overdue", overdue))
        for key, items in buckets:
            items.append(item)
            card[key] += 1
            if row:
                row[key] += 1

    orgs = a.bug_orgs("bugs.view")
    bugs = []
    query = db.query(WorkBug).filter(WorkBug.organisation.in_(orgs), WorkBug.status.in_(("open", "in_progress")))
    if team_id:
        query = query.filter(WorkBug.team_id == team_id)
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    for bug in sorted(query, key=lambda b: (rank.get(b.severity, 9), b.id)):
        bugs.append({"id": bug.id, "title": bug.title, "severity": bug.severity, "status": bug.status,
                     "who": bug.assignee.username if bug.assignee else None, "link": f"/work?tab=bugs&bug={bug.id}"})
        if bug.team_id in cards:
            cards[bug.team_id]["bugs"] += 1
            cards[bug.team_id]["critical"] += bug.severity == "critical"

    # A person's load is every open bug assigned to them, whichever team it was reported in.
    assigned = db.query(WorkBug.assignee_id).filter(
        WorkBug.organisation.in_(orgs), WorkBug.status.in_(("open", "in_progress")))
    for (user_id,) in assigned:
        if user_id in people:
            people[user_id]["bugs"] += 1

    return {
        "teams": [_team(t) for t in teams],
        "shows_bugs": bool(orgs),
        "cards": list(cards.values()),
        "open": open_tasks,
        "overdue": sorted(overdue, key=lambda t: -t["days_late"]),
        "done": done,
        "bugs": bugs,
        "people": sorted(people.values(), key=lambda r: (-r["overdue"], -(r["open"] + r["bugs"]), r["person"]["username"].lower())),
    }


# ------------------------------------------------------------------ bugs
def _bug(b: WorkBug, a: Access):
    manage = b.organisation in a.bug_orgs("bugs.manage")
    mine = b.reporter_id == a.user.id
    if manage:
        moves = [x for x in ("open", "in_progress", "fixed", "closed", "rejected") if x != b.status]
    elif mine:  # the reporter checks the fix, or withdraws the report
        moves = {"fixed": ["closed", "open"], "open": ["closed"], "closed": ["open"], "rejected": ["open"]}.get(b.status, [])
    else:
        moves = []
    return {
        "id": b.id, "title": b.title, "area": b.area, "steps": b.steps, "expected": b.expected,
        "actual": b.actual, "severity": b.severity, "status": b.status, "organisation": b.organisation,
        "team": _team(b.team), "reporter": _person(b.reporter), "assignee": _person(b.assignee),
        "created_at": _iso(b.created_at), "updated_at": _iso(b.updated_at),
        "comments": [_comment(c) for c in b.comments],
        "can_manage": manage,
        "can_edit": manage or (mine and b.status == "open"),
        "moves": moves,
    }


def _visible_bug(db: Session, a: Access, bug_id: int) -> WorkBug:
    bug = db.get(WorkBug, bug_id)
    if not bug or bug.organisation not in a.bug_orgs("bugs.view"):
        raise HTTPException(status_code=404, detail="Bug not found")
    return bug


@router.get("/bugs")
def list_bugs(a: Access = Depends(access), db: Session = Depends(get_db)):
    orgs = a.bug_orgs("bugs.view")
    if not orgs:
        _deny("Your role doesn't include bugs.")
    query = db.query(WorkBug).filter(WorkBug.organisation.in_(orgs))
    return [_bug(b, a) for b in query.order_by(WorkBug.id.desc())]


@router.post("/bugs", status_code=201)
def report_bug(body: s.BugCreate, a: Access = Depends(access), db: Session = Depends(get_db)):
    team = _get(db, WorkTeam, body.team_id, "Team")
    if not (a.is_admin or team.id in a.teams_with("bugs.report")):
        _deny("Your role in that team doesn't include reporting bugs.")
    bug = WorkBug(**body.model_dump(), organisation=team.organisation, reporter_id=a.user.id)
    db.add(bug)
    db.flush()
    bug_alert(db, bug, a.user, "reported bug")
    db.commit()
    return _bug(bug, a)


@router.patch("/bugs/{bug_id}")
def update_bug(bug_id: int, body: s.BugUpdate, a: Access = Depends(access), db: Session = Depends(get_db)):
    bug = _visible_bug(db, a, bug_id)
    view = _bug(bug, a)
    changes = body.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] != bug.status and changes["status"] not in view["moves"]:
        _deny(f"You can't move this bug to '{changes['status']}'.")
    if "assignee_id" in changes:
        if not view["can_manage"]:
            _deny("Your role can't choose who fixes a bug.")
        if changes["assignee_id"]:
            person = _active_user(db, changes["assignee_id"])
            if bug.organisation not in Access(db, person).bug_orgs("bugs.manage"):
                raise HTTPException(status_code=400, detail="That person's role can't fix these bugs.")
    if set(changes) - {"status", "assignee_id"} and not view["can_edit"]:
        _deny("You can't edit this bug report.")
    before = (bug.assignee_id, bug.status)
    for key, value in changes.items():
        if value is None and key in ("title", "steps", "severity", "status"):
            continue
        setattr(bug, key, value)
    db.flush()
    db.expire(bug, ["assignee"])
    if bug.assignee_id != before[0]:
        bug_alert(db, bug, a.user, "asked you to fix bug", [bug.assignee_id])
    if bug.status != before[1]:
        bug_alert(db, bug, a.user, f"marked {bug.status.replace('_', ' ')} bug")
    db.commit()
    return _bug(bug, a)


@router.post("/bugs/{bug_id}/comments", status_code=201)
def comment(bug_id: int, body: s.CommentCreate, a: Access = Depends(access), db: Session = Depends(get_db)):
    bug = _visible_bug(db, a, bug_id)
    bug.comments.append(WorkBugComment(body=body.body, author_id=a.user.id))
    bug.updated_at = datetime.utcnow()
    bug_alert(db, bug, a.user, "commented on bug")
    db.commit()
    return _bug(bug, a)


@router.delete("/bugs/{bug_id}", status_code=204)
def delete_bug(bug_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    db.delete(_get(db, WorkBug, bug_id, "Bug"))
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ alerts
@router.get("/notifications")
def notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    mine = db.query(WorkNotification).filter(WorkNotification.user_id == user.id)
    return {
        "unread": mine.filter(WorkNotification.is_read == False).count(),  # noqa: E712
        "items": [{"id": n.id, "text": n.text, "link": n.link, "is_read": n.is_read, "created_at": _iso(n.created_at)}
                  for n in mine.order_by(WorkNotification.id.desc()).limit(30)],
    }


@router.post("/notifications/read-all")
def read_all(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(WorkNotification).filter(WorkNotification.user_id == user.id).update({"is_read": True})
    db.commit()
    return {"status": "success"}


@router.post("/notifications/{notification_id}/read")
def read_one(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    note = db.get(WorkNotification, notification_id)
    if not note or note.user_id != user.id:
        raise HTTPException(status_code=404, detail="Alert not found")
    note.is_read = True
    db.commit()
    return {"status": "success"}


# ------------------------------------------------------------------ people, teams, roles (admin)
@router.get("/setup")
def setup(db: Session = Depends(get_db), user: User = Depends(admin_only)):
    memberships = {}
    for x in db.query(WorkMember):
        memberships.setdefault(x.user_id, []).append(
            {"id": x.id, "team": _team(x.team), "role": {"id": x.role.id, "name": x.role.name}})
    people = db.query(User).filter(User.is_approved == True).order_by(func.lower(User.username))  # noqa: E712
    return {
        "organisations": ORGANISATIONS,
        "permissions": PERMISSIONS,
        "teams": [_team(t) for t in db.query(WorkTeam).order_by(WorkTeam.organisation, WorkTeam.name)],
        "roles": [{"id": r.id, "name": r.name, "permissions": r.permissions or []}
                  for r in db.query(WorkRole).order_by(WorkRole.name)],
        "people": [{"id": u.id, "username": u.username, "email": u.email, "is_admin": u.role == "admin",
                    "memberships": memberships.get(u.id, [])} for u in people],
    }


def _set_membership(db: Session, user_id: int, team_id: int, role_id: int):
    _get(db, WorkTeam, team_id, "Team")
    _get(db, WorkRole, role_id, "Role")
    member = db.query(WorkMember).filter_by(user_id=user_id, team_id=team_id).first()
    if member:
        member.role_id = role_id
    else:
        db.add(WorkMember(user_id=user_id, team_id=team_id, role_id=role_id))


@router.post("/people", status_code=201)
def add_person(body: s.PersonCreate, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    """Create a staff login and put it in a team in one step."""
    username, email = body.username.strip(), body.email.strip().lower()
    if db.query(User).filter(or_(func.lower(User.username) == username.lower(), User.email == email)).first():
        raise HTTPException(status_code=409, detail="That username or email is already used.")
    _get(db, WorkTeam, body.team_id, "Team")
    _get(db, WorkRole, body.role_id, "Role")
    person = user_crud.create_user(db, UserCreate(username=username, email=email, password=body.password, role="viewer"))
    _set_membership(db, person.id, body.team_id, body.role_id)
    db.commit()
    return {"id": person.id, "username": person.username}


@router.put("/people/{user_id}/membership")
def set_membership(user_id: int, body: s.MembershipWrite, db: Session = Depends(get_db),
                   user: User = Depends(admin_only)):
    _active_user(db, user_id)
    _set_membership(db, user_id, body.team_id, body.role_id)
    db.commit()
    return {"status": "success"}


@router.delete("/memberships/{member_id}", status_code=204)
def remove_membership(member_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    db.delete(_get(db, WorkMember, member_id, "Membership"))
    db.commit()
    return Response(status_code=204)


@router.post("/teams", status_code=201)
def add_team(body: s.TeamCreate, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    ensure_unique(db, WorkTeam, body.model_dump(), "That team already exists.")
    team = WorkTeam(**body.model_dump())
    db.add(team)
    db.commit()
    return _team(team)


@router.delete("/teams/{team_id}", status_code=204)
def delete_team(team_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    team = _get(db, WorkTeam, team_id, "Team")
    if db.query(WorkMember).filter_by(team_id=team_id).first() or db.query(WorkTask).filter_by(team_id=team_id).first():
        raise HTTPException(status_code=409, detail="Remove the team's members and tasks first.")
    db.delete(team)
    db.commit()
    return Response(status_code=204)


@router.post("/roles", status_code=201)
def add_role(body: s.RoleWrite, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    ensure_unique(db, WorkRole, {"name": body.name}, "That role already exists.")
    role = WorkRole(name=body.name, permissions=body.permissions)
    db.add(role)
    db.commit()
    return {"id": role.id}


@router.put("/roles/{role_id}")
def update_role(role_id: int, body: s.RoleWrite, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    role = _get(db, WorkRole, role_id, "Role")
    ensure_unique(db, WorkRole, {"name": body.name}, "That role already exists.", current=role)
    role.name, role.permissions = body.name, body.permissions
    db.commit()
    return {"id": role.id}


@router.delete("/roles/{role_id}", status_code=204)
def delete_role(role_id: int, db: Session = Depends(get_db), user: User = Depends(admin_only)):
    role = _get(db, WorkRole, role_id, "Role")
    if db.query(WorkMember).filter_by(role_id=role_id).first():
        raise HTTPException(status_code=409, detail="Someone still has this role.")
    db.delete(role)
    db.commit()
    return Response(status_code=204)
