"""Temporary roles and per-person permission exceptions."""
from datetime import datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.od import AuditLog
from app.models.od_extra import UserPermission
from app.models.work import WorkMember


def exceptions(db: Session, user_id: int) -> tuple:
    """(added, removed) permissions that are in force for this person."""
    rows = db.query(UserPermission).filter(UserPermission.user_id == user_id, or_(
        UserPermission.expires_at.is_(None), UserPermission.expires_at > datetime.utcnow())).all()
    return {r.permission for r in rows if r.allow}, {r.permission for r in rows if not r.allow}


def apply(db: Session, user_id: int, held: set) -> set:
    added, removed = exceptions(db, user_id)
    return (set(held) | added) - removed


def end_expired_roles(db: Session) -> int:
    """A role past its end date is removed, and the audit log keeps the history."""
    expired = db.query(WorkMember).filter(WorkMember.expires_at.isnot(None), WorkMember.expires_at <= datetime.utcnow()).all()
    for m in expired:
        db.add(AuditLog(user_id=None, action=f"Temporary role ended: {m.user.username} was {m.role.name} in {m.team.name}"[:200]))
        db.delete(m)
    if expired:
        db.commit()
    return len(expired)
