"""Invites, email verification, password recovery, two-step sign-in and individual access."""
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.crud import user_crud
from app.database.session import get_db
from app.models.od_extra import AccountSecurity, AccountToken, AppSetting, EmailOutbox, UserPermission
from app.models.session import SessionToken
from app.models.user import User
from app.models.work import PERMISSIONS, WorkMember, WorkRole, WorkTeam
from app.routers.od_records import current
from app.schemas.user import UserCreate
from app.services import mailer, totp
from app.services.od_access import Who, audit
from app.utils.auth_utils import get_current_user, get_password_hash, verify_password

router = APIRouter(tags=["OD OS accounts"])


def _bad(message):
    raise HTTPException(status_code=400, detail=message)


def security(db: Session, user_id: int) -> AccountSecurity:
    row = db.get(AccountSecurity, user_id)
    if not row:
        row = AccountSecurity(user_id=user_id, totp_on=False, totp_last=0, email_verified=False, email_alerts=True)
        db.add(row)
        db.flush()
    return row


def invite_only(db: Session) -> bool:
    row = db.get(AppSetting, "invite_only")
    return bool(row and row.value == "yes")


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def make_link(db: Session, kind: str, hours: int, user_id=None, data=None) -> str:
    token = secrets.token_urlsafe(32)
    db.add(AccountToken(kind=kind, token_hash=_hash(token), user_id=user_id, data=data or {},
                        expires_at=datetime.utcnow() + timedelta(hours=hours)))
    return f"{mailer.public_url()}/account?do={kind}&token={token}"


def _use(db: Session, kind: str, token: str) -> AccountToken:
    """Marks the link used in one statement, so it works only once."""
    changed = (db.query(AccountToken).filter(AccountToken.kind == kind, AccountToken.token_hash == _hash(token),
                                             AccountToken.used_at.is_(None), AccountToken.expires_at > datetime.utcnow())
               .update({"used_at": datetime.utcnow()}, synchronize_session=False))
    if not changed:
        _bad("This link has expired or was already used.")
    return db.query(AccountToken).filter(AccountToken.token_hash == _hash(token)).one()


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=100)


class ResetIn(TokenIn):
    password: str = Field(min_length=8, max_length=72)


class AcceptIn(ResetIn):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\- ]+$")


@router.get("/auth/options")
def options(db: Session = Depends(get_db)):
    return {"invite_only": invite_only(db), "email": mailer.configured()}


@router.post("/auth/forgot")
def forgot(body: EmailIn, db: Session = Depends(get_db)):
    user = user_crud.get_user_by_email(db, body.email.strip().lower())
    if user and user.is_approved:
        recent = db.query(AccountToken).filter(AccountToken.kind == "reset", AccountToken.user_id == user.id,
                                               AccountToken.expires_at > datetime.utcnow() + timedelta(minutes=55)).count()
        if recent < 3:
            link = make_link(db, "reset", 1, user.id)
            mailer.queue(db, user.email, "Reset your OD OS password",
                         f"Use this link within one hour to choose a new password:\n\n{link}\n\nIf you didn't ask, ignore this.")
            db.commit()
    # the same answer whether or not the address is known
    return {"message": "If that address has an account, a reset link is on its way."}


@router.post("/auth/reset")
def reset(body: ResetIn, db: Session = Depends(get_db)):
    row = _use(db, "reset", body.token)
    user = db.get(User, row.user_id)
    user.hashed_password = get_password_hash(body.password)
    db.query(SessionToken).filter(SessionToken.user_id == user.id).update({"revoked": True})
    audit(db, user, "Reset password by email link")
    db.commit()
    return {"message": "Password changed. Sign in with the new one."}


@router.post("/auth/verify-email")
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    row = _use(db, "verify", body.token)
    security(db, row.user_id).email_verified = True
    db.commit()
    return {"message": "Email confirmed."}


