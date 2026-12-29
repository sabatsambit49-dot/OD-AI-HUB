"""Permissions for OD OS, taken from the roles a person holds in their teams."""
from sqlalchemy.orm import Session

from app.models.od import AuditLog
from app.models.od_extra import UserPermission
from app.services.overrides import apply, exceptions
from app.models.user import User
from app.models.work import WorkMember, WorkNotification, WorkRole


class Who:
    def __init__(self, db: Session, user: User):
        self.db, self.user = db, user
        self.admin = user.role == "admin"
        members = db.query(WorkMember).filter(WorkMember.user_id == user.id).all()
        self.staff = self.admin or bool(members)
        self.perms = apply(db, user.id, {p for m in members for p in (m.role.permissions or [])})

    def has(self, need: str) -> bool:
        return self.admin or (self.staff if need == "staff" else need in self.perms)


def audit(db: Session, user, action: str, kind: str = None, record_id: int = None):
    db.add(AuditLog(user_id=user.id if user else None, action=action[:200], kind=kind, record_id=record_id))


def notify(db: Session, actor: User, user_ids, text: str, link: str):
    for user_id in set(user_ids) - {None, actor.id}:
        person = db.get(User, user_id)
        if person and person.is_approved:
            db.add(WorkNotification(user_id=user_id, text=f"{actor.username} {text}"[:400], link=link))


def holders(db: Session, permission: str) -> set:
    ids = {m.user_id for m in db.query(WorkMember) if permission in (m.role.permissions or [])}
    for row in db.query(UserPermission).filter(UserPermission.permission == permission):
        if permission in exceptions(db, row.user_id)[0]:
            ids.add(row.user_id)
    ids = {i for i in ids if permission not in exceptions(db, i)[1]}
    return ids | {i for (i,) in db.query(User.id).filter(User.role == "admin")}


ROLES = {
    "Project Manager": ["tasks.view_team", "tasks.assign", "projects.manage"],
    "HR Manager": ["hr.manage", "approvals.decide", "announce.post"],
    "Finance Manager": ["finance.manage"],
    "Mentor": ["learning.manage"],
}


def ensure_od_defaults(db: Session) -> None:
    """Adds the new roles once; an admin can rename or delete them afterwards."""
    if db.query(AuditLog.id).filter(AuditLog.action == "Set up OD OS roles").first():
        return
    existing = {name for (name,) in db.query(WorkRole.name)}
    db.add_all(WorkRole(name=n, permissions=p) for n, p in ROLES.items() if n not in existing)
    audit(db, None, "Set up OD OS roles")
    db.commit()
