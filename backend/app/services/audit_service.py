import json
from typing import Any, Optional, Dict
from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog


def record_audit_log(
    db: Session,
    entity_type: str,
    action: str,
    user: Any,
    entity_id: Optional[int] = None,
    entity_name: Optional[str] = None,
    details: Optional[Dict[str, Any] | str] = None,
    commit: bool = True,
) -> AuditLog:
    """Persist an administrative audit trail entry for CRUD, bulk, and export actions."""
    username = getattr(user, "username", None) or "system"
    user_id = getattr(user, "id", None)
    serialized = json.dumps(details, default=str) if isinstance(details, dict) else (str(details) if details else None)
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=entity_name[:300] if entity_name else None,
        action=action,
        performed_by_id=user_id,
        performed_by_username=username,
        details=serialized,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def list_audit_logs(
    db: Session,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 50,
) -> Dict[str, Any]:
    """Return paginated audit log entries ordered newest first."""
    q = db.query(AuditLog)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        q = q.filter(AuditLog.entity_id == entity_id)
    total = q.count()
    rows = q.order_by(AuditLog.id.desc()).offset(skip).limit(limit).all()
    items = []
    for row in rows:
        parsed_details = None
        if row.details:
            try:
                parsed_details = json.loads(row.details)
            except ValueError:
                parsed_details = {"summary": row.details}
        items.append({
            "id": row.id,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "entity_name": row.entity_name,
            "action": row.action,
            "performed_by_id": row.performed_by_id,
            "performed_by_username": row.performed_by_username,
            "details": parsed_details,
            "created_at": row.created_at,
        })
    return {"total": total, "skip": skip, "limit": limit, "items": items}
