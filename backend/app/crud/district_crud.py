from app.crud.guards import ensure_unused
from typing import Optional
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.district import District
from app.models.state import State
from app.schemas.district import DistrictCreate, DistrictUpdate


def get_district(db: Session, district_id: int):
    return db.query(District).filter(District.id == district_id).first()


def get_districts(
    db: Session,
    state_id: Optional[int] = None,
    state_name: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 5000,
):
    query = db.query(District)
    if state_id:
        query = query.filter(District.state_id == state_id)
    elif state_name and state_name.strip():
        query = query.join(State, District.state_id == State.id).filter(
            func.lower(func.trim(State.name)) == state_name.strip().lower()
        )
    if search and search.strip():
        query = query.filter(District.name.ilike(f"%{search.strip()}%"))
    return query.order_by(District.name.asc()).offset(skip).limit(limit).all()


def create_district(db: Session, district_in: DistrictCreate):
    clean_name = district_in.name.strip()
    dup = (
        db.query(District)
        .filter(
            District.state_id == district_in.state_id,
            func.lower(func.trim(District.name)) == clean_name.lower(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"District '{clean_name}' already exists in this state")
    db_district = District(
        name=clean_name,
        state_id=district_in.state_id,
        lgd_code=district_in.lgd_code,
    )
    db.add(db_district)
    db.commit()
    db.refresh(db_district)
    return db_district


def update_district(db: Session, district_id: int, district_in: DistrictUpdate):
    db_district = get_district(db, district_id)
    if db_district:
        next_name = district_in.name.strip() if district_in.name is not None else db_district.name
        next_state = district_in.state_id if district_in.state_id is not None else db_district.state_id
        dup = (
            db.query(District)
            .filter(
                District.id != district_id,
                District.state_id == next_state,
                func.lower(func.trim(District.name)) == next_name.lower(),
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"District '{next_name}' already exists in this state")
        db_district.name = next_name
        db_district.state_id = next_state
        if district_in.lgd_code is not None:
            db_district.lgd_code = district_in.lgd_code
        db.commit()
        db.refresh(db_district)
    return db_district


def delete_district(db: Session, district_id: int):
    ensure_unused(db, "district", [district_id])
    db_district = get_district(db, district_id)
    if db_district:
        db.delete(db_district)
        db.commit()
        return True
    return False
