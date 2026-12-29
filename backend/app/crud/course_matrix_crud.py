from typing import Optional, List
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.course_matrix_college import CourseMatrixCollege
from app.schemas.course_matrix import CourseMatrixCollegeCreate, CourseMatrixCollegeUpdate


def _clean_courses(courses: Optional[List[str]]) -> List[str]:
    seen = set()
    result = []
    for raw in courses or []:
        c = (raw or "").strip()
        if c and c.lower() not in seen:
            seen.add(c.lower())
            result.append(c)
    return result


def get_college(db: Session, college_id: int) -> Optional[CourseMatrixCollege]:
    return db.query(CourseMatrixCollege).filter(CourseMatrixCollege.id == college_id).first()


def get_colleges(
    db: Session,
    city: Optional[str] = None,
    skip: int = 0,
    limit: int = 5000
) -> List[CourseMatrixCollege]:
    query = db.query(CourseMatrixCollege)
    if city:
        query = query.filter(func.lower(func.trim(CourseMatrixCollege.city)) == city.strip().lower())
    return query.order_by(CourseMatrixCollege.name.asc()).offset(skip).limit(limit).all()


def create_college(db: Session, college_in: CourseMatrixCollegeCreate) -> CourseMatrixCollege:
    clean_name = (college_in.name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=422, detail="College name cannot be empty")
    clean_city = (college_in.city or "").strip() or None

    # Prevent duplicate college entries (case-insensitive within same city or globally when no city)
    q = db.query(CourseMatrixCollege).filter(
        func.lower(func.trim(CourseMatrixCollege.name)) == clean_name.lower()
    )
    if clean_city:
        q = q.filter(func.lower(func.trim(func.coalesce(CourseMatrixCollege.city, ""))) == clean_city.lower())
    if q.first():
        raise HTTPException(status_code=409, detail=f"College '{clean_name}' already exists in the Course Matrix")

    db_college = CourseMatrixCollege(
        name=clean_name,
        city=clean_city,
        courses_offered=_clean_courses(college_in.courses_offered),
    )
    db.add(db_college)
    db.commit()
    db.refresh(db_college)
    return db_college


def update_college(db: Session, college_id: int, college_in: CourseMatrixCollegeUpdate) -> Optional[CourseMatrixCollege]:
    db_college = get_college(db, college_id)
    if db_college:
        if college_in.name is not None:
            clean_name = college_in.name.strip()
            if not clean_name:
                raise HTTPException(status_code=422, detail="College name cannot be empty")
            db_college.name = clean_name
        if college_in.city is not None:
            db_college.city = college_in.city.strip() or None
        if college_in.courses_offered is not None:
            db_college.courses_offered = _clean_courses(college_in.courses_offered)
        db.commit()
        db.refresh(db_college)
    return db_college


def delete_college(db: Session, college_id: int) -> bool:
    db_college = get_college(db, college_id)
    if db_college:
        db.delete(db_college)
        db.commit()
        return True
    return False


def get_college_cities(db: Session) -> List[str]:
    cities = (
        db.query(func.trim(CourseMatrixCollege.city))
        .filter(CourseMatrixCollege.city.isnot(None), func.trim(CourseMatrixCollege.city) != "")
        .distinct()
        .all()
    )
    return sorted({city[0] for city in cities if city[0]})
