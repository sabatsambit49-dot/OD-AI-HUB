from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.district import District
from app.models.state import State
from app.models.institution_type import InstitutionType
from app.models.course import Course
from app.models.branch import Branch


def _key(column):
    """Normalised name: 'Odisha ' and 'odisha' are the same value."""
    return func.lower(func.trim(column))


def _institutions_with_course(db: Session, name_filter):
    return db.query(Course.institution_id).filter(Course.institution_id.isnot(None), name_filter)


def _institutions_with_branch(db: Session, name_filter):
    return (
        db.query(Course.institution_id)
        .join(Branch, Branch.course_id == Course.id)
        .filter(Course.institution_id.isnot(None), name_filter)
    )


SORTS = {
    "name_asc": lambda: Institution.name.asc(),
    "name_desc": lambda: Institution.name.desc(),
    "newest": lambda: Institution.id.desc(),
    "oldest": lambda: Institution.id.asc(),
}


def _filtered_institutions_query(
    db: Session,
    query: Optional[str] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    city: Optional[str] = None,
    type_name: Optional[str] = None,
    category: Optional[str] = None,
    affiliating_university: Optional[str] = None,
    course: Optional[str] = None,
    program_level: Optional[str] = None,
    management_type: Optional[str] = None,
    has_programs: Optional[bool] = None,
    verification_status: Optional[str] = None,
):
    q = (
        db.query(Institution)
        .join(District, Institution.district_id == District.id)
        .join(State, District.state_id == State.id)
        .join(InstitutionType, Institution.institution_type_id == InstitutionType.id)
    )

    if state_id:
        q = q.filter(District.state_id == state_id)
    if district_id:
        q = q.filter(Institution.district_id == district_id)
    if type_id:
        q = q.filter(Institution.institution_type_id == type_id)
    if state_name and state_name.strip():
        q = q.filter(_key(State.name) == state_name.strip().lower())
    if district_name and district_name.strip():
        q = q.filter(_key(District.name) == district_name.strip().lower())
    if city and city.strip():
        city_term = f"%{city.strip()}%"
        q = q.filter(
            or_(
                Institution.city.ilike(city_term),
                District.name.ilike(city_term),
                Institution.address.ilike(city_term),
            )
        )
    if type_name and type_name.strip():
        q = q.filter(_key(InstitutionType.name) == type_name.strip().lower())
    if category and category.strip():
        q = q.filter(_key(InstitutionType.category) == category.strip().lower())
    if affiliating_university and affiliating_university.strip():
        uni_term = f"%{affiliating_university.strip()}%"
        q = q.filter(
            or_(
                Institution.affiliating_university.ilike(uni_term),
                Institution.id.in_(
                    db.query(InstitutionProgram.institution_id).filter(
                        InstitutionProgram.affiliating_university.ilike(uni_term)
                    )
                ),
            )
        )
    if management_type and management_type.strip():
        q = q.filter(Institution.management_type.ilike(f"%{management_type.strip()}%"))
    if verification_status and verification_status.strip():
        q = q.filter(_key(Institution.verification_status) == verification_status.strip().lower())
    if course and course.strip():
        c_term = f"%{course.strip()}%"
        q = q.filter(
            or_(
                Institution.id.in_(_institutions_with_course(db, Course.name.ilike(c_term))),
                Institution.id.in_(_institutions_with_branch(db, Branch.name.ilike(c_term))),
                Institution.id.in_(
                    db.query(InstitutionProgram.institution_id).filter(
                        or_(
                            InstitutionProgram.course_name.ilike(c_term),
                            InstitutionProgram.stream.ilike(c_term),
                            InstitutionProgram.branch_specialization.ilike(c_term),
                        )
                    )
                ),
            )
        )
    if program_level and program_level.strip():
        lvl = program_level.strip().lower()
        q = q.filter(
            Institution.id.in_(
                db.query(InstitutionProgram.institution_id).filter(
                    func.lower(func.trim(InstitutionProgram.program_level)) == lvl
                )
            )
        )
    if has_programs:
        q = q.filter(
            or_(
                Institution.id.in_(db.query(InstitutionProgram.institution_id)),
                Institution.id.in_(db.query(Course.institution_id).filter(Course.institution_id.isnot(None))),
            )
        )

    if query and query.strip():
        text = query.strip()
        term = f"%{text}%"
        conditions = [
            Institution.name.ilike(term),
            Institution.address.ilike(term),
            Institution.city.ilike(term),
            Institution.pin_code.ilike(term),
            Institution.affiliating_university.ilike(term),
            Institution.aishe_code.ilike(term),
            Institution.aicte_id.ilike(term),
            District.name.ilike(term),
            State.name.ilike(term),
            InstitutionType.name.ilike(term),
            Institution.id.in_(_institutions_with_course(db, Course.name.ilike(term))),
            Institution.id.in_(_institutions_with_branch(db, Branch.name.ilike(term))),
            Institution.id.in_(
                db.query(InstitutionProgram.institution_id).filter(
                    or_(
                        InstitutionProgram.course_name.ilike(term),
                        InstitutionProgram.stream.ilike(term),
                        InstitutionProgram.branch_specialization.ilike(term),
                    )
                )
            ),
        ]
        digits = text.lstrip("#").strip()
        if digits.isdigit():                      # "12" or "#12" finds institution ID 12
            conditions.append(Institution.id == int(digits))
        q = q.filter(or_(*conditions))

    return q


