"""Keeps the master catalog linked to the records written by every entry path
(forms, CSV import, official-data sync, bulk tools).

`sync_catalog` is set-based, additive and safe to run repeatedly: it never edits or
removes an institution, program, course, branch or syllabus. It only fills the ID
columns that point at the master tables and drops links that nothing uses any more.
"""
import re
from sqlalchemy import func, text
from sqlalchemy.orm import Session
from app.models.catalog import CollegeCourse, InstitutionCourse, AcademicSession
from app.models.course import Course
from app.models.branch import Branch
from app.models.institution_program import InstitutionProgram

CURRENT_SESSION = "2026-27"
SESSION_RE = re.compile(r"^\d{4}-\d{2}$")

_PROG = "institution_programs"

_STATEMENTS = [
    # 1. master course list
    """INSERT INTO college_courses (name, name_key, level, department, created_at)
       SELECT MIN(TRIM(course_name)), LOWER(TRIM(course_name)), MIN(program_level), MIN(stream), CURRENT_TIMESTAMP
       FROM institution_programs
       WHERE TRIM(COALESCE(course_name, '')) != ''
         AND LOWER(TRIM(course_name)) NOT IN (SELECT name_key FROM college_courses)
       GROUP BY LOWER(TRIM(course_name))""",
    """INSERT INTO college_courses (name, name_key, created_at)
       SELECT MIN(TRIM(name)), LOWER(TRIM(name)), CURRENT_TIMESTAMP
       FROM courses
       WHERE institution_id IS NOT NULL AND TRIM(COALESCE(name, '')) != ''
         AND LOWER(TRIM(name)) NOT IN (SELECT name_key FROM college_courses)
       GROUP BY LOWER(TRIM(name))""",
    # 2. unlink rows that were renamed or moved to another institution
    """UPDATE institution_programs SET institution_course_id = NULL
       WHERE institution_course_id IS NOT NULL AND NOT EXISTS (
         SELECT 1 FROM institution_courses ic JOIN college_courses cc ON cc.id = ic.college_course_id
         WHERE ic.id = institution_programs.institution_course_id
           AND ic.institution_id = institution_programs.institution_id
           AND cc.name_key = LOWER(TRIM(institution_programs.course_name)))""",
    """UPDATE courses SET institution_course_id = NULL
       WHERE institution_course_id IS NOT NULL AND NOT EXISTS (
         SELECT 1 FROM institution_courses ic JOIN college_courses cc ON cc.id = ic.college_course_id
         WHERE ic.id = courses.institution_course_id
           AND ic.institution_id = courses.institution_id
           AND cc.name_key = LOWER(TRIM(courses.name)))""",
    # 3. missing institution <-> course links
    """INSERT INTO institution_courses (institution_id, college_course_id, is_manual, created_at)
       SELECT p.institution_id, cc.id,
              MAX(CASE WHEN LOWER(COALESCE(p.data_source, '')) LIKE 'manual%' THEN 1 ELSE 0 END),
              CURRENT_TIMESTAMP
       FROM institution_programs p JOIN college_courses cc ON cc.name_key = LOWER(TRIM(p.course_name))
       WHERE p.institution_course_id IS NULL AND NOT EXISTS (
         SELECT 1 FROM institution_courses ic
         WHERE ic.institution_id = p.institution_id AND ic.college_course_id = cc.id)
       GROUP BY p.institution_id, cc.id""",
    """INSERT INTO institution_courses (institution_id, college_course_id, is_manual, created_at)
       SELECT DISTINCT c.institution_id, cc.id, 1, CURRENT_TIMESTAMP
       FROM courses c JOIN college_courses cc ON cc.name_key = LOWER(TRIM(c.name))
       WHERE c.institution_id IS NOT NULL AND c.institution_course_id IS NULL AND NOT EXISTS (
         SELECT 1 FROM institution_courses ic
         WHERE ic.institution_id = c.institution_id AND ic.college_course_id = cc.id)""",
    # 4. point records at their link
    """UPDATE institution_programs SET institution_course_id = (
         SELECT ic.id FROM institution_courses ic JOIN college_courses cc ON cc.id = ic.college_course_id
         WHERE ic.institution_id = institution_programs.institution_id
           AND cc.name_key = LOWER(TRIM(institution_programs.course_name)))
       WHERE institution_course_id IS NULL""",
    """UPDATE courses SET institution_course_id = (
         SELECT ic.id FROM institution_courses ic JOIN college_courses cc ON cc.id = ic.college_course_id
         WHERE ic.institution_id = courses.institution_id
           AND cc.name_key = LOWER(TRIM(courses.name)))
       WHERE institution_course_id IS NULL AND institution_id IS NOT NULL""",
    """UPDATE institution_courses SET is_manual = 1
       WHERE is_manual = 0 AND id IN (SELECT institution_course_id FROM courses WHERE institution_course_id IS NOT NULL)""",
    # 5. a link exists only while a program or course tree uses it
    """DELETE FROM institution_courses
       WHERE NOT EXISTS (SELECT 1 FROM institution_programs p WHERE p.institution_course_id = institution_courses.id)
         AND NOT EXISTS (SELECT 1 FROM courses c WHERE c.institution_course_id = institution_courses.id)""",
    # 6. cities, taken from the institution records
    """INSERT INTO cities (district_id, name, name_key)
       SELECT i.district_id, MIN(TRIM(i.city)), LOWER(TRIM(i.city))
       FROM institutions i
       WHERE TRIM(COALESCE(i.city, '')) != '' AND NOT EXISTS (
         SELECT 1 FROM cities c WHERE c.district_id = i.district_id AND c.name_key = LOWER(TRIM(i.city)))
       GROUP BY i.district_id, LOWER(TRIM(i.city))""",
    """UPDATE institutions SET city_id = (
         SELECT c.id FROM cities c
         WHERE c.district_id = institutions.district_id AND c.name_key = LOWER(TRIM(COALESCE(institutions.city, ''))))
       WHERE COALESCE(city_id, 0) != COALESCE((
         SELECT c.id FROM cities c
         WHERE c.district_id = institutions.district_id AND c.name_key = LOWER(TRIM(COALESCE(institutions.city, '')))), 0)""",
]


