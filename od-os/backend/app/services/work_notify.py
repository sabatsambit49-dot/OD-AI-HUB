"""In-app alerts. Nobody is told about their own action, or about something they can't see."""
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.work import WorkBug, WorkMember, WorkNotification, WorkTask
from app.services.work_access import Access


def _send(db: Session, user_id: int, text: str, link: str):
    db.add(WorkNotification(user_id=user_id, text=text[:400], link=link))


def task_alert(db: Session, task: WorkTask, actor: User, text: str, user_ids=None):
    """Tell the people on a task (its doer and whoever gave it)."""
    for user_id in set(user_ids or (task.assignee_id, task.created_by_id)) - {None, actor.id}:
        person = db.get(User, user_id)
        if person and person.is_approved and Access(db, person).can_see_task(task):
            tab = "mine" if user_id == task.assignee_id else "team"
            _send(db, user_id, f"{actor.username} {text}: {task.title}", f"/work?tab={tab}&task={task.id}")


def bug_alert(db: Session, bug: WorkBug, actor: User, text: str, user_ids=None):
    """Tell the reporter and fixer; with no fixer yet, everyone who manages the bug."""
    if user_ids is None:
        user_ids = {bug.reporter_id, bug.assignee_id}
        if not bug.assignee_id:
            user_ids |= {m.user_id for m in db.query(WorkMember)
                         if m.team.organisation == bug.organisation and "bugs.manage" in (m.role.permissions or [])}
    for user_id in set(user_ids) - {None, actor.id}:
        person = db.get(User, user_id)
        if person and person.is_approved and bug.organisation in Access(db, person).bug_orgs("bugs.view"):
            _send(db, user_id, f"{actor.username} {text} #{bug.id}: {bug.title}", f"/work?tab=bugs&bug={bug.id}")
