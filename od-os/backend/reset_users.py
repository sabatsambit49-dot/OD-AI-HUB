"""Remove EVERY user account except the built-in admin (OD_AI_HUB), then (re)create the admin.

Usage (from the backend/ folder):
    python reset_users.py          # asks for confirmation
    python reset_users.py --yes    # no prompt

Also clears all login sessions. Run it once on the server after deploying.
"""
import sys
from app.database.base import Base
from app.database.session import engine, SessionLocal
from app.database.migrate import ensure_schema
import app.models  # noqa: F401  (register all models)
from app.models.user import User
from app.models.session import SessionToken
from app.bootstrap import ensure_admin_user, ADMIN_USERNAME


def main():
    Base.metadata.create_all(bind=engine)
    ensure_schema(engine, Base.metadata)
    db = SessionLocal()
    try:
        others = db.query(User).filter(User.username != ADMIN_USERNAME).all()
        print(f"{len(others)} user account(s) other than '{ADMIN_USERNAME}' will be deleted.")
        if "--yes" not in sys.argv and input("Type YES to continue: ").strip() != "YES":
            print("Aborted.")
            return
        # free the admin e-mail before re-creating, then drop sessions + other users
        db.query(SessionToken).delete()
        for u in others:
            db.delete(u)
        db.commit()
        admin = ensure_admin_user(db)
        print(f"Done. Only account left: {admin.username} <{admin.email}> (admin).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
