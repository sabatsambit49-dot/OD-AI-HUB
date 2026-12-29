"""Database-backed job queue and the timed checks (reminders, quiet tasks, evening recap)."""
import json
import logging
import threading
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import SessionLocal
from app.models.daily_plan import DpJob, DpPerson, DpPlan, DpTask
from app.services.daily_plan import clock, notify, plans, sync

logger = logging.getLogger("edutrack.dailyplan")
HANDLERS = {"email": notify.send_email, "push_task": sync.push_task}
MAX_ATTEMPTS = 8
LEASE = timedelta(minutes=5)


def run_due_jobs(db: Session, limit: int = 50) -> int:
    now = clock.now()
    db.query(DpJob).filter(DpJob.status == "running", DpJob.locked_at < now - LEASE).update(
        {"status": "pending"}, synchronize_session=False)
    db.commit()
    done = 0
    ids = [r[0] for r in db.query(DpJob.id).filter(DpJob.status == "pending", DpJob.run_after <= now)
           .order_by(DpJob.id).limit(limit)]
    for job_id in ids:
        claimed = db.query(DpJob).filter(DpJob.id == job_id, DpJob.status == "pending").update(
            {"status": "running", "locked_at": now}, synchronize_session=False)
        db.commit()
        if not claimed:
            continue
        job = db.get(DpJob, job_id)
        try:
            HANDLERS[job.kind](db, json.loads(job.payload))
            job.status, job.last_error = "done", None
            db.commit()
            done += 1
        except Exception as exc:   # retried with backoff; the task itself is unaffected
            db.rollback()
            job = db.get(DpJob, job_id)
            job.attempts += 1
            job.last_error = f"{type(exc).__name__}: {exc}"[:500]
            job.status = "failed" if job.attempts >= MAX_ATTEMPTS else "pending"
            job.run_after = clock.now() + timedelta(minutes=2 ** min(job.attempts, 8))
            db.commit()
    return done


def run_checks(db: Session) -> None:
    now, today = clock.now(), clock.today()
    tasks = (db.query(DpTask).join(DpPlan)
             .filter(DpPlan.status == "approved", DpPlan.date >= today - timedelta(days=7),
                     DpTask.state == "published").all())
    events = plans.latest_events(db, [t.id for t in tasks])
    for task in tasks:
        slot = events.get(task.id)
        status = slot["status"].kind if slot and slot["status"] else None
        if status == "completed":
            continue
        person = db.get(DpPerson, task.person_id)
        if now <= task.due_at <= now + timedelta(hours=1):
            notify.notify(db, [person.user_id], "deadline", f"Due within an hour: {task.title}",
                          f"deadline:{task.id}:{task.due_at.isoformat()}", task_id=task.id)
        if status in ("started", "progress") and db.get(DpPlan, task.plan_id).date == today and \
                clock.working_hours_between(slot["last"].at, now) >= settings.DAILY_PLAN_QUIET_HOURS:
            team_id = db.get(DpPlan, task.plan_id).team_id
            notify.notify(db, notify.supervisors(db, team_id), "quiet",
                          f"No update from {person.name}: {task.title}", f"quiet:{slot['last'].id}", task_id=task.id)
    if clock.to_local(now).hour >= settings.DAILY_PLAN_RECAP_HOUR:
        for plan in db.query(DpPlan).filter(DpPlan.date == today, DpPlan.status != "draft"):
            s = plans.summary(db, plan)
            notify.notify(db, notify.supervisors(db, plan.team_id), "recap",
                          f"Recap {today.isoformat()}: {s['completed']} of {s['assigned']} done",
                          f"recap:{plan.id}",
                          body="Unfinished: " + ("; ".join(f"{t['person']}: {t['title']}" for t in s["unfinished_tasks"][:10]) or "none"))
        if sync.enabled():
            sync.reconcile(db)
    db.commit()


_stop = threading.Event()


def _loop():
    while not _stop.wait(60):
        db = SessionLocal()
        try:
            sync.pull_changes(db)
            run_checks(db)
            run_due_jobs(db)
        except Exception:
            logger.exception("Daily plan worker pass failed")
        finally:
            db.close()


def start():
    if settings.DAILY_PLAN_WORKER and not any(t.name == "daily-plan-worker" for t in threading.enumerate()):
        _stop.clear()
        threading.Thread(target=_loop, name="daily-plan-worker", daemon=True).start()
