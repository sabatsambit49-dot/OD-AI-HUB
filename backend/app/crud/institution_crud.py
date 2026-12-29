from datetime import datetime, UTC
from typing import Optional, List, Dict, Any
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from app.models.institution import Institution
from app.models.district import District
from app.models.institution_type import InstitutionType
from app.models.institution_program import InstitutionProgram
from app.models.course import Course
from app.models.branch import Branch
from app.models.academic_year import AcademicYear
from app.models.syllabus_entry import SyllabusEntry
from app.models.event import Event
from app.schemas.institution import InstitutionCreate, InstitutionUpdate, MappedCourseItem


def _utcnow_naive():
    return datetime.now(UTC).replace(tzinfo=None)


def _norm(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    s = val.strip()
    return s if s else None


def get_institution(db: Session, institution_id: int):
    return (
        db.query(Institution)
        .options(
            joinedload(Institution.district).joinedload(District.state),
            joinedload(Institution.institution_type),
        )
        .filter(Institution.id == institution_id)
        .first()
    )


def get_institutions(
    db: Session,
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    search: Optional[str] = None,
    has_courses: bool = False,
    skip: int = 0,
    limit: int = 5000,
) -> List[Institution]:
    query = (
        db.query(Institution)
        .options(
            joinedload(Institution.district).joinedload(District.state),
            joinedload(Institution.institution_type),
        )
    )

    if state_id:
        query = query.join(District, Institution.district_id == District.id).filter(District.state_id == state_id)
    if district_id:
        query = query.filter(Institution.district_id == district_id)
    if type_id:
        query = query.filter(Institution.institution_type_id == type_id)
    if has_courses:
        query = query.filter(Institution.id.in_(db.query(Course.institution_id).filter(Course.institution_id.isnot(None))))
    if search and search.strip():
        query = query.filter(Institution.name.ilike(f"%{search.strip()}%"))

    return query.order_by(Institution.name.asc(), Institution.id).offset(skip).limit(limit).all()


def _validate_unique_identifiers(
    db: Session,
    aishe_code: Optional[str],
    aicte_id: Optional[str],
    exclude_id: Optional[int] = None,
):
    if aishe_code:
        q = db.query(Institution).filter(func.lower(func.trim(Institution.aishe_code)) == aishe_code.lower())
        if exclude_id is not None:
            q = q.filter(Institution.id != exclude_id)
        hit = q.first()
        if hit:
            raise HTTPException(status_code=409, detail=f"AISHE code '{aishe_code}' is already assigned to {hit.name}")

    if aicte_id:
        q = db.query(Institution).filter(func.lower(func.trim(Institution.aicte_id)) == aicte_id.lower())
        if exclude_id is not None:
            q = q.filter(Institution.id != exclude_id)
        hit = q.first()
        if hit:
            raise HTTPException(status_code=409, detail=f"AICTE ID '{aicte_id}' is already assigned to {hit.name}")


def _sync_mapped_courses(db: Session, inst: Institution, mapped_courses: Optional[List[MappedCourseItem]]):
    """Map courses/programs, optional branches, and academic-year intake records cleanly."""
    if not mapped_courses:
        return

    now = _utcnow_naive()
    for mc in mapped_courses:
        c_name = _norm(mc.course_name)
        if not c_name:
            continue
        p_level = _norm(mc.program_level) or "UG"
        yr = _norm(mc.academic_year) or inst.academic_year or "2026-27"
        ver = _norm(mc.verification_status) or inst.verification_status or "Pending Verification"
        src = _norm(mc.data_source) or inst.data_source or "Manual Entry"
        branch_name = _norm(mc.branch_specialization) or "General"

        # 1. Upsert InstitutionProgram so Analytics Hub, Programs tab, & Institution Profile see it
        existing_prog = (
            db.query(InstitutionProgram)
            .filter(
                InstitutionProgram.institution_id == inst.id,
                func.lower(func.trim(InstitutionProgram.course_name)) == c_name.lower(),
                func.lower(func.trim(InstitutionProgram.academic_year)) == yr.lower(),
            )
            .first()
        )
        if existing_prog:
            existing_prog.program_level = p_level
            existing_prog.stream = _norm(mc.stream) or existing_prog.stream
            existing_prog.branch_specialization = _norm(mc.branch_specialization) or existing_prog.branch_specialization
            existing_prog.duration = _norm(mc.duration) or existing_prog.duration
            if mc.approved_intake is not None:
                existing_prog.approved_intake = mc.approved_intake
            if mc.enrolled_students is not None:
                existing_prog.enrolled_students = mc.enrolled_students
            existing_prog.affiliating_university = inst.affiliating_university
            existing_prog.verification_status = ver
            if ver == "Verified" and not existing_prog.last_verified_at:
                existing_prog.last_verified_at = now
            existing_prog.data_source = src
        else:
            db.add(InstitutionProgram(
                institution_id=inst.id,
                course_name=c_name,
                program_level=p_level,
                stream=_norm(mc.stream),
                branch_specialization=_norm(mc.branch_specialization),
                duration=_norm(mc.duration),
                affiliating_university=inst.affiliating_university,
                shift="1st Shift",
                study_mode="FULL TIME",
                academic_year=yr,
                approved_intake=mc.approved_intake,
                enrolled_students=mc.enrolled_students,
                verification_status=ver,
                last_verified_at=now if ver == "Verified" else None,
                data_source=src,
                fetched_at=now,
            ))

        # 2. Ensure Course -> Branch -> AcademicYear entry for Course Matrix & Syllabus sync
        if mc.sync_to_course_matrix:
            existing_course = (
                db.query(Course)
                .filter(
                    Course.institution_id == inst.id,
                    func.lower(func.trim(Course.name)) == c_name.lower(),
                )
                .first()
            )
            if not existing_course:
                existing_course = Course(
                    name=c_name,
                    description=_norm(mc.stream),
                    institution_id=inst.id,
                )
                db.add(existing_course)
                db.flush()

            existing_branch = (
                db.query(Branch)
                .filter(
                    Branch.course_id == existing_course.id,
                    func.lower(func.trim(Branch.name)) == branch_name.lower(),
                )
                .first()
            )
            if not existing_branch:
                existing_branch = Branch(name=branch_name, course_id=existing_course.id)
                db.add(existing_branch)
                db.flush()

            if mc.approved_intake is not None or mc.enrolled_students is not None:
                existing_ay = (
                    db.query(AcademicYear)
                    .filter(
                        AcademicYear.branch_id == existing_branch.id,
                        func.lower(func.trim(AcademicYear.year_label)) == yr.lower(),
                    )
                    .first()
                )
                if existing_ay:
                    if mc.approved_intake is not None:
                        existing_ay.total_seats = mc.approved_intake
                    if mc.enrolled_students is not None:
                        existing_ay.student_strength = mc.enrolled_students
                else:
                    db.add(AcademicYear(
                        branch_id=existing_branch.id,
                        year_label=yr,
                        total_seats=mc.approved_intake or 0,
                        student_strength=mc.enrolled_students or 0,
                        college_name=inst.name,
                    ))


def create_institution(db: Session, inst_in: InstitutionCreate):
    clean_name = inst_in.name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Institution name cannot be empty")
    if not db.query(District).filter(District.id == inst_in.district_id).first():
        raise HTTPException(status_code=404, detail="Selected district not found")
    if not db.query(InstitutionType).filter(InstitutionType.id == inst_in.institution_type_id).first():
        raise HTTPException(status_code=404, detail="Selected institution type not found")

    existing = (
        db.query(Institution)
        .filter(
            func.lower(func.trim(Institution.name)) == clean_name.lower(),
            Institution.district_id == inst_in.district_id,
            Institution.institution_type_id == inst_in.institution_type_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Institution already exists in this district and category")

    aishe = _norm(inst_in.aishe_code)
    aicte = _norm(inst_in.aicte_id)
    _validate_unique_identifiers(db, aishe, aicte)

    ver_status = _norm(inst_in.verification_status) or "Pending Verification"
    last_ver = inst_in.last_verified_at or (_utcnow_naive() if ver_status == "Verified" else None)

    db_inst = Institution(
        name=clean_name,
        address=_norm(inst_in.address),
        city=_norm(inst_in.city),
        pin_code=_norm(inst_in.pin_code),
        phone=_norm(inst_in.phone),
        email=_norm(inst_in.email),
        district_id=inst_in.district_id,
        institution_type_id=inst_in.institution_type_id,
        aishe_code=aishe,
        aicte_id=aicte,
        aicte_permanent_id=_norm(inst_in.aicte_permanent_id),
        affiliating_university=_norm(inst_in.affiliating_university),
        website=_norm(inst_in.website),
        management_type=_norm(inst_in.management_type),
        established_year=_norm(inst_in.established_year),
        location_type=_norm(inst_in.location_type),
        academic_year=_norm(inst_in.academic_year) or "2026-27",
        verification_status=ver_status,
        last_verified_at=last_ver,
        data_source=_norm(inst_in.data_source) or "Manual Entry",
    )
    db.add(db_inst)
    db.flush()
    _sync_mapped_courses(db, db_inst, inst_in.mapped_courses)
    db.commit()
    return get_institution(db, db_inst.id)


def update_institution(db: Session, institution_id: int, inst_in: InstitutionUpdate):
    db_inst = get_institution(db, institution_id)
    if not db_inst:
        return None

    next_name = inst_in.name.strip() if inst_in.name is not None else db_inst.name
    if not next_name:
        raise HTTPException(status_code=400, detail="Institution name cannot be empty")
    next_dist = inst_in.district_id if inst_in.district_id is not None else db_inst.district_id
    next_type = inst_in.institution_type_id if inst_in.institution_type_id is not None else db_inst.institution_type_id

    if inst_in.district_id is not None and not db.query(District).filter(District.id == next_dist).first():
        raise HTTPException(status_code=404, detail="Selected district not found")
    if inst_in.institution_type_id is not None and not db.query(InstitutionType).filter(InstitutionType.id == next_type).first():
        raise HTTPException(status_code=404, detail="Selected institution type not found")

    dup = (
        db.query(Institution)
        .filter(
            Institution.id != institution_id,
            func.lower(func.trim(Institution.name)) == next_name.lower(),
            Institution.district_id == next_dist,
            Institution.institution_type_id == next_type,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Another institution with this name already exists in the selected district and type")

    next_aishe = _norm(inst_in.aishe_code) if inst_in.aishe_code is not None else db_inst.aishe_code
    next_aicte = _norm(inst_in.aicte_id) if inst_in.aicte_id is not None else db_inst.aicte_id
    _validate_unique_identifiers(db, next_aishe, next_aicte, exclude_id=institution_id)

    for field in (
        "address", "city", "pin_code", "phone", "email",
        "aishe_code", "aicte_id", "aicte_permanent_id", "affiliating_university",
        "website", "management_type", "established_year", "location_type",
        "academic_year", "verification_status", "data_source",
    ):
        val = getattr(inst_in, field, None)
        if val is not None:
            setattr(db_inst, field, _norm(val) if isinstance(val, str) else val)

    if inst_in.name is not None:
        db_inst.name = next_name
    if inst_in.district_id is not None:
        db_inst.district_id = inst_in.district_id
    if inst_in.institution_type_id is not None:
        db_inst.institution_type_id = inst_in.institution_type_id
    if inst_in.last_verified_at is not None:
        db_inst.last_verified_at = inst_in.last_verified_at
    elif inst_in.verification_status == "Verified" and not db_inst.last_verified_at:
        db_inst.last_verified_at = _utcnow_naive()

    _sync_mapped_courses(db, db_inst, inst_in.mapped_courses)
    db.commit()
    return get_institution(db, db_inst.id)


def get_institution_dependencies(db: Session, institution_id: int) -> Optional[Dict[str, Any]]:
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        return None
    programs_count = db.query(func.count(InstitutionProgram.id)).filter(InstitutionProgram.institution_id == institution_id).scalar() or 0
    course_ids = [r[0] for r in db.query(Course.id).filter(Course.institution_id == institution_id).all()]
    branch_ids = [r[0] for r in db.query(Branch.id).filter(Branch.course_id.in_(course_ids)).all()] if course_ids else []
    year_ids = [r[0] for r in db.query(AcademicYear.id).filter(AcademicYear.branch_id.in_(branch_ids)).all()] if branch_ids else []
    syllabi_count = db.query(func.count(SyllabusEntry.id)).filter(SyllabusEntry.academic_year_id.in_(year_ids)).scalar() if year_ids else 0
    events_count = db.query(func.count(Event.id)).filter(Event.institution_id == institution_id).scalar() or 0
    return {
        "institution_id": inst.id,
        "institution_name": inst.name,
        "programs": programs_count,
        "courses": len(course_ids),
        "branches": len(branch_ids),
        "academic_years": len(year_ids),
        "syllabi": syllabi_count or 0,
        "events": events_count,
        "total_linked": programs_count + len(course_ids) + len(branch_ids) + len(year_ids) + (syllabi_count or 0) + events_count,
    }


def delete_institution(db: Session, institution_id: int):
    db_inst = get_institution(db, institution_id)
    if db_inst:
        db.delete(db_inst)
        db.commit()
        return True
    return False
