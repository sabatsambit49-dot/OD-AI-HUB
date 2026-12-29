"""Things that happen on their own: reminders, weekly summaries, role end dates and outgoing mail."""
import logging
import os
import threading
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.models.od import Record
from app.models.od_extra import SentReminder
from app.models.user import User
from app.models.work import WorkNotification, WorkTask
from app.services import mailer
from app.services.od_access import Who, holders
from app.services.overrides import end_expired_roles

log = logging.getLogger("od.scheduler")


def _once(db: Session, key: str) -> bool:
    if db.get(SentReminder, key):
        return False
    db.add(SentReminder(key=key))
    return True


def _alert(db, user_id, text, link):
    person = db.get(User, user_id)
    if person and person.is_approved:
        db.add(WorkNotification(user_id=user_id, text=text[:400], link=link))


def run_due(db: Session, now: datetime = None) -> None:
    now = now or datetime.now()
    today = now.date()
    end_expired_roles(db)
    if now.hour >= 8:
        for task in db.query(WorkTask).filter(WorkTask.status != "done", WorkTask.assignee_id.isnot(None),
                                              WorkTask.due_date <= today + timedelta(days=1)):
            late = task.due_date < today
            # once before the due date, then once a week while it is late
            key = f"late:{task.id}:{today.isocalendar()[0]}-{today.isocalendar()[1]}" if late else f"due:{task.id}:{task.due_date}"
            if _once(db, key):
                _alert(db, task.assignee_id, f"{'Overdue' if late else 'Due ' + task.due_date.isoformat()}: {task.title}",
                       f"/work?tab=mine&task={task.id}")
        for r in db.query(Record).filter(Record.kind == "decision", Record.status == "open"):
            if r.data.get("date") and r.data["date"] <= today.isoformat() and _once(db, f"decision:{r.id}:{r.data['date']}"):
                _alert(db, r.data.get("person") or r.created_by_id, f"Follow up on the decision: {r.title}", "/os/m/decision")
    if today.weekday() == 0 and now.hour >= 8:
        week = "{}-{}".format(*today.isocalendar()[:2])
        from app.ai.quality import report        # calculated figures; no model involved
        for user_id in holders(db, "projects.manage"):
            person = db.get(User, user_id)
            if person and person.is_approved and _once(db, f"weekly:{week}:{user_id}"):
                body = report(Who(db, person), SimpleNamespace(agent="management", skill="weekly", scope="", input=""))
                db.add(Record(kind="summary", title=f"Week of {today.isoformat()}", status="",
                              data={"title": f"Week of {today.isoformat()}", "person": user_id, "body": body}))
                _alert(db, user_id, "Your weekly summary is ready", "/os/m/summary")
    db.commit()
    mailer.send_waiting(db)


def start() -> None:
    if os.getenv("OD_SCHEDULER", "on") == "off":
        return

    def loop():
        while True:
            db = SessionLocal()
            try:
                run_due(db)
            except Exception:
                log.exception("Scheduled jobs failed")
            finally:
                db.close()
            time.sleep(60)

    threading.Thread(target=loop, daemon=True, name="od-scheduler").start()
