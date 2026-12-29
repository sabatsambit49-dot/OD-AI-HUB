"""Startup bootstrap: guarantees the one built-in administrator account exists."""
import logging
import os
import secrets
from sqlalchemy.orm import Session
from app.models.user import User
from app.utils.auth_utils import get_password_hash, verify_password
from app.models.session import SessionToken

logger = logging.getLogger("edutrack.bootstrap")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "OD_AI_HUB")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com").lower()

# Passwords that have been published in this repository. No account may keep one.
PUBLISHED_PASSWORDS = ("admin123", "password123")


def _new_admin_password() -> str:
    """ADMIN_PASSWORD if it is usable, otherwise a random one that is written to the log once."""
    password = os.getenv("ADMIN_PASSWORD", "")
    if len(password) >= 8 and password not in PUBLISHED_PASSWORDS:
        return password
    password = secrets.token_urlsafe(12)
    logger.warning("Generated a password for '%s': %s  (save it now)", ADMIN_USERNAME, password)
    return password


def _retire_published_passwords(db: Session, admin: User) -> None:
    for user in db.query(User).all():
        if not any(verify_password(p, user.hashed_password) for p in PUBLISHED_PASSWORDS):
            continue
        if user.id == admin.id:
            user.hashed_password = get_password_hash(_new_admin_password())
        else:
            user.hashed_password = get_password_hash(secrets.token_urlsafe(32))
            logger.warning("'%s' used a published password; an admin must set a new one.", user.username)
        db.query(SessionToken).filter(SessionToken.user_id == user.id).update({"revoked": True})


def ensure_admin_user(db: Session) -> User:
    """Create the built-in admin if missing; make sure it is an approved admin otherwise.

    An existing admin's password is only replaced if it is one of the published defaults.
    """
    user = db.query(User).filter(User.username == ADMIN_USERNAME).first()
    if user is None:
        # The admin e-mail may already be taken by an older account -> convert that account.
        user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if user is not None:
            user.username = ADMIN_USERNAME
            user.hashed_password = get_password_hash(_new_admin_password())
        else:
            user = User(
                username=ADMIN_USERNAME,
                email=ADMIN_EMAIL,
                hashed_password=get_password_hash(_new_admin_password()),
            )
            db.add(user)
        logger.warning("Built-in admin account '%s' created.", ADMIN_USERNAME)

    user.role = "admin"
    user.is_approved = True
    db.commit()
    db.refresh(user)
    _retire_published_passwords(db, user)
    db.commit()
    return user
