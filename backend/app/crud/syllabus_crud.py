from typing import Optional
from sqlalchemy.orm import Session
from app.models.syllabus_entry import SyllabusEntry
from app.schemas.syllabus_entry import SyllabusEntryCreate, SyllabusEntryUpdate

def get_syllabus_entry(db: Session, syllabus_id: int):
    return db.query(SyllabusEntry).filter(SyllabusEntry.id == syllabus_id).first()

def get_syllabus_by_academic_year(db: Session, academic_year_id: int):
    return db.query(SyllabusEntry).filter(SyllabusEntry.academic_year_id == academic_year_id).all()

def get_syllabus_by_branch(db: Session, branch_id: int):
    from app.models.academic_year import AcademicYear
    return db.query(SyllabusEntry).join(AcademicYear).filter(AcademicYear.branch_id == branch_id).all()

def list_syllabus_overview(db: Session, institution_id=None, course_id=None, branch_id=None, skip=0, limit=5000, session_id=None):
    from app.models.academic_year import AcademicYear
    from app.models.branch import Branch
    from app.models.course import Course
    from app.models.institution import Institution
    q = (
        db.query(SyllabusEntry, AcademicYear, Branch, Course, Institution)
        .join(AcademicYear, SyllabusEntry.academic_year_id == AcademicYear.id)
        .join(Branch, AcademicYear.branch_id == Branch.id)
        .join(Course, Branch.course_id == Course.id)
        .join(Institution, Course.institution_id == Institution.id)
    )
    if institution_id:
        q = q.filter(Institution.id == institution_id)
    if course_id:
        q = q.filter(Course.id == course_id)
    if branch_id:
        q = q.filter(Branch.id == branch_id)
    if session_id:
        q = q.filter(AcademicYear.session_id == session_id)
    from app.models.catalog import AcademicSession
    labels = dict(db.query(AcademicSession.id, AcademicSession.label).all())
    rows = q.order_by(SyllabusEntry.id.desc()).offset(skip).limit(limit).all()
    return [
        {
            "id": s.id,
            "title": s.title,
            "content_text": s.content_text,
            "file_url": s.file_url,
            "has_text": bool(s.content_text),
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "academic_year_id": y.id,
            "year_label": y.year_label,
            "session_id": y.session_id,
            "session_label": labels.get(y.session_id),
            "branch_id": b.id,
            "branch_name": b.name,
            "course_id": c.id,
            "institution_course_id": c.institution_course_id,
            "course_name": c.name,
            "institution_id": i.id,
            "institution_name": i.name,
        }
        for s, y, b, c, i in rows
    ]

def create_syllabus_entry(db: Session, syllabus_in: SyllabusEntryCreate):
    db_entry = SyllabusEntry(
        title=syllabus_in.title,
        content_text=syllabus_in.content_text,
        file_url=syllabus_in.file_url,
        academic_year_id=syllabus_in.academic_year_id
    )
    db.add(db_entry)
    db.commit()
    db.refresh(db_entry)
    return db_entry

def update_syllabus_entry(db: Session, syllabus_id: int, syllabus_in: SyllabusEntryUpdate):
    db_entry = get_syllabus_entry(db, syllabus_id)
    if db_entry:
        if syllabus_in.title is not None:
            db_entry.title = syllabus_in.title
        if syllabus_in.content_text is not None:
            db_entry.content_text = syllabus_in.content_text
        if syllabus_in.file_url is not None:
            db_entry.file_url = syllabus_in.file_url
        if syllabus_in.academic_year_id is not None:
            db_entry.academic_year_id = syllabus_in.academic_year_id
        db.commit()
        db.refresh(db_entry)
    return db_entry

def delete_syllabus_entry(db: Session, syllabus_id: int):
    db_entry = get_syllabus_entry(db, syllabus_id)
    if db_entry:
        db.delete(db_entry)
        db.commit()
        return True
    return False
