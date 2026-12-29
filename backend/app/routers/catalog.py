"""Connected master data: locations, unique college courses, institution-course links,
their branches and academic sessions."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.catalog import CollegeCourse, InstitutionCourse, City, AcademicSession
from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.state import State
from app.models.syllabus_entry import SyllabusEntry
from app.services import catalog_service as svc, audit_service
from app.utils.auth_utils import require_role
from app.utils.security_helpers import remove_uploaded_file

router = APIRouter(prefix="/catalog", tags=["Connected Catalog"])
STAFF = require_role(["admin", "editor"])
ADMIN = require_role(["admin"])


def _clean(value: Optional[str], what: str = "Name") -> str:
    value = " ".join((value or "").split())
    if not value:
        raise HTTPException(status_code=400, detail=f"{what} cannot be empty")
    return value


def _get(db: Session, model, ident: int, what: str):
    obj = db.get(model, ident)
    if not obj:
        raise HTTPException(status_code=404, detail=f"{what} not found")
    return obj


def _page(query, skip: int, limit: int):
    return query.count(), query.offset(skip).limit(limit).all()


# ---- locations ---------------------------------------------------------------------------
@router.get("/locations")
def list_locations(
    institution_id: Optional[int] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Institution -> City -> District -> State, read straight from the institution records."""
    svc.sync_catalog(db)
    q = (
        db.query(Institution, District, State)
        .join(District, Institution.district_id == District.id)
        .join(State, District.state_id == State.id)
    )
    if institution_id:
        q = q.filter(Institution.id == institution_id)
    if state_id:
        q = q.filter(State.id == state_id)
    if district_id:
        q = q.filter(District.id == district_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(or_(Institution.name.ilike(term), Institution.city.ilike(term), District.name.ilike(term)))
    total, rows = _page(q.order_by(State.name, District.name, Institution.name), skip, limit)
    return {
        "total": total,
        "items": [
            {"institution_id": i.id, "institution_name": i.name, "city": i.city, "city_id": i.city_id,
             "district": d.name, "district_id": d.id, "state": s.name, "state_id": s.id}
            for i, d, s in rows
        ],
    }


@router.get("/locations/districts")
def list_used_districts(state_id: Optional[int] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    """Each district that has institutions, once, with its institution count and cities."""
    svc.sync_catalog(db)
    q = (
        db.query(District.id, District.name, State.id, State.name, func.count(Institution.id))
        .join(State, District.state_id == State.id)
        .join(Institution, Institution.district_id == District.id)
        .group_by(District.id, District.name, State.id, State.name)
    )
    if state_id:
        q = q.filter(State.id == state_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(or_(District.name.ilike(term), State.name.ilike(term)))
    cities = {}
    for district_id, name in (
        db.query(City.district_id, City.name)
        .join(Institution, Institution.city_id == City.id)
        .distinct().order_by(City.name)
    ):
        cities.setdefault(district_id, []).append(name)
    return [
        {"district_id": d, "district": dn, "state_id": s, "state": sn, "institution_count": n,
         "cities": cities.get(d, [])}
        for d, dn, s, sn, n in q.order_by(State.name, District.name)
    ]


class CityIn(BaseModel):
    name: str
    district_id: int


@router.get("/cities")
def list_cities(district_id: Optional[int] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    svc.sync_catalog(db)
    q = (
        db.query(City, District.name, State.name, func.count(Institution.id))
        .join(District, City.district_id == District.id)
        .join(State, District.state_id == State.id)
        .outerjoin(Institution, Institution.city_id == City.id)
        .group_by(City.id, District.name, State.name)
    )
    if district_id:
        q = q.filter(City.district_id == district_id)
    if search and search.strip():
        q = q.filter(City.name.ilike(f"%{search.strip()}%"))
    return [
        {"id": c.id, "name": c.name, "district_id": c.district_id, "district": d, "state": s,
         "institution_count": n}
        for c, d, s, n in q.order_by(City.name).limit(2000)
    ]


def _check_city(db: Session, name: str, district_id: int, exclude: Optional[int] = None):
    _get(db, District, district_id, "District")
    q = db.query(City).filter(City.district_id == district_id, City.name_key == name.lower())
    if exclude:
        q = q.filter(City.id != exclude)
    if q.first():
        raise HTTPException(status_code=409, detail=f"City '{name}' already exists in this district")


@router.post("/cities", status_code=status.HTTP_201_CREATED)
def create_city(body: CityIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    name = _clean(body.name, "City")
    _check_city(db, name, body.district_id)
    city = City(name=name, name_key=name.lower(), district_id=body.district_id)
    db.add(city)
    db.commit()
    return {"id": city.id, "name": city.name}


@router.put("/cities/{city_id}")
def update_city(city_id: int, body: CityIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    city = _get(db, City, city_id, "City")
    name = _clean(body.name, "City")
    _check_city(db, name, body.district_id, exclude=city_id)
    city.name, city.name_key, city.district_id = name, name.lower(), body.district_id
    # The institutions in this city follow the rename / move.
    db.query(Institution).filter(Institution.city_id == city_id).update(
        {"city": name, "district_id": body.district_id}, synchronize_session=False)
    db.commit()
    return {"id": city.id, "name": city.name}


@router.delete("/cities/{city_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_city(city_id: int, db: Session = Depends(get_db), user=Depends(ADMIN)):
    city = _get(db, City, city_id, "City")
    used = db.query(func.count(Institution.id)).filter(Institution.city_id == city_id).scalar()
    if used:
        raise HTTPException(status_code=409, detail=f"{used} institution(s) are in this city. Change them first.")
    db.delete(city)
    db.commit()


# ---- master course list ------------------------------------------------------------------
class CourseIn(BaseModel):
    name: str
    level: Optional[str] = None
    department: Optional[str] = None


@router.get("/courses")
def list_master_courses(
    institution_id: Optional[int] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Every course once. With `institution_id`, only that institution's courses."""
    svc.sync_catalog(db)
    q = (
        db.query(CollegeCourse, func.count(InstitutionCourse.id))
        .outerjoin(InstitutionCourse, InstitutionCourse.college_course_id == CollegeCourse.id)
        .group_by(CollegeCourse.id)
    )
    if institution_id:
        q = q.filter(CollegeCourse.id.in_(
            db.query(InstitutionCourse.college_course_id).filter(InstitutionCourse.institution_id == institution_id)))
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(or_(CollegeCourse.name.ilike(term), CollegeCourse.department.ilike(term)))
    total, rows = _page(q.order_by(CollegeCourse.name), skip, limit)
    return {
        "total": total,
        "items": [{"id": c.id, "name": c.name, "level": c.level, "department": c.department,
                   "institution_count": n} for c, n in rows],
    }


def _check_course_name(db: Session, name: str, exclude: Optional[int] = None):
    q = db.query(CollegeCourse).filter(CollegeCourse.name_key == name.lower())
    if exclude:
        q = q.filter(CollegeCourse.id != exclude)
    if q.first():
        raise HTTPException(status_code=409, detail=f"Course '{name}' already exists")


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_master_course(body: CourseIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    name = _clean(body.name)
    _check_course_name(db, name)
    course = CollegeCourse(name=name, name_key=name.lower(), level=body.level, department=body.department)
    db.add(course)
    db.commit()
    return {"id": course.id, "name": course.name}


@router.put("/courses/{course_id}")
def update_master_course(course_id: int, body: CourseIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    svc.sync_catalog(db)
    course = _get(db, CollegeCourse, course_id, "Course")
    name = _clean(body.name)
    _check_course_name(db, name, exclude=course_id)
    links = db.query(InstitutionCourse.id).filter(InstitutionCourse.college_course_id == course_id)
    course.name, course.name_key = name, name.lower()
    course.level, course.department = body.level or None, body.department or None
    # A rename reaches every institution that offers the course.
    db.query(InstitutionProgram).filter(InstitutionProgram.institution_course_id.in_(links)).update(
        {"course_name": name}, synchronize_session=False)
    db.query(Course).filter(Course.institution_course_id.in_(links)).update(
        {"name": name, "title": name}, synchronize_session=False)
    db.commit()
    return {"id": course.id, "name": course.name}


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_master_course(course_id: int, db: Session = Depends(get_db), user=Depends(ADMIN)):
    svc.sync_catalog(db)
    course = _get(db, CollegeCourse, course_id, "Course")
    used = db.query(func.count(InstitutionCourse.id)).filter(InstitutionCourse.college_course_id == course_id).scalar()
    if used:
        raise HTTPException(status_code=409,
                            detail=f"{used} institution(s) offer this course. Remove it from them first.")
    db.delete(course)
    db.commit()


# ---- institution <-> course --------------------------------------------------------------
class LinkIn(BaseModel):
    institution_id: int
    course_id: Optional[int] = None
    name: Optional[str] = None
    level: Optional[str] = None
    department: Optional[str] = None
    academic_year: Optional[str] = None


class LinkUpdate(BaseModel):
    level: str
    department: Optional[str] = None


@router.get("/institution-courses")
def list_links(
    institution_id: Optional[int] = None,
    course_id: Optional[int] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    svc.sync_catalog(db)
    q = (
        db.query(InstitutionCourse, CollegeCourse, Institution)
        .join(CollegeCourse, InstitutionCourse.college_course_id == CollegeCourse.id)
        .join(Institution, InstitutionCourse.institution_id == Institution.id)
    )
    if institution_id:
        q = q.filter(Institution.id == institution_id)
    if course_id:
        q = q.filter(CollegeCourse.id == course_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(or_(CollegeCourse.name.ilike(term), Institution.name.ilike(term)))
    total, rows = _page(q.order_by(Institution.name, CollegeCourse.name), skip, limit)

    ids = [link.id for link, _, _ in rows]
    programs, branches = {}, {}
    for p in db.query(InstitutionProgram).filter(InstitutionProgram.institution_course_id.in_(ids)):
        programs.setdefault(p.institution_course_id, []).append(p)
    for link_id, n in (
        db.query(Course.institution_course_id, func.count(Branch.id))
        .join(Branch, Branch.course_id == Course.id)
        .filter(Course.institution_course_id.in_(ids))
        .group_by(Course.institution_course_id)
    ):
        branches[link_id] = n

    items = []
    for link, course, inst in rows:
        mine = sorted(programs.get(link.id, []), key=lambda p: p.academic_year or "", reverse=True)
        items.append({
            "id": link.id,
            "institution_id": inst.id,
            "institution_name": inst.name,
            "course_id": course.id,
            "course_name": course.name,
            "level": mine[0].program_level if mine else course.level,
            "department": mine[0].stream if mine else course.department,
            "academic_years": sorted({p.academic_year for p in mine if p.academic_year}, reverse=True),
            "branch_count": branches.get(link.id, 0),
        })
    return {"total": total, "items": items}


@router.post("/institution-courses", status_code=status.HTTP_201_CREATED)
def create_link(body: LinkIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    svc.sync_catalog(db)
    inst = _get(db, Institution, body.institution_id, "Institution")
    if body.course_id:
        course = _get(db, CollegeCourse, body.course_id, "Course")
    else:
        name = _clean(body.name, "Course name")
        course = db.query(CollegeCourse).filter(CollegeCourse.name_key == name.lower()).first()
        if not course:
            course = CollegeCourse(name=name, name_key=name.lower(), level=body.level, department=body.department)
            db.add(course)
            db.flush()
    if db.query(InstitutionCourse).filter(InstitutionCourse.institution_id == inst.id,
                                          InstitutionCourse.college_course_id == course.id).first():
        raise HTTPException(status_code=409, detail=f"{inst.name} already offers '{course.name}'")
    link = InstitutionCourse(institution_id=inst.id, college_course_id=course.id, is_manual=True)
    db.add(link)
    db.flush()
    year = (body.academic_year or "").strip() or svc.current_session(db).label
    # The program record is what Analytics, search and the public profile read.
    db.add(InstitutionProgram(
        institution_id=inst.id, institution_course_id=link.id, course_name=course.name,
        program_level=body.level or course.level or "UG", stream=body.department or course.department,
        academic_year=year, affiliating_university=inst.affiliating_university,
        verification_status="Pending Verification", data_source="Manual Entry",
    ))
    db.commit()
    return {"id": link.id, "course_id": course.id}


@router.put("/institution-courses/{link_id}")
def update_link(link_id: int, body: LinkUpdate, db: Session = Depends(get_db), user=Depends(STAFF)):
    _get(db, InstitutionCourse, link_id, "Institution course")
    db.query(InstitutionProgram).filter(InstitutionProgram.institution_course_id == link_id).update(
        {"program_level": _clean(body.level, "Level"), "stream": (body.department or "").strip() or None},
        synchronize_session=False)
    db.commit()
    return {"id": link_id}


@router.delete("/institution-courses/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(link_id: int, db: Session = Depends(get_db), user=Depends(ADMIN)):
    """Removes this institution's offering: programs, branches, intakes and syllabi."""
    link = _get(db, InstitutionCourse, link_id, "Institution course")
    name, institution_id = link.college_course.name, link.institution_id
    courses = db.query(Course).filter(Course.institution_course_id == link_id).all()
    files = [
        url for (url,) in db.query(SyllabusEntry.file_url)
        .join(AcademicYear, SyllabusEntry.academic_year_id == AcademicYear.id)
        .join(Branch, AcademicYear.branch_id == Branch.id)
        .filter(Branch.course_id.in_([c.id for c in courses]))
    ]
    for course in courses:
        db.delete(course)
    db.query(InstitutionProgram).filter(InstitutionProgram.institution_course_id == link_id).delete(
        synchronize_session=False)
    db.flush()
    db.delete(link)
    db.commit()
    for url in files:
        remove_uploaded_file(url)
    audit_service.record_audit_log(db, entity_type="institution", entity_id=institution_id, entity_name=name,
                                   action="REMOVE_COURSE", user=user)


# ---- branches of one institution's course ------------------------------------------------
class NameIn(BaseModel):
    name: str


@router.get("/institution-courses/{link_id}/branches")
def list_link_branches(link_id: int, db: Session = Depends(get_db)):
    svc.sync_catalog(db)
    _get(db, InstitutionCourse, link_id, "Institution course")
    q = (
        db.query(Branch, func.count(AcademicYear.id))
        .join(Course, Branch.course_id == Course.id)
        .outerjoin(AcademicYear, AcademicYear.branch_id == Branch.id)
        .filter(Course.institution_course_id == link_id)
        .group_by(Branch.id)
        .order_by(Branch.name)
    )
    return [{"id": b.id, "name": b.name, "intake_count": n} for b, n in q]


@router.post("/institution-courses/{link_id}/branches", status_code=status.HTTP_201_CREATED)
def create_link_branch(link_id: int, body: NameIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    svc.sync_catalog(db)
    link = _get(db, InstitutionCourse, link_id, "Institution course")
    name = _clean(body.name, "Branch")
    if svc.find_branch(db, link_id, name):
        raise HTTPException(status_code=409, detail=f"Branch '{name}' already exists for this course")
    branch = Branch(name=name, course_id=svc.get_or_create_hierarchy_course(db, link).id)
    db.add(branch)
    db.commit()
    return {"id": branch.id, "name": branch.name}


# ---- academic sessions -------------------------------------------------------------------
class SessionIn(BaseModel):
    label: str = Field(..., pattern=svc.SESSION_RE.pattern)
    is_current: bool = False


def _session_usage(db: Session, session: AcademicSession) -> int:
    return (
        db.query(func.count(Institution.id)).filter(Institution.academic_year == session.label).scalar()
        + db.query(func.count(InstitutionProgram.id)).filter(InstitutionProgram.academic_year == session.label).scalar()
        + db.query(func.count(AcademicYear.id)).filter(AcademicYear.session_id == session.id).scalar()
    )


def _make_current(db: Session, session: AcademicSession):
    db.query(AcademicSession).update({"is_current": False})
    session.is_current = True


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db)):
    svc.sync_catalog(db)
    return [
        {"id": s.id, "label": s.label, "is_current": s.is_current, "usage": _session_usage(db, s)}
        for s in db.query(AcademicSession).order_by(AcademicSession.label.desc())
    ]


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(body: SessionIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    if db.query(AcademicSession).filter(AcademicSession.label == body.label).first():
        raise HTTPException(status_code=409, detail=f"Academic year {body.label} already exists")
    session = AcademicSession(label=body.label)
    db.add(session)
    db.flush()
    if body.is_current:
        _make_current(db, session)
    db.commit()
    return {"id": session.id, "label": session.label}


@router.put("/sessions/{session_id}")
def update_session(session_id: int, body: SessionIn, db: Session = Depends(get_db), user=Depends(STAFF)):
    session = _get(db, AcademicSession, session_id, "Academic year")
    if body.label != session.label:
        if db.query(AcademicSession).filter(AcademicSession.label == body.label).first():
            raise HTTPException(status_code=409, detail=f"Academic year {body.label} already exists")
        for model in (Institution, InstitutionProgram):
            db.query(model).filter(model.academic_year == session.label).update(
                {"academic_year": body.label}, synchronize_session=False)
        session.label = body.label
    if body.is_current:
        _make_current(db, session)
    db.commit()
    return {"id": session.id, "label": session.label}


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int, db: Session = Depends(get_db), user=Depends(ADMIN)):
    session = _get(db, AcademicSession, session_id, "Academic year")
    if session.is_current:
        raise HTTPException(status_code=409, detail="Make another academic year current first")
    used = _session_usage(db, session)
    if used:
        raise HTTPException(status_code=409, detail=f"{used} record(s) use this academic year")
    db.delete(session)
    db.commit()
