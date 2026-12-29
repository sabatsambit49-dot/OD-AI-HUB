"""Startup bootstrap: guarantees the one built-in administrator account exists."""
import logging
import os
from sqlalchemy.orm import Session
from app.models.user import User
from app.utils.auth_utils import get_password_hash

logger = logging.getLogger("edutrack.bootstrap")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "OD_AI_HUB")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "odaihubadmin@gmail.com").lower()


def ensure_admin_user(db: Session) -> User:
    """Create the built-in admin if missing; make sure it is an approved admin otherwise.

    An existing admin's password is NOT reset on restart, so changing it later sticks.
    """
    user = db.query(User).filter(User.username == ADMIN_USERNAME).first()
    if user is None:
        # The admin e-mail may already be taken by an older account -> convert that account.
        user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
        if user is not None:
            user.username = ADMIN_USERNAME
            user.hashed_password = get_password_hash(ADMIN_PASSWORD)
        else:
            user = User(
                username=ADMIN_USERNAME,
                email=ADMIN_EMAIL,
                hashed_password=get_password_hash(ADMIN_PASSWORD),
            )
            db.add(user)
        logger.warning("Built-in admin account '%s' created.", ADMIN_USERNAME)

    user.role = "admin"
    user.is_approved = True
    db.commit()
    db.refresh(user)
    return user
