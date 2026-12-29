import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
# pyrefly: ignore [missing-import]
from app.database.session import get_db
from app.schemas.user import UserCreate, UserRegister, UserResponse
from app.schemas.auth import Token, LoginRequest, ChangePassword
from app.crud import user_crud
from app.utils.auth_utils import (verify_password, create_access_token, get_current_user, get_password_hash,
                                  oauth2_scheme)
from app.models.session import SessionToken
from app.config import settings
from jose import jwt

router = APIRouter(prefix="/auth", tags=["Authentication"])
_attempts = {}     # wrong two-step codes per account

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """Self-registration. The account is created as *pending*: it cannot sign in until an
    admin verifies it and assigns a role from the Users section."""
    from app.routers.od_account import invite_only, make_link
    from app.services import mailer
    if invite_only(db):
        raise HTTPException(status_code=403, detail="Sign-up is by invitation only. Ask your administrator for a link.")
    username = user_in.username.strip()
    email = user_in.email.strip().lower()
    if not username:
        raise HTTPException(status_code=400, detail="Username is required")
    if user_crud.get_user_by_username(db, username):
        raise HTTPException(status_code=400, detail="Username is already registered")
    if user_crud.get_user_by_email(db, email):
        raise HTTPException(status_code=400, detail="Email is already registered")

    # Role is never taken from the client. Always pending until an admin approves.
    user_crud.create_user(
        db,
        UserCreate(username=username, email=email, password=user_in.password, role="pending"),
        is_approved=False,
    )
    if mailer.configured():
        created = user_crud.get_user_by_username(db, username)
        link = make_link(db, "verify", 48, created.id)
        mailer.queue(db, email, "Confirm your email", f"Open this link to confirm your address:\n\n{link}")
        db.commit()
    return {
        "status": "pending",
        "message": "Registration received. An administrator must verify your account and assign a role before you can sign in.",
    }

@router.post("/login", response_model=Token)
def login(login_req: LoginRequest, db: Session = Depends(get_db)):
    user = user_crud.get_user_by_username(db, login_req.username.strip())
    if not user or not verify_password(login_req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_approved or user.role not in ("admin", "editor", "viewer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is awaiting admin approval. You can sign in once an administrator verifies it and assigns you a role.",
        )
    from app.models.od_extra import AccountSecurity
    from app.services import totp
    second = db.get(AccountSecurity, user.id)
    if second and second.totp_on:
        key, now = user.id, time.time()
        _attempts[key] = [t for t in _attempts.get(key, []) if now - t < 600]
        if len(_attempts[key]) >= 8:
            raise HTTPException(status_code=429, detail="Too many wrong codes. Wait ten minutes.")
        if not login_req.otp:
            raise HTTPException(status_code=400, detail="Enter the 6-digit code from your authenticator app.")
        step = totp.matching_step(second.totp_secret, login_req.otp, second.totp_last)
        if not step:
            _attempts[key].append(now)
            raise HTTPException(status_code=400, detail="That 6-digit code is wrong or already used.")
        second.totp_last = step
        db.commit()
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        user_id=user.id,
        db=db
    )
    return Token(access_token=access_token, token_type="bearer", user=user)

@router.post("/change-password")
def change_password(body: ChangePassword, db: Session = Depends(get_db), current_user=Depends(get_current_user),
                    token: str = Depends(oauth2_scheme)):
    """Change your own password. Other signed-in devices are signed out; this one stays."""
    # 400, not 401: a 401 would sign the person out of the page.
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Your current password is not correct.")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="Choose a password different from the current one.")
    current_user.hashed_password = get_password_hash(body.new_password)
    jti = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]).get("jti")
    db.query(SessionToken).filter(SessionToken.user_id == current_user.id, SessionToken.jti != jti).update(
        {"revoked": True})
    db.commit()
    return {"status": "success"}


@router.get("/me", response_model=UserResponse)
def get_current_user_info(current_user=Depends(get_current_user)):
    return current_user
