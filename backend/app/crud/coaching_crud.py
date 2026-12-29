from typing import Optional, List
from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.coaching import Coaching
from app.models.coaching_course import CoachingCourse
from app.schemas.coaching import (
    CoachingCreate,
    CoachingUpdate,
    CoachingCourseCreate,
    CoachingCourseUpdate,
)


def _format_combined_address(
    street_address: Optional[str],
    city: Optional[str],
    block_tehsil: Optional[str],
    district: Optional[str],
    state: Optional[str],
    pin_code: Optional[str],
    fallback: Optional[str] = None,
) -> Optional[str]:
    if fallback and fallback.strip():
        return fallback.strip()
    parts = [p.strip() for p in (street_address, city, block_tehsil, district, state) if p and p.strip()]
    base = ", ".join(parts)
    if pin_code and pin_code.strip():
        base = f"{base} - {pin_code.strip()}" if base else pin_code.strip()
    return base or None


def _apply_coaching_filters(
    query,
    district: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    block_tehsil: Optional[str] = None,
    exam_category: Optional[str] = None,
    listing_type: Optional[str] = None,
    search: Optional[str] = None,
):
    if district:
        query = query.filter(func.lower(func.trim(Coaching.district)) == district.strip().lower())
    if state:
        query = query.filter(func.lower(func.trim(Coaching.state)) == state.strip().lower())
    if city:
        query = query.filter(func.lower(func.trim(Coaching.city)) == city.strip().lower())
    if block_tehsil:
        query = query.filter(func.lower(func.trim(Coaching.block_tehsil)) == block_tehsil.strip().lower())
    if listing_type:
        query = query.filter(func.lower(func.trim(func.coalesce(Coaching.listing_type, "Coaching Institute"))) == listing_type.strip().lower())
    if exam_category:
        cat_clean = exam_category.strip().lower()
        query = query.filter(
            Coaching.courses.any(func.lower(func.trim(CoachingCourse.exam_category)) == cat_clean)
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Coaching.name.ilike(term),
                Coaching.street_address.ilike(term),
                Coaching.address.ilike(term),
                Coaching.city.ilike(term),
                Coaching.block_tehsil.ilike(term),
                Coaching.pin_code.ilike(term),
                Coaching.focus_area.ilike(term),
                Coaching.courses.any(
                    or_(
                        CoachingCourse.course_name.ilike(term),
                        CoachingCourse.subjects.ilike(term),
                        CoachingCourse.exam_category.ilike(term),
                    )
                ),
            )
        )
    return query


def get_coaching(db: Session, coaching_id: int) -> Optional[Coaching]:
    return (
        db.query(Coaching)
        .options(joinedload(Coaching.courses))
        .filter(Coaching.id == coaching_id)
        .first()
    )