@router.post("/auth/accept-invite", status_code=201)
def accept_invite(body: AcceptIn, db: Session = Depends(get_db)):
    row = _use(db, "invite", body.token)
    email, name = row.data["email"], body.username.strip()
    if user_crud.get_user_by_username(db, name) or user_crud.get_user_by_email(db, email):
        db.rollback()
        _bad("That username or email is already taken.")
    user = user_crud.create_user(db, UserCreate(username=name, email=email, password=body.password, role="viewer"),
                                 is_approved=True)
    security(db, user.id).email_verified = True
    if row.data.get("team_id") and db.get(WorkTeam, row.data["team_id"]) and db.get(WorkRole, row.data["role_id"]):
        db.add(WorkMember(user_id=user.id, team_id=row.data["team_id"], role_id=row.data["role_id"]))
    audit(db, user, "Joined with an invitation")
    db.commit()
    return {"message": "Account created. You can sign in now."}


# ---------------------------------------------------------------- your own account

@router.get("/os/account")
def my_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = security(db, user.id)
    db.commit()
    return {"email": user.email, "two_step": row.totp_on, "email_verified": row.email_verified,
            "email_alerts": row.email_alerts, "email_configured": mailer.configured()}


class AlertsIn(BaseModel):
    email_alerts: bool


