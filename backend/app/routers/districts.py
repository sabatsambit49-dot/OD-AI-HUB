from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.district import District
from app.models.institution import Institution
from app.models.state import State
from app.schemas.district import DistrictCreate, DistrictUpdate, DistrictResponse
from app.crud import district_crud
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/districts", tags=["Districts"])


@router.get("", response_model=List[DistrictResponse])
def list_districts(
    state_id: Optional[int] = None,
    state_name: Optional[str] = None,
    skip: int = 0,
    limit: int = 5000,
    db: Session = Depends(get_db)
):
    return district_crud.get_districts(db, state_id=state_id, state_name=state_name, skip=skip, limit=limit)


@router.get("/overview", response_model=List[Dict[str, Any]])
def list_districts_overview(
    state_id: Optional[int] = None,
    search: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    q = (
        db.query(
            District.id,
            District.name,
            District.state_id,
            District.lgd_code,
            State.name.label("state_name"),
            func.count(Institution.id).label("institution_count"),
        )
        .join(State, District.state_id == State.id)
        .outerjoin(Institution, Institution.district_id == District.id)
        .group_by(District.id, State.name)
    )
    if state_id:
        q = q.filter(District.state_id == state_id)
    if search and search.strip():
        t = f"%{search.strip()}%"
        q = q.filter((District.name.ilike(t)) | (State.name.ilike(t)) | (District.lgd_code.ilike(t)))
    rows = q.order_by(District.name.asc()).offset(skip).limit(limit).all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "state_id": r.state_id,
            "state_name": r.state_name,
            "lgd_code": r.lgd_code,
            "institution_count": r.institution_count,
        }
        for r in rows
    ]

@router.get("/{district_id}", response_model=DistrictResponse)
def get_district(district_id: int, db: Session = Depends(get_db)):
    district = district_crud.get_district(db, district_id)
    if not district:
        raise HTTPException(status_code=404, detail="District not found")
    return district

@router.post("", response_model=DistrictResponse, status_code=status.HTTP_201_CREATED)
def create_district(district_in: DistrictCreate, db: Session = Depends(get_db), current_user=Depends(require_role(["admin", "editor"]))):
    return district_crud.create_district(db, district_in)

@router.put("/{district_id}", response_model=DistrictResponse)
def update_district(district_id: int, district_in: DistrictUpdate, db: Session = Depends(get_db), current_user=Depends(require_role(["admin", "editor"]))):
    district = district_crud.update_district(db, district_id, district_in)
    if not district:
        raise HTTPException(status_code=404, detail="District not found")
    return district

@router.delete("/{district_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_district(district_id: int, db: Session = Depends(get_db), current_user=Depends(require_role(["admin"]))):
    success = district_crud.delete_district(db, district_id)
    if not success:
        raise HTTPException(status_code=404, detail="District not found")
    return None
