"""Email through your own SMTP server. Without SMTP settings, mail waits in the outbox."""
import logging
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

from sqlalchemy import event, insert, select
from sqlalchemy.orm import Session

from app.models.od_extra import AccountSecurity, EmailOutbox
from app.models.user import User
from app.models.work import WorkNotification

log = logging.getLogger("od.mail")


def configured() -> bool:
    return bool(os.getenv("SMTP_HOST"))


def public_url() -> str:
    """Links are built from configuration, never from the request's Host header."""
    return os.getenv("OD_PUBLIC_URL", "http://localhost:3100").rstrip("/")


def queue(db: Session, to: str, subject: str, body: str):
    db.add(EmailOutbox(to=to, subject=subject[:200], body=body))


def send_waiting(db: Session) -> int:
    if not configured():
        return 0
    rows = db.query(EmailOutbox).filter(EmailOutbox.sent_at.is_(None), EmailOutbox.attempts < 5).limit(30).all()
    if not rows:
        return 0
    sent = 0
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=20) as server:
            if os.getenv("SMTP_STARTTLS", "on") != "off":
                server.starttls()
            if os.getenv("SMTP_USER"):
                server.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            for row in rows:
                row.attempts += 1
                try:
                    message = EmailMessage()
                    message["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER", "od-os@localhost")
                    message["To"] = row.to
                    message["Subject"] = row.subject.replace("\r", " ").replace("\n", " ")
                    message.set_content(row.body)
                    server.send_message(message)
                    row.sent_at, sent = datetime.utcnow(), sent + 1
                    row.body = "(sent)"          # links in old mail are not kept
                except (smtplib.SMTPException, ValueError) as error:
                    log.warning("Email %s failed: %s", row.id, type(error).__name__)
    except (OSError, smtplib.SMTPException) as error:
        log.warning("Mail server unavailable: %s", type(error).__name__)
    db.commit()
    return sent


@event.listens_for(WorkNotification, "after_insert")
def _email_alert(mapper, connection, note):
    """Every in-app alert is also emailed, unless that person switched it off."""
    if not configured():
        return
    off = connection.execute(select(AccountSecurity.email_alerts).where(AccountSecurity.user_id == note.user_id)).scalar()
    address = connection.execute(select(User.email).where(User.id == note.user_id)).scalar()
    if address and off is not False:
        connection.execute(insert(EmailOutbox).values(to=address, subject=note.text[:200], attempts=0,
                                                      body=f"{note.text}\n\n{public_url()}{note.link}",
                                                      created_at=datetime.utcnow()))