@router.put("/os/account/alerts")
def set_alerts(body: AlertsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    security(db, user.id).email_alerts = body.email_alerts
    db.commit()
    return {"ok": True}


class PasswordIn(BaseModel):
    password: str
    code: str = ""


@router.post("/os/account/two-step/start")
def two_step_start(body: PasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.password, user.hashed_password):
        _bad("Your password is not correct.")
    row = security(db, user.id)
    if row.totp_on:
        _bad("Two-step sign-in is already on.")
    row.totp_secret = totp.new_secret()
    db.commit()
    return {"secret": row.totp_secret,
            "uri": f"otpauth://totp/OD%20OS:{user.id}?secret={row.totp_secret}&issuer=OD%20OS"}


@router.post("/os/account/two-step/confirm")
def two_step_confirm(body: PasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = security(db, user.id)
    step = row.totp_secret and totp.matching_step(row.totp_secret, body.code)
    if not step:
        _bad("That code isn't right. Check the time on your phone.")
    row.totp_on, row.totp_last = True, step
    audit(db, user, "Turned on two-step sign-in")
    db.commit()
    return {"ok": True}


@router.post("/os/account/two-step/off")
def two_step_off(body: PasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = security(db, user.id)
    if not verify_password(body.password, user.hashed_password) or not (
            row.totp_secret and totp.matching_step(row.totp_secret, body.code, row.totp_last)):
        _bad("Enter your password and a current code.")
    row.totp_on, row.totp_secret, row.totp_last = False, None, 0
    audit(db, user, "Turned off two-step sign-in")
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- administrator

def admin(who: Who = Depends(current)) -> Who:
    if not who.admin:
        raise HTTPException(status_code=403, detail="Only the administrator can do that.")
    return who


class InviteIn(EmailIn):
    team_id: Optional[int] = None
    role_id: Optional[int] = None


@router.post("/os/admin/invites", status_code=201)
def invite(body: InviteIn, who: Who = Depends(admin)):
    email = body.email.strip().lower()
    if user_crud.get_user_by_email(who.db, email):
        _bad("That email already has an account.")
    if bool(body.team_id) != bool(body.role_id):
        _bad("Choose both a team and a role, or neither.")
    link = make_link(who.db, "invite", 72, data={"email": email, "team_id": body.team_id, "role_id": body.role_id})
    mailer.queue(who.db, email, "You're invited to OD OS", f"Create your account within 3 days:\n\n{link}")
    audit(who.db, who.user, f"Invited {email}")
    who.db.commit()
    return {"link": link, "emailed": mailer.configured()}


class SettingIn(BaseModel):
    invite_only: bool


@router.get("/os/admin/access")
def access_overview(who: Who = Depends(admin)):
    db = who.db
    verified = {r.user_id: r for r in db.query(AccountSecurity)}
    iso = lambda v: v.isoformat() + "Z" if v else None
    return {
        "invite_only": invite_only(db), "email": mailer.configured(), "permissions": PERMISSIONS,
        "teams": [{"id": t.id, "name": t.name} for t in db.query(WorkTeam)],
        "roles": [{"id": r.id, "name": r.name} for r in db.query(WorkRole)],
        "people": [{
            "id": u.id, "username": u.username,
            "email_verified": bool(verified.get(u.id) and verified[u.id].email_verified),
            "two_step": bool(verified.get(u.id) and verified[u.id].totp_on),
            "memberships": [{"id": m.id, "text": f"{m.role.name} in {m.team.name}", "expires_at": iso(m.expires_at)}
                            for m in db.query(WorkMember).filter_by(user_id=u.id)],
            "exceptions": [{"id": x.id, "permission": x.permission, "allow": x.allow, "expires_at": iso(x.expires_at)}
                           for x in db.query(UserPermission).filter_by(user_id=u.id)],
        } for u in db.query(User).order_by(User.username)],
    }


@router.put("/os/admin/settings")
def settings(body: SettingIn, who: Who = Depends(admin)):
    who.db.merge(AppSetting(key="invite_only", value="yes" if body.invite_only else "no"))
    audit(who.db, who.user, f"Invite-only sign-up: {body.invite_only}")
    who.db.commit()
    return {"ok": True}


class ExpiryIn(BaseModel):
    expires_at: Optional[datetime] = None


def _future(value):
    if not value:
        return None
    value = value.replace(tzinfo=None) if not value.tzinfo else (value - value.utcoffset()).replace(tzinfo=None)
    if value <= datetime.utcnow():
        _bad("Choose a time in the future.")
    return value


@router.put("/os/admin/memberships/{membership_id}/expiry")
def set_expiry(membership_id: int, body: ExpiryIn, who: Who = Depends(admin)):
    member = who.db.get(WorkMember, membership_id)
    if not member:
        raise HTTPException(status_code=404, detail="Membership not found")
    member.expires_at = _future(body.expires_at)
    audit(who.db, who.user, f"Set end date of {member.user.username}'s {member.role.name} role: {member.expires_at or 'none'}")
    who.db.commit()
    return {"ok": True}


class ExceptionIn(ExpiryIn):
    permission: str
    allow: bool


@router.put("/os/admin/people/{user_id}/exceptions")
def set_exception(user_id: int, body: ExceptionIn, who: Who = Depends(admin)):
    person = who.db.get(User, user_id)
    if not person or body.permission not in PERMISSIONS:
        _bad("Choose a person and a permission.")
    row = who.db.query(UserPermission).filter_by(user_id=user_id, permission=body.permission).first() or UserPermission(
        user_id=user_id, permission=body.permission)
    row.allow, row.expires_at = body.allow, _future(body.expires_at)
    who.db.add(row)
    audit(who.db, who.user, f"{'Gave' if body.allow else 'Removed'} {body.permission} for {person.username}")
    who.db.commit()
    return {"ok": True}


@router.delete("/os/admin/exceptions/{exception_id}", status_code=204)
def delete_exception(exception_id: int, who: Who = Depends(admin)):
    row = who.db.get(UserPermission, exception_id)
    if row:
        audit(who.db, who.user, f"Cleared exception {row.permission}")
        who.db.delete(row)
        who.db.commit()


@router.get("/os/admin/outbox")
def outbox(who: Who = Depends(admin)):
    """With no mail server, the administrator passes on links by hand."""
    if mailer.configured():
        return []
    rows = who.db.query(EmailOutbox).filter(EmailOutbox.sent_at.is_(None)).order_by(EmailOutbox.id.desc()).limit(30)
    return [{"to": r.to, "subject": r.subject, "body": r.body} for r in rows]
