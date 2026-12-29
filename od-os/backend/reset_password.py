"""Set a new password for one account, from the server's shell.

Usage (from the backend/ folder, with the same DATABASE_URL as the running server):
    python reset_password.py USERNAME
"""
import getpass
import sys

import app.models  # noqa: F401  (register all models)
from app.crud import session_crud, user_crud
from app.database.session import SessionLocal
from app.schemas.user import UserUpdate


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python reset_password.py USERNAME")
    db = SessionLocal()
    try:
        user = user_crud.get_user_by_username(db, sys.argv[1])
        if not user:
            sys.exit("No such user.")
        password = getpass.getpass("New password (8+ characters): ")
        if len(password.strip()) < 8:
            sys.exit("Too short.")
        user_crud.update_user(db, user.id, UserUpdate(password=password))
        session_crud.revoke_all_user_sessions(db, user.id)
        print("Password changed.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