def get_coachings(
    db: Session,
    district: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    block_tehsil: Optional[str] = None,
    exam_category: Optional[str] = None,
    listing_type: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Coaching]:
    query = db.query(Coaching).options(joinedload(Coaching.courses))
    query = _apply_coaching_filters(
        query,
        district=district,
        state=state,
        city=city,
        block_tehsil=block_tehsil,
        exam_category=exam_category,
        listing_type=listing_type,
        search=search,
    )
    return (
        query.order_by(Coaching.city.asc(), Coaching.name.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def get_coachings_count(
    db: Session,
    district: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    block_tehsil: Optional[str] = None,
    exam_category: Optional[str] = None,
    listing_type: Optional[str] = None,
    search: Optional[str] = None,
) -> int:
    query = db.query(func.count(Coaching.id))
    query = _apply_coaching_filters(
        query,
        district=district,
        state=state,
        city=city,
        block_tehsil=block_tehsil,
        exam_category=exam_category,
        listing_type=listing_type,
        search=search,
    )
    return query.scalar() or 0


def create_coaching(db: Session, coaching_in: CoachingCreate) -> Coaching:
    name_clean = coaching_in.name.strip()
    district_clean = (coaching_in.district or "Ganjam").strip()
    state_clean = (coaching_in.state or "Odisha").strip()
    city_clean = coaching_in.city.strip() if coaching_in.city else None

    dup_q = db.query(Coaching).filter(
        func.lower(func.trim(Coaching.name)) == name_clean.lower(),
        func.lower(func.trim(func.coalesce(Coaching.district, ""))) == district_clean.lower(),
    )
    if city_clean:
        dup_q = dup_q.filter(func.lower(func.trim(func.coalesce(Coaching.city, ""))) == city_clean.lower())
    if dup_q.first():
        raise HTTPException(
            status_code=409,
            detail=f"Coaching institute '{name_clean}' already exists in {city_clean or district_clean}.",
        )

    combined_addr = _format_combined_address(
        coaching_in.street_address,
        city_clean,
        coaching_in.block_tehsil,
        district_clean,
        state_clean,
        coaching_in.pin_code,
        coaching_in.address,
    )

    db_coaching = Coaching(
        name=name_clean,
        street_address=coaching_in.street_address.strip() if coaching_in.street_address else None,
        city=city_clean,
        block_tehsil=coaching_in.block_tehsil.strip() if coaching_in.block_tehsil else None,
        district=district_clean,
        state=state_clean,
        pin_code=coaching_in.pin_code.strip() if coaching_in.pin_code else None,
        address=combined_addr,
        phone=coaching_in.phone.strip() if coaching_in.phone else None,
        email=coaching_in.email.strip() if coaching_in.email else None,
        website=coaching_in.website.strip() if coaching_in.website else None,
        focus_area=coaching_in.focus_area.strip() if coaching_in.focus_area else None,
        listing_type=(coaching_in.listing_type.strip() if coaching_in.listing_type else "Coaching Institute"),
        data_source=coaching_in.data_source.strip() if coaching_in.data_source else "Manual Entry",
    )
    db.add(db_coaching)
    db.commit()
    db.refresh(db_coaching)
    return db_coaching


def update_coaching(db: Session, coaching_id: int, coaching_in: CoachingUpdate) -> Optional[Coaching]:
    db_coaching = get_coaching(db, coaching_id)
    if not db_coaching:
        return None

    for field in (
        "name",
        "street_address",
        "city",
        "block_tehsil",
        "district",
        "state",
        "pin_code",
        "address",
        "phone",
        "email",
        "website",
        "focus_area",
        "listing_type",
        "data_source",
    ):
        val = getattr(coaching_in, field)
        if val is not None:
            setattr(db_coaching, field, val.strip() if isinstance(val, str) and val.strip() else (None if isinstance(val, str) else val))

    if coaching_in.address is None:
        rebuilt = _format_combined_address(
            db_coaching.street_address,
            db_coaching.city,
            db_coaching.block_tehsil,
            db_coaching.district,
            db_coaching.state,
            db_coaching.pin_code,
        )
        if rebuilt:
            db_coaching.address = rebuilt

    db.commit()
    db.refresh(db_coaching)
    return db_coaching


def delete_coaching(db: Session, coaching_id: int) -> bool:
    db_coaching = get_coaching(db, coaching_id)
    if db_coaching:
        db.delete(db_coaching)
        db.commit()
        return True
    return False


def get_coaching_cities(db: Session, district: Optional[str] = None) -> List[str]:
    q = db.query(Coaching.city).filter(Coaching.city.isnot(None))
    if district:
        q = q.filter(func.lower(func.trim(Coaching.district)) == district.strip().lower())
    cities = q.distinct().order_by(Coaching.city.asc()).all()
    return [c[0] for c in cities if c[0]]


def get_coaching_blocks(db: Session, district: Optional[str] = None) -> List[str]:
    q = db.query(Coaching.block_tehsil).filter(Coaching.block_tehsil.isnot(None))
    if district:
        q = q.filter(func.lower(func.trim(Coaching.district)) == district.strip().lower())
    blocks = q.distinct().order_by(Coaching.block_tehsil.asc()).all()
    return [b[0] for b in blocks if b[0]]


def get_coaching_districts(db: Session) -> List[str]:
    rows = db.query(Coaching.district).filter(Coaching.district.isnot(None)).distinct().order_by(Coaching.district.asc()).all()
    return [r[0] for r in rows if r[0]]


def get_coaching_exam_categories(db: Session, district: Optional[str] = None) -> List[str]:
    q = (
        db.query(CoachingCourse.exam_category)
        .join(Coaching, CoachingCourse.coaching_id == Coaching.id)
        .filter(CoachingCourse.exam_category.isnot(None))
    )
    if district:
        q = q.filter(func.lower(func.trim(Coaching.district)) == district.strip().lower())
    rows = q.distinct().order_by(CoachingCourse.exam_category.asc()).all()
    return [r[0] for r in rows if r[0]]


# Coaching Course CRUD
def get_coaching_course(db: Session, course_id: int) -> Optional[CoachingCourse]:
    return db.query(CoachingCourse).filter(CoachingCourse.id == course_id).first()


def get_courses_by_coaching(db: Session, coaching_id: int) -> List[CoachingCourse]:
    return db.query(CoachingCourse).filter(CoachingCourse.coaching_id == coaching_id).order_by(CoachingCourse.id.asc()).all()


def create_coaching_course(db: Session, coaching_id: int, course_in: CoachingCourseCreate) -> CoachingCourse:
    db_course = CoachingCourse(
        coaching_id=coaching_id,
        course_name=course_in.course_name.strip(),
        exam_category=course_in.exam_category.strip() if course_in.exam_category else None,
        subjects=course_in.subjects.strip() if course_in.subjects else None,
        mode=course_in.mode.strip() if course_in.mode else None,
        price=course_in.price,
        description=course_in.description.strip() if course_in.description else None,
        syllabus_url=course_in.syllabus_url.strip() if course_in.syllabus_url else None,
    )
    db.add(db_course)
    db.commit()
    db.refresh(db_course)
    return db_course


def update_coaching_course(db: Session, course_id: int, course_in: CoachingCourseUpdate) -> Optional[CoachingCourse]:
    db_course = get_coaching_course(db, course_id)
    if not db_course:
        return None
    for field in ("course_name", "exam_category", "subjects", "mode", "price", "description", "syllabus_url"):
        val = getattr(course_in, field)
        if val is not None:
            setattr(db_course, field, val.strip() if isinstance(val, str) and val.strip() else (None if isinstance(val, str) else val))
    db.commit()
    db.refresh(db_course)
    return db_course


def delete_coaching_course(db: Session, course_id: int) -> bool:
    db_course = get_coaching_course(db, course_id)
    if db_course:
        db.delete(db_course)
        db.commit()
        return True
    return False
