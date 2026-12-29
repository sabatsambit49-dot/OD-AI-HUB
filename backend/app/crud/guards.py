"""Refuse to delete a master record while institutions still point at it
(the database would silently cascade-delete them)."""
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.district import District
from app.models.institution import Institution


def ensure_unused(db: Session, what: str, ids: list[int]) -> None:
    q = db.query(func.count(Institution.id))
    if what == "state":
        q = q.join(District, Institution.district_id == District.id).filter(District.state_id.in_(ids))
    elif what == "district":
        q = q.filter(Institution.district_id.in_(ids))
    else:
        q = q.filter(Institution.institution_type_id.in_(ids))
    used = q.scalar()
    if used:
        raise HTTPException(
            status_code=409,
            detail=f"{used} institution(s) use this {what}. Move or delete those institutions first.",
        )
