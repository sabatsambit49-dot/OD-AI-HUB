from typing import Optional
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.catalog import AcademicSession
from app.services.catalog_service import current_session, sync_catalog
from app.schemas.academic_year import AcademicYearCreate, AcademicYearUpdate


def _check_session(db: Session, session_id: Optional[int]):
    if session_id is not None and not db.get(AcademicSession, session_id):
        raise HTTPException(status_code=404, detail="Academic year session not found")


def get_academic_year(db: Session, year_id: int):
    return db.query(AcademicYear).filter(AcademicYear.id == year_id).first()


def get_academic_years(db: Session, branch_id: Optional[int] = None, skip: int = 0, limit: int = 5000):
    query = db.query(AcademicYear)
    if branch_id:
        query = query.filter(AcademicYear.branch_id == branch_id)
    return query.offset(skip).limit(limit).all()


def create_academic_year(db: Session, year_in: AcademicYearCreate):
    clean_label = year_in.year_label.strip()
    _check_session(db, year_in.session_id)
    # An explicit choice wins, then a label that names a session, then the current one.
    named = db.query(AcademicSession).filter(AcademicSession.label == clean_label).first()
    default = named or current_session(db)
    session_id = year_in.session_id or (default.id if default else None)
    dup = (
        db.query(AcademicYear)
        .filter(
            AcademicYear.branch_id == year_in.branch_id,
            func.lower(func.trim(AcademicYear.year_label)) == clean_label.lower(),
            func.coalesce(AcademicYear.session_id, 0) == (session_id or 0),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Academic year '{clean_label}' already exists for this branch")
    db_year = AcademicYear(
        year_label=clean_label,
        total_seats=year_in.total_seats,
        student_strength=year_in.student_strength,
        session_id=session_id,
        branch_id=year_in.branch_id,
        college_name=year_in.college_name,
    )
    db.add(db_year)
    db.commit()
    db.refresh(db_year)
    return db_year


def update_academic_year(db: Session, year_id: int, year_in: AcademicYearUpdate):
    db_year = get_academic_year(db, year_id)
    if db_year:
        next_label = year_in.year_label.strip() if year_in.year_label is not None else db_year.year_label
        next_branch = year_in.branch_id if year_in.branch_id is not None else db_year.branch_id
        dup = (
            db.query(AcademicYear)
            .filter(
                AcademicYear.id != year_id,
                AcademicYear.branch_id == next_branch,
                func.lower(func.trim(AcademicYear.year_label)) == next_label.lower(),
                func.coalesce(AcademicYear.session_id, 0) == (year_in.session_id or db_year.session_id or 0),
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Academic year '{next_label}' already exists for this branch")
        if year_in.session_id is not None:
            _check_session(db, year_in.session_id)
            db_year.session_id = year_in.session_id
        db_year.year_label = next_label
        db_year.branch_id = next_branch
        if year_in.total_seats is not None:
            db_year.total_seats = year_in.total_seats
        if year_in.student_strength is not None:
            db_year.student_strength = year_in.student_strength
        if year_in.college_name is not None:
            db_year.college_name = year_in.college_name
        db.commit()
        db.refresh(db_year)
    return db_year


def delete_academic_year(db: Session, year_id: int):
    db_year = get_academic_year(db, year_id)
    if db_year:
        db.delete(db_year)
        db.commit()
        return True
    return False


def get_or_create_for_session(db: Session, branch_id: int, session_id: int) -> AcademicYear:
    """The intake record a syllabus attaches to for one branch in one session."""
    sync_catalog(db)
    session = db.get(AcademicSession, session_id)
    if not session or not db.get(Branch, branch_id):
        raise HTTPException(status_code=404, detail="Branch or academic year not found")
    year = (
        db.query(AcademicYear)
        .filter(AcademicYear.branch_id == branch_id, AcademicYear.session_id == session_id)
        .order_by(AcademicYear.id)
        .first()
    )
    if not year:
        year = AcademicYear(branch_id=branch_id, session_id=session_id, year_label=session.label,
                            total_seats=0, student_strength=0)
        db.add(year)
        db.commit()
        db.refresh(year)
    return year
