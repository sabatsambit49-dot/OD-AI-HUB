from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.catalog import AcademicSession
from app.models.course import Course
from app.models.institution import Institution
from app.schemas.academic_year import AcademicYearCreate, AcademicYearUpdate, AcademicYearResponse
from app.schemas.graph import GraphDataResponse
from app.crud import academic_year_crud
from app.services import graph_data_service
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/academic-years", tags=["Academic Years"])


@router.get("", response_model=List[AcademicYearResponse])
def list_academic_years(branch_id: Optional[int] = None, skip: int = 0, limit: int = 5000, db: Session = Depends(get_db)):
    return academic_year_crud.get_academic_years(db, branch_id=branch_id, skip=skip, limit=limit)


@router.get("/overview", response_model=List[Dict[str, Any]])
def list_academic_years_overview(
    branch_id: Optional[int] = None,
    institution_id: Optional[int] = None,
    session_id: Optional[int] = None,
    search: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 1000,
    db: Session = Depends(get_db),
):
    q = (
        db.query(AcademicYear, Branch, Course, Institution)
        .join(Branch, AcademicYear.branch_id == Branch.id)
        .join(Course, Branch.course_id == Course.id)
        .outerjoin(Institution, Course.institution_id == Institution.id)
    )
    if branch_id:
        q = q.filter(AcademicYear.branch_id == branch_id)
    if institution_id:
        q = q.filter(Course.institution_id == institution_id)
    if session_id:
        q = q.filter(AcademicYear.session_id == session_id)
    labels = dict(db.query(AcademicSession.id, AcademicSession.label).all())
    if search and search.strip():
        t = f"%{search.strip()}%"
        q = q.filter(
            (AcademicYear.year_label.ilike(t))
            | (AcademicYear.college_name.ilike(t))
            | (Branch.name.ilike(t))
            | (Course.name.ilike(t))
            | (Institution.name.ilike(t))
        )
    rows = q.order_by(AcademicYear.id.desc()).offset(skip).limit(limit).all()
    return [
        {
            "id": y.id,
            "year_label": y.year_label,
            "session_id": y.session_id,
            "session_label": labels.get(y.session_id),
            "total_seats": y.total_seats,
            "student_strength": y.student_strength,
            "branch_id": y.branch_id,
            "branch_name": b.name,
            "course_id": c.id,
            "course_name": c.name,
            "institution_id": i.id if i else None,
            "college_name": y.college_name or (i.name if i else None),
            "created_at": y.created_at.isoformat() if y.created_at else None,
        }
        for y, b, c, i in rows
    ]


@router.get("/{id}", response_model=AcademicYearResponse)
def get_academic_year(id: int, db: Session = Depends(get_db)):
    year = academic_year_crud.get_academic_year(db, id)
    if not year:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return year


@router.get("/{id}/graph-data", response_model=GraphDataResponse)
def get_academic_year_graph(id: int, db: Session = Depends(get_db)):
    return graph_data_service.get_academic_year_graph_data(db, id)


@router.post("", response_model=AcademicYearResponse, status_code=status.HTTP_201_CREATED)
def create_academic_year(year_in: AcademicYearCreate, db: Session = Depends(get_db), current_user=Depends(require_role(["admin", "editor"]))):
    return academic_year_crud.create_academic_year(db, year_in)


@router.put("/{id}", response_model=AcademicYearResponse)
def update_academic_year(id: int, year_in: AcademicYearUpdate, db: Session = Depends(get_db), current_user=Depends(require_role(["admin", "editor"]))):
    year = academic_year_crud.update_academic_year(db, id, year_in)
    if not year:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return year


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_academic_year(id: int, db: Session = Depends(get_db), current_user=Depends(require_role(["admin"]))):
    success = academic_year_crud.delete_academic_year(db, id)
    if not success:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return None