def search_institutions(
    db: Session,
    query: Optional[str] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    city: Optional[str] = None,
    type_name: Optional[str] = None,
    category: Optional[str] = None,
    affiliating_university: Optional[str] = None,
    course: Optional[str] = None,
    program_level: Optional[str] = None,
    management_type: Optional[str] = None,
    has_programs: Optional[bool] = None,
    verification_status: Optional[str] = None,
    sort: Optional[str] = None,
    skip: int = 0,
    limit: int = 5000
) -> List[Institution]:
    q = _filtered_institutions_query(
        db=db,
        query=query,
        state_id=state_id,
        district_id=district_id,
        type_id=type_id,
        state_name=state_name,
        district_name=district_name,
        city=city,
        type_name=type_name,
        category=category,
        affiliating_university=affiliating_university,
        course=course,
        program_level=program_level,
        management_type=management_type,
        has_programs=has_programs,
        verification_status=verification_status,
    ).options(
        joinedload(Institution.district).joinedload(District.state),
        joinedload(Institution.institution_type)
    )

    order = SORTS.get(sort or "name_asc", SORTS["name_asc"])()
    return q.order_by(order, Institution.id).offset(skip).limit(limit).all()


def search_institutions_paged(
    db: Session,
    query: Optional[str] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    city: Optional[str] = None,
    type_name: Optional[str] = None,
    category: Optional[str] = None,
    affiliating_university: Optional[str] = None,
    course: Optional[str] = None,
    program_level: Optional[str] = None,
    management_type: Optional[str] = None,
    has_programs: Optional[bool] = None,
    verification_status: Optional[str] = None,
    sort: Optional[str] = None,
    skip: int = 0,
    limit: int = 24
) -> dict:
    base_q = _filtered_institutions_query(
        db=db,
        query=query,
        state_id=state_id,
        district_id=district_id,
        type_id=type_id,
        state_name=state_name,
        district_name=district_name,
        city=city,
        type_name=type_name,
        category=category,
        affiliating_university=affiliating_university,
        course=course,
        program_level=program_level,
        management_type=management_type,
        has_programs=has_programs,
        verification_status=verification_status,
    )
    total = base_q.with_entities(func.count(Institution.id)).scalar() or 0
    order = SORTS.get(sort or "name_asc", SORTS["name_asc"])()
    items = (
        base_q.options(
            joinedload(Institution.district).joinedload(District.state),
            joinedload(Institution.institution_type),
        )
        .order_by(order, Institution.id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return {"total": total, "skip": skip, "limit": limit, "items": items}


def search_institution_ids(
    db: Session,
    query: Optional[str] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    city: Optional[str] = None,
    type_name: Optional[str] = None,
    category: Optional[str] = None,
    affiliating_university: Optional[str] = None,
    course: Optional[str] = None,
    program_level: Optional[str] = None,
    management_type: Optional[str] = None,
    has_programs: Optional[bool] = None,
    verification_status: Optional[str] = None,
    limit: int = 5000
) -> dict:
    base_q = _filtered_institutions_query(
        db=db,
        query=query,
        state_id=state_id,
        district_id=district_id,
        type_id=type_id,
        state_name=state_name,
        district_name=district_name,
        city=city,
        type_name=type_name,
        category=category,
        affiliating_university=affiliating_university,
        course=course,
        program_level=program_level,
        management_type=management_type,
        has_programs=has_programs,
        verification_status=verification_status,
    )
    total = base_q.with_entities(func.count(Institution.id)).scalar() or 0
    rows = base_q.with_entities(Institution.id, Institution.name).order_by(Institution.name.asc(), Institution.id).limit(limit).all()
    return {
        "total": total,
        "items": [{"id": r[0], "name": r[1]} for r in rows],
    }


def get_filter_options(db: Session) -> dict:
    """Filter lists, each name once.

    states / types : every entry of the States / Institution Types sections
    districts      : every official district linked to its State/UT, with current institution count
    """
    states = (db.query(
                  func.min(State.id),
                  func.min(func.trim(State.name)),
                  _key(State.name),
                  func.max(State.is_union_territory),
                  func.count(Institution.id)
              )
              .outerjoin(District, District.state_id == State.id)
              .outerjoin(Institution, Institution.district_id == District.id)
              .group_by(_key(State.name)).order_by(_key(State.name)).all())

    types = (db.query(
                 func.min(InstitutionType.id),
                 func.min(func.trim(InstitutionType.name)),
                 func.max(InstitutionType.category),
                 func.max(InstitutionType.regulatory_body),
                 func.count(Institution.id)
             )
             .outerjoin(Institution, Institution.institution_type_id == InstitutionType.id)
             .group_by(_key(InstitutionType.name)).order_by(_key(InstitutionType.name)).all())

    by_name = {}
    rows = (db.query(District.name, State.name, func.count(Institution.id))
            .join(State, District.state_id == State.id)
            .outerjoin(Institution, Institution.district_id == District.id)
            .group_by(District.id, District.name, State.name).all())
    for dname, sname, count in rows:
        key = dname.strip().lower()
        s_key = sname.strip().lower()
        entry = by_name.setdefault(key, {"name": dname.strip(), "count": 0, "state_keys": set(), "state_counts": {}})
        entry["count"] += count
        entry["state_keys"].add(s_key)
        entry["state_counts"][s_key] = entry["state_counts"].get(s_key, 0) + count
    districts = sorted(by_name.values(), key=lambda e: e["name"].lower())

    return {
        "total": db.query(func.count(Institution.id)).scalar() or 0,
        "states": [
            {
                "id": sid,
                "name": n,
                "count": c,
                "is_union_territory": bool(is_ut),
            }
            for sid, n, _k, is_ut, c in states
        ],
        "districts": [
            {
                "name": e["name"],
                "count": e["count"],
                "state_keys": sorted(e["state_keys"]),
                "state_counts": e["state_counts"],
            }
            for e in districts
        ],
        "types": [
            {
                "id": tid,
                "name": n,
                "category": cat,
                "regulatory_body": reg,
                "count": c,
            }
            for tid, n, cat, reg, c in types
        ],
    }
