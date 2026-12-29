from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_, func
from app.models.institution import Institution
from app.models.district import District
from app.models.state import State
from app.models.institution_type import InstitutionType
from app.models.course import Course
from app.models.branch import Branch
from app.utils.pagination import page_of


def _key(column):
    """Normalised name: 'Odisha ' and 'odisha' are the same value."""
    return func.lower(func.trim(column))


def _institutions_with_course(db: Session, name_filter):
    return db.query(Course.institution_id).filter(Course.institution_id.isnot(None), name_filter)


def _institutions_with_branch(db: Session, name_filter):
    return (db.query(Course.institution_id)
            .join(Branch, Branch.course_id == Course.id)
            .filter(Course.institution_id.isnot(None), name_filter))


SORTS = {
    "name_asc": lambda: Institution.name.asc(),
    "name_desc": lambda: Institution.name.desc(),
    "newest": lambda: Institution.id.desc(),
    "oldest": lambda: Institution.id.asc(),
}


def search_institutions(
    db: Session,
    query: Optional[str] = None,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    state_name: Optional[str] = None,
    district_name: Optional[str] = None,
    type_name: Optional[str] = None,
    sort: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    response=None
) -> List[Institution]:
    q = (
        db.query(Institution)
        .options(
            joinedload(Institution.district).joinedload(District.state),
            joinedload(Institution.institution_type)
        )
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
    if type_name and type_name.strip():
        q = q.filter(_key(InstitutionType.name) == type_name.strip().lower())

    if query and query.strip():
        text = query.strip()
        term = f"%{text}%"
        conditions = [
            Institution.name.ilike(term),
            Institution.address.ilike(term),
            District.name.ilike(term),
            State.name.ilike(term),
            InstitutionType.name.ilike(term),
            Institution.id.in_(_institutions_with_course(db, Course.name.ilike(term))),
            Institution.id.in_(_institutions_with_branch(db, Branch.name.ilike(term))),
        ]
        digits = text.lstrip("#").strip()
        if digits.isdigit():                      # "12" or "#12" finds institution ID 12
            conditions.append(Institution.id == int(digits))
        q = q.filter(or_(*conditions))

    order = SORTS.get(sort or "name_asc", SORTS["name_asc"])()
    return page_of(q.order_by(order, Institution.id), response, skip, limit)


def get_filter_options(db: Session) -> dict:
    """Filter lists, each name once.

    states / types : every entry of the States / Institution Types sections of the Management Console
    districts      : the cities / districts that the institutions were added with (their address data)
    The `count` is the number of institutions that currently match the option.
    """
    states = (db.query(func.min(func.trim(State.name)), _key(State.name), func.count(Institution.id))
              .outerjoin(District, District.state_id == State.id)
              .outerjoin(Institution, Institution.district_id == District.id)
              .group_by(_key(State.name)).order_by(_key(State.name)).all())
    types = (db.query(func.min(func.trim(InstitutionType.name)), func.count(Institution.id))
             .outerjoin(Institution, Institution.institution_type_id == InstitutionType.id)
             .group_by(_key(InstitutionType.name)).order_by(_key(InstitutionType.name)).all())

    # districts that institutions use; one entry per distinct name, remembering which states it belongs to
    by_name = {}
    rows = (db.query(District.name, State.name, func.count(Institution.id))
            .join(State, District.state_id == State.id)
            .join(Institution, Institution.district_id == District.id)
            .group_by(District.id, District.name, State.name).all())
    for dname, sname, count in rows:
        key = dname.strip().lower()
        entry = by_name.setdefault(key, {"name": dname.strip(), "count": 0, "state_keys": set()})
        entry["count"] += count
        entry["state_keys"].add(sname.strip().lower())
    districts = sorted(by_name.values(), key=lambda e: e["name"].lower())

    return {
        "total": db.query(func.count(Institution.id)).scalar() or 0,
        "states": [{"name": n, "count": c} for n, _k, c in states],
        "districts": [{"name": e["name"], "count": e["count"], "state_keys": sorted(e["state_keys"])} for e in districts],
        "types": [{"name": n, "count": c} for n, c in types],
    }