def _sync_sessions(db: Session) -> None:
    known = {s.label for s in db.query(AcademicSession).all()}
    found = {CURRENT_SESSION}
    for table in ("institutions", _PROG):
        rows = db.execute(text(f"SELECT DISTINCT TRIM(academic_year) FROM {table} WHERE academic_year IS NOT NULL"))
        found.update(r[0] for r in rows if r[0] and SESSION_RE.match(r[0]))
    for label in sorted(found - known):
        db.add(AcademicSession(label=label))
    db.flush()
    if not db.query(AcademicSession).filter(AcademicSession.is_current.is_(True)).first():
        db.query(AcademicSession).filter(AcademicSession.label == CURRENT_SESSION).update({"is_current": True})


def get_or_create_hierarchy_course(db: Session, link: InstitutionCourse) -> Course:
    """The per-institution `courses` row that branches, intakes and syllabi hang from."""
    course = db.query(Course).filter(Course.institution_course_id == link.id).order_by(Course.id).first()
    if not course:
        course = Course(name=link.college_course.name, institution_id=link.institution_id,
                        institution_course_id=link.id)
        db.add(course)
        db.flush()
    return course


def find_branch(db: Session, link_id: int, name: str):
    return (
        db.query(Branch)
        .join(Course, Branch.course_id == Course.id)
        .filter(Course.institution_course_id == link_id,
                func.lower(func.trim(Branch.name)) == name.strip().lower())
        .first()
    )


def _sync_program_branches(db: Session) -> None:
    rows = (
        db.query(InstitutionProgram.institution_course_id, InstitutionProgram.branch_specialization)
        .filter(
            InstitutionProgram.institution_course_id.isnot(None),
            func.lower(func.trim(func.coalesce(InstitutionProgram.branch_specialization, ""))).notin_(["", "general"]),
        )
        .distinct()
        .all()
    )
    for link_id, name in rows:
        if not find_branch(db, link_id, name):
            course = get_or_create_hierarchy_course(db, db.get(InstitutionCourse, link_id))
            db.add(Branch(name=name.strip(), course_id=course.id))
            db.flush()


def sync_catalog(db: Session) -> None:
    db.flush()
    for statement in _STATEMENTS:
        db.execute(text(statement))
    _sync_sessions(db)
    # Intake rows labelled with a session (e.g. "2026-27") belong to that session.
    db.execute(text("""UPDATE academic_years SET session_id = (
                         SELECT s.id FROM academic_sessions s WHERE s.label = TRIM(academic_years.year_label))
                       WHERE session_id IS NULL
                         AND TRIM(year_label) IN (SELECT label FROM academic_sessions)"""))
    _sync_program_branches(db)
    db.commit()


def current_session(db: Session) -> AcademicSession:
    return (
        db.query(AcademicSession).filter(AcademicSession.is_current.is_(True)).first()
        or db.query(AcademicSession).order_by(AcademicSession.label.desc()).first()
    )
