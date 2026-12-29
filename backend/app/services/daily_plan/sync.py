"""Synchronisation adapter: the only code that touches anything outside the dp_ tables.

The existing system is this application itself. It has login accounts (read only here) and
no job roles, teams or task feature. Approved tasks can optionally be handed to another
system through dp_task_inbox (DAILY_PLAN_SYNC=inbox). The default is off.
"""
import hashlib
import json

from sqlalchemy.orm import Session

from app.config import settings
from app.models.daily_plan import (DpExternalLink, DpJob, DpPerson, DpPlan, DpTask, DpTaskEvent,
                                   DpTaskInbox)
from app.models.user import User
from app.services.daily_plan import clock

SYSTEM = "task_inbox"
STATUSES = ("assigned", "started", "progress", "blocked", "completed")


class ManagementAdapter:
    def list_people(self, db: Session) -> list:
        """Approved login accounts. The users table is only read."""
        return [{"external_id": u.id, "username": u.username, "role": u.role}
                for u in db.query(User).filter(User.is_approved.is_(True)).order_by(User.username)]

    def list_roles(self, db: Session) -> list:
        return []   # the existing system has no job roles

    def list_teams(self, db: Session) -> list:
        return []   # the existing system has no teams

    def upsert_task(self, db: Session, payload: dict, idem_key: str) -> str:
        row = db.query(DpTaskInbox).filter(DpTaskInbox.idempotency_key == idem_key).first()
        if row is None:
            row = DpTaskInbox(idempotency_key=idem_key, payload="")
            db.add(row)
        row.payload, row.updated_at = json.dumps(payload, sort_keys=True), clock.now()
        db.flush()
        return str(row.id)

    def changes(self, db: Session) -> list:
        return [r for r in db.query(DpTaskInbox).filter(DpTaskInbox.ext_status.isnot(None),
                                                        DpTaskInbox.ext_status_at.isnot(None))
                if r.ext_applied_at is None or r.ext_status_at > r.ext_applied_at]


adapter = ManagementAdapter()


def enabled() -> bool:
    return settings.DAILY_PLAN_SYNC == "inbox"


def task_payload(db: Session, task: DpTask) -> dict:
    latest = (db.query(DpTaskEvent.kind).filter(DpTaskEvent.task_id == task.id, DpTaskEvent.kind.in_(STATUSES))
              .order_by(DpTaskEvent.id.desc()).first())
    person = db.get(DpPerson, task.person_id)
    return {"plan_id": task.plan_id, "task_id": task.id, "assignee_user_id": person.user_id,
            "title": task.title, "description": task.description, "done_when": task.done_when,
            "estimate_h": task.estimate_h, "due_at": clock.iso(task.due_at), "priority": task.priority,
            "removed": task.state == "removed", "status": latest[0] if latest else "assigned"}


def queue_push(db: Session, task: DpTask) -> None:
    """One job per distinct task content; the inbox row is keyed plan_id:task_id."""
    if not enabled():
        return
    body = json.dumps(task_payload(db, task), sort_keys=True)
    key = f"push:{task.plan_id}:{task.id}:{hashlib.sha256(body.encode()).hexdigest()[:16]}"
    job = db.query(DpJob).filter(DpJob.idem_key == key).first()
    if job is None:
        db.add(DpJob(kind="push_task", idem_key=key, payload=json.dumps({"task_id": task.id})))
    else:   # the same content again, e.g. a status that flipped back, or a repair
        job.status, job.attempts, job.run_after = "pending", 0, clock.now()
    db.flush()


def push_task(db: Session, payload: dict) -> None:
    task = db.get(DpTask, payload["task_id"])
    if task is None or not enabled():
        return
    external_id = adapter.upsert_task(db, task_payload(db, task), f"{task.plan_id}:{task.id}")
    link = db.query(DpExternalLink).filter_by(local_type="task", local_id=task.id, system=SYSTEM).first()
    if link is None:
        link = DpExternalLink(local_type="task", local_id=task.id, system=SYSTEM, external_id=external_id)
        db.add(link)
    link.external_id, link.synced_at = external_id, clock.now()


def pull_changes(db: Session) -> int:
    """Apply status written back by the external system. The newest change wins."""
    if not enabled():
        return 0
    applied = 0
    for row in adapter.changes(db):
        row.ext_applied_at = row.ext_status_at
        task = db.get(DpTask, int(row.idempotency_key.split(":")[1]))
        if task is None or task.state != "published" or row.ext_status not in STATUSES:
            continue
        newest = (db.query(DpTaskEvent.at).filter(DpTaskEvent.task_id == task.id)
                  .order_by(DpTaskEvent.at.desc()).first())
        if newest and newest[0] >= row.ext_status_at:
            continue
        db.add(DpTaskEvent(task_id=task.id, kind=row.ext_status, actor_name="External system",
                           at=row.ext_status_at))
        applied += 1
    db.commit()
    return applied


def reconcile(db: Session) -> int:
    """Nightly check: re-send today's tasks that are missing or differ on the other side."""
    if not enabled():
        return 0
    resent = 0
    tasks = db.query(DpTask).join(DpPlan).filter(DpPlan.date == clock.today(), DpTask.state != "draft")
    for task in tasks:
        row = db.query(DpTaskInbox).filter_by(idempotency_key=f"{task.plan_id}:{task.id}").first()
        if row is None or row.payload != json.dumps(task_payload(db, task), sort_keys=True):
            queue_push(db, task)
            resent += 1
    db.commit()
    return resent
