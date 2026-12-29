import logging
import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
# pyrefly: ignore [missing-import]
from app.config import settings
from app.database.session import get_db
from app.schemas.user import UserCreate, UserRegister, UserResponse
from app.schemas.auth import Token, LoginRequest, ForgotPasswordRequest, ForgotPasswordResponse, ResetPasswordRequest
from app.crud import user_crud, session_crud
from app.utils.auth_utils import (
    verify_password,
    create_access_token,
    get_current_user,
    create_reset_token,
    verify_reset_token,
    oauth2_scheme,
)
from app.utils.security_helpers import SlidingWindowRateLimiter

logger = logging.getLogger("edutrack.auth")
router = APIRouter(prefix="/auth", tags=["Authentication"])

_login_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
_register_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)
_reset_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, request: Request, db: Session = Depends(get_db)):
    """Self-registration. The account is created as *pending*: it cannot sign in until an
    admin verifies it and assigns a role from the Users section."""
    _register_limiter.check(request, "Too many registration attempts. Please wait a minute.")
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
    return {
        "status": "pending",
        "message": "Registration received. An administrator must verify your account and assign a role before you can sign in.",
    }


@router.post("/login", response_model=Token)
def login(login_req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _login_limiter.check(request, "Too many login attempts. Please wait a minute.")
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
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role},
        user_id=user.id,
        db=db
    )
    return Token(access_token=access_token, token_type="bearer", user=user)


@router.post("/logout")
def logout(
    token: str = Depends(oauth2_scheme),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the caller's current session token immediately."""
    if token:
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            jti = payload.get("jti")
            if jti:
                session_crud.revoke_session(db, jti)
        except jwt.PyJWTError:
            pass
    return {"message": "Signed out successfully."}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(req: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Initiate password reset without exposing tokens or user existence in HTTP responses."""
    _reset_limiter.check(request, "Too many password reset requests. Please wait a minute.")
    email = req.email.strip().lower()
    user = user_crud.get_user_by_email(db, email)
    if user:
        # Generate reset token for out-of-band delivery (never return in HTTP response).
        _ = create_reset_token(user.email)
        logger.info("Password reset requested for user_id=%s", user.id)

    return ForgotPasswordResponse(
        message="If an account with that email exists, password reset instructions have been processed. Contact an administrator if email delivery is not configured."
    )


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    _reset_limiter.check(request, "Too many password reset attempts. Please wait a minute.")
    email = verify_reset_token(req.reset_token)
    if not email:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token")

    user = user_crud.get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user_crud.update_user(db, user.id, user_crud.UserUpdate(password=req.new_password))
    session_crud.revoke_all_user_sessions(db, user.id)
    return {"message": "Password reset successfully. You may now sign in with your new password."}


@router.get("/me", response_model=UserResponse)
def get_current_user_info(current_user=Depends(get_current_user)):
    return current_user
