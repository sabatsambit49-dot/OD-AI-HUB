from typing import Optional
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.course import Course
from app.schemas.course import CourseCreate, CourseUpdate


def get_course(db: Session, course_id: int):
    return db.query(Course).filter(Course.id == course_id).first()


def get_courses(db: Session, institution_id: Optional[int] = None, skip: int = 0, limit: int = 5000):
    # Hierarchy (college) courses always belong to an institution; Academy courses do not.
    query = db.query(Course).filter(Course.institution_id.isnot(None))
    if institution_id:
        query = query.filter(Course.institution_id == institution_id)
    return query.order_by(Course.id).offset(skip).limit(limit).all()


def create_course(db: Session, course_in: CourseCreate):
    clean_name = course_in.name.strip()
    if course_in.institution_id is not None:
        dup = (
            db.query(Course)
            .filter(
                Course.institution_id == course_in.institution_id,
                func.lower(func.trim(Course.name)) == clean_name.lower(),
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Course '{clean_name}' already exists for this institution")
    db_course = Course(
        name=clean_name,
        title=clean_name,
        description=course_in.description,
        short_description=course_in.description,
        institution_id=course_in.institution_id,
    )
    db.add(db_course)
    db.commit()
    db.refresh(db_course)
    return db_course


def update_course(db: Session, course_id: int, course_in: CourseUpdate):
    db_course = get_course(db, course_id)
    if db_course:
        next_name = course_in.name.strip() if course_in.name is not None else db_course.name
        next_inst = course_in.institution_id if course_in.institution_id is not None else db_course.institution_id
        if next_inst is not None:
            dup = (
                db.query(Course)
                .filter(
                    Course.id != course_id,
                    Course.institution_id == next_inst,
                    func.lower(func.trim(Course.name)) == next_name.lower(),
                )
                .first()
            )
            if dup:
                raise HTTPException(status_code=409, detail=f"Course '{next_name}' already exists for this institution")
        if course_in.name is not None:
            db_course.name = next_name
            db_course.title = next_name
        if course_in.description is not None:
            db_course.description = course_in.description
            db_course.short_description = course_in.description
        if course_in.institution_id is not None:
            db_course.institution_id = course_in.institution_id
        db.commit()
        db.refresh(db_course)
    return db_course


def delete_course(db: Session, course_id: int):
    db_course = get_course(db, course_id)
    if db_course:
        db.delete(db_course)
        db.commit()
        return True
    return False
