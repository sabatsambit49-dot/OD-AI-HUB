from sqlalchemy.orm import Session
from app.models.user import User
from app.models.session import SessionToken
from app.schemas.user import UserCreate, UserUpdate
from app.utils.auth_utils import get_password_hash


def get_user(db: Session, user_id: int):
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_username(db: Session, username: str):
    return db.query(User).filter(User.username == username).first()


def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()


def create_user(db: Session, user_in: UserCreate, is_approved: bool = True):
    db_user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        role=user_in.role,
        is_approved=is_approved
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def set_user_approval(db: Session, user_id: int, role: str):
    db_user = get_user(db, user_id)
    if db_user:
        db_user.role = role
        db_user.is_approved = True
        db.commit()
        db.refresh(db_user)
    return db_user


def update_user(db: Session, user_id: int, user_in: UserUpdate):
    db_user = get_user(db, user_id)
    if db_user:
        if user_in.username is not None:
            db_user.username = user_in.username
        if user_in.email is not None:
            db_user.email = user_in.email
        if user_in.role is not None:
            db_user.role = user_in.role
        if user_in.password is not None:
            db_user.hashed_password = get_password_hash(user_in.password)
        db.commit()
        db.refresh(db_user)
    return db_user


def delete_user(db: Session, user_id: int):
    db_user = get_user(db, user_id)
    if db_user:
        # Remove session tokens explicitly in case existing DB table lacks ON DELETE CASCADE
        db.query(SessionToken).filter(SessionToken.user_id == user_id).delete(synchronize_session=False)
        db.delete(db_user)
        db.commit()
        return True
    return False
