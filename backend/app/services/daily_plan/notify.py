"""In-app notices, with optional e-mail when SMTP is configured. No WhatsApp integration exists."""
import json
import smtplib
from email.message import EmailMessage
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models.daily_plan import DpJob, DpNotification, DpPerson, DpTeam
from app.models.user import User


def email_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM)


def notify(db: Session, user_ids: Iterable[Optional[int]], kind: str, title: str, key: str,
           body: str = None, task_id: int = None) -> None:
    """`key` makes the notice unique per user, so retries and repeated scans never duplicate it."""
    for user_id in {u for u in user_ids if u}:
        dedupe = f"{key}:{user_id}"
        if db.query(DpNotification.id).filter(DpNotification.dedupe_key == dedupe).first():
            continue
        db.add(DpNotification(user_id=user_id, kind=kind, title=title[:300], body=body,
                              task_id=task_id, dedupe_key=dedupe))
        person = db.query(DpPerson).filter(DpPerson.user_id == user_id).first()
        if email_configured() and (person is None or person.notify_email):
            db.add(DpJob(kind="email", idem_key=f"email:{dedupe}",
                         payload=json.dumps({"user_id": user_id, "title": title, "body": body or ""})))
        db.flush()


def supervisors(db: Session, team_id: int) -> list:
    """Manager and lead of a team; falls back to the administrators."""
    team = db.get(DpTeam, team_id)
    ids = []
    for person_id in (team.manager_person_id, team.lead_person_id):
        person = db.get(DpPerson, person_id) if person_id else None
        if person and person.active and person.user_id:
            ids.append(person.user_id)
    return ids or [u.id for u in db.query(User).filter(User.role == "admin")]


def send_email(db: Session, payload: dict) -> None:
    user = db.get(User, payload["user_id"])
    if not user or not email_configured():
        return
    message = EmailMessage()
    message["From"], message["To"] = settings.SMTP_FROM, user.email
    message["Subject"] = " ".join(payload["title"].split())[:200]   # no line breaks in a header
    message.set_content(payload["body"] or payload["title"])
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
        if settings.SMTP_STARTTLS:
            server.starttls()
        if settings.SMTP_USER:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(message)
