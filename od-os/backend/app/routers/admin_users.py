from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

# pyrefly: ignore [missing-import]
from app.database.session import get_db
from app.utils.auth_utils import require_role
from app.crud import session_crud, user_crud
from app.models.user import User
from app.schemas.user import UserUpdate
from app.models.session import SessionToken

router = APIRouter(prefix="/admin/users", tags=["Admin Users"])

@router.get("/active", response_model=List[dict])
def list_active_sessions(
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """
    List all currently active logged-in user sessions.
    Only accessible by Admin.
    """
    sessions = session_crud.get_active_sessions(db)
    result = []
    for s in sessions:
        u = s.user
        result.append({
            "jti": s.jti,
            "user_id": s.user_id,
            "username": u.username if u else "Unknown",
            "email": u.email if u else "Unknown",
            "role": u.role if u else "viewer",
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None,
            "is_current_session": (s.user_id == current_user.id)
        })
    return result

@router.post("/revoke")
def revoke_user_session(
    payload: dict,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """
    Revoke a specific session by jti (logs the user out immediately).
    Only accessible by Admin.
    """
    jti = payload.get("jti") or payload.get("session_id")
    if not jti:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="jti or session_id is required")
    
    success = session_crud.revoke_session(db, jti)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found or already revoked"
        )
    return {"status": "success", "detail": "User session revoked successfully."}

@router.post("/revoke-all/{user_id}")
def revoke_all_sessions_for_user(
    user_id: int,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """
    Revoke all active sessions for a specific user.
    """
    count = session_crud.revoke_all_user_sessions(db, user_id)
    return {"status": "success", "detail": f"Revoked {count} active session(s) for user."}

@router.get("/all", response_model=List[dict])
def list_all_users_with_status(
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """
    List all registered users along with their online/active session status.
    """
    all_users = db.query(User).order_by(User.id.asc()).all()
    active_sessions = session_crud.get_active_sessions(db)
    active_user_ids = {s.user_id for s in active_sessions}
    
    result = []
    for u in all_users:
        result.append({
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "role": u.role,
            "is_approved": bool(u.is_approved),
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "is_online": u.id in active_user_ids,
            "active_sessions_count": sum(1 for s in active_sessions if s.user_id == u.id)
        })
    return result

VALID_ROLES = {"admin", "editor", "viewer"}

@router.get("/pending", response_model=List[dict])
def list_pending_users(
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """Accounts that registered and are waiting for admin verification."""
    pending = (
        db.query(User)
        .filter(User.is_approved == False)  # noqa: E712
        .order_by(User.created_at.asc())
        .all()
    )
    return [
        {
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in pending
    ]

@router.post("/{user_id}/approve")
def approve_user(
    user_id: int,
    payload: dict,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """Verify a pending account and give it a role (admin / editor / viewer)."""
    role = (payload.get("role") or "").strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be one of: admin, editor, viewer")
    user = user_crud.set_user_approval(db, user_id, role)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"status": "success", "detail": f"{user.username} approved as {role}."}

@router.put("/{user_id}/role")
def change_user_role(
    user_id: int,
    payload: dict,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    role = (payload.get("role") or "").strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="role must be one of: admin, editor, viewer")
    if user_id == current_user.id and role != "admin":
        raise HTTPException(status_code=400, detail="You cannot remove your own admin role.")
    user = user_crud.set_user_approval(db, user_id, role)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    # Existing sessions carry the old role claim; force a fresh login.
    session_crud.revoke_all_user_sessions(db, user_id)
    return {"status": "success", "detail": f"{user.username} is now {role}."}

@router.post("/{user_id}/password")
def set_user_password(
    user_id: int,
    payload: dict,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """Admin-set password; replaces self-service reset, which had no way to prove identity."""
    password = str(payload.get("password") or "")
    if len(password.strip()) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    user = user_crud.update_user(db, user_id, UserUpdate(password=password))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    session_crud.revoke_all_user_sessions(db, user_id)
    return {"status": "success", "detail": f"Password changed for {user.username}."}

@router.delete("/{user_id}")
def delete_user_account(
    user_id: int,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db)
):
    """
    Delete a user account and invalidate their sessions.
    """
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own admin account while logged in."
        )
    # Revoke sessions first
    session_crud.revoke_all_user_sessions(db, user_id)
    success = user_crud.delete_user(db, user_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {"status": "success", "detail": "User account removed successfully."}
