from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.state import State
from app.schemas.program import ProgramCreate, ProgramUpdate, ProgramResponse, ProgramPagedResponse
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/programs", tags=["Institution Programs"])


def _to_program_response(p: InstitutionProgram) -> ProgramResponse:
    inst = p.institution
    dist = inst.district if inst else None
    st = dist.state if dist else None
    return ProgramResponse(
        id=p.id,
        institution_id=p.institution_id,
        institution_name=inst.name if inst else None,
        district_name=dist.name if dist else None,
        state_name=st.name if st else None,
        course_name=p.course_name,
        program_level=p.program_level,
        raw_level=p.raw_level,
        stream=p.stream,
        branch_specialization=p.branch_specialization,
        duration=p.duration,
        affiliating_university=p.affiliating_university or (inst.affiliating_university if inst else None),
        shift=p.shift,
        study_mode=p.study_mode,
        academic_year=p.academic_year,
        approved_intake=p.approved_intake,
        enrolled_students=p.enrolled_students,
        placement_count=p.placement_count,
        verification_status=p.verification_status or "Verified",
        last_verified_at=p.last_verified_at or p.fetched_at,
        data_source=p.data_source,
        source_url=p.source_url,
        fetched_at=p.fetched_at,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("", response_model=ProgramPagedResponse)
def list_programs(
    search: Optional[str] = Query(None),
    institution_id: Optional[int] = Query(None),
    state_id: Optional[int] = Query(None),
    district_id: Optional[int] = Query(None),
    program_level: Optional[str] = Query(None),
    stream: Optional[str] = Query(None),
    academic_year: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    sort_by: str = Query("year_desc"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = (
        db.query(InstitutionProgram)
        .options(
            joinedload(InstitutionProgram.institution)
            .joinedload(Institution.district)
            .joinedload(District.state)
        )
        .join(Institution, InstitutionProgram.institution_id == Institution.id)
        .join(District, Institution.district_id == District.id)
    )

    if institution_id:
        q = q.filter(InstitutionProgram.institution_id == institution_id)
    if state_id:
        q = q.filter(District.state_id == state_id)
    if district_id:
        q = q.filter(Institution.district_id == district_id)
    if program_level:
        q = q.filter(func.lower(func.trim(InstitutionProgram.program_level)) == program_level.strip().lower())
    if stream:
        q = q.filter(func.lower(func.trim(InstitutionProgram.stream)) == stream.strip().lower())
    if academic_year:
        q = q.filter(func.lower(func.trim(InstitutionProgram.academic_year)) == academic_year.strip().lower())
    if verification_status:
        q = q.filter(
            func.lower(func.trim(func.coalesce(InstitutionProgram.verification_status, "Verified")))
            == verification_status.strip().lower()
        )
    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                InstitutionProgram.course_name.ilike(term),
                InstitutionProgram.stream.ilike(term),
                InstitutionProgram.branch_specialization.ilike(term),
                Institution.name.ilike(term),
                District.name.ilike(term),
            )
        )

    total = q.count()

    sort_map = {
        "course_asc": InstitutionProgram.course_name.asc(),
        "course_desc": InstitutionProgram.course_name.desc(),
        "intake_desc": InstitutionProgram.approved_intake.desc(),
        "intake_asc": InstitutionProgram.approved_intake.asc(),
        "year_asc": InstitutionProgram.academic_year.asc(),
        "year_desc": InstitutionProgram.academic_year.desc(),
    }
    order_col = sort_map.get(sort_by, InstitutionProgram.academic_year.desc())
    rows = q.order_by(order_col, InstitutionProgram.id.desc()).offset(skip).limit(limit).all()

    years = [
        r[0]
        for r in db.query(InstitutionProgram.academic_year)
        .filter(InstitutionProgram.academic_year.isnot(None))
        .distinct()
        .order_by(InstitutionProgram.academic_year.desc())
        .all()
        if r[0]
    ]
    levels = [
        r[0]
        for r in db.query(InstitutionProgram.program_level)
        .filter(InstitutionProgram.program_level.isnot(None))
        .distinct()
        .order_by(InstitutionProgram.program_level.asc())
        .all()
        if r[0]
    ]
    streams = [
        r[0]
        for r in db.query(InstitutionProgram.stream)
        .filter(InstitutionProgram.stream.isnot(None), InstitutionProgram.stream != "")
        .distinct()
        .order_by(InstitutionProgram.stream.asc())
        .limit(80)
        .all()
        if r[0]
    ]

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [_to_program_response(p) for p in rows],
        "available_academic_years": years,
        "available_program_levels": levels,
        "available_streams": streams,
    }


@router.post("", response_model=ProgramResponse, status_code=status.HTTP_201_CREATED)
def create_program(
    prog_in: ProgramCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    inst = db.query(Institution).filter(Institution.id == prog_in.institution_id).first()
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found")

    cname = prog_in.course_name.strip()
    lvl = prog_in.program_level.strip()
    ay = prog_in.academic_year.strip()
    shift = (prog_in.shift or "1st Shift").strip()

    dup = (
        db.query(InstitutionProgram)
        .filter(
            InstitutionProgram.institution_id == prog_in.institution_id,
            func.lower(func.trim(InstitutionProgram.academic_year)) == ay.lower(),
            func.lower(func.trim(InstitutionProgram.course_name)) == cname.lower(),
            func.lower(func.trim(InstitutionProgram.program_level)) == lvl.lower(),
            func.lower(func.trim(func.coalesce(InstitutionProgram.shift, "1st Shift"))) == shift.lower(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Program '{cname}' ({lvl}, {ay}) already exists for this institution")

    ver_status = (prog_in.verification_status or "Pending Verification").strip()
    last_ver = prog_in.last_verified_at or (datetime.utcnow() if ver_status == "Verified" else None)

    obj = InstitutionProgram(
        institution_id=prog_in.institution_id,
        course_name=cname,
        program_level=lvl,
        raw_level=prog_in.raw_level or lvl,
        stream=prog_in.stream.strip() if prog_in.stream else "General",
        branch_specialization=prog_in.branch_specialization.strip() if prog_in.branch_specialization else None,
        duration=prog_in.duration.strip() if prog_in.duration else None,
        affiliating_university=prog_in.affiliating_university.strip() if prog_in.affiliating_university else inst.affiliating_university,
        shift=shift,
        study_mode=(prog_in.study_mode or "FULL TIME").strip(),
        academic_year=ay,
        approved_intake=prog_in.approved_intake,
        enrolled_students=prog_in.enrolled_students,
        placement_count=prog_in.placement_count,
        verification_status=ver_status,
        last_verified_at=last_ver,
        data_source=(prog_in.data_source.strip() if prog_in.data_source else "Manual Entry"),
        source_url=prog_in.source_url.strip() if prog_in.source_url else None,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    full = (
        db.query(InstitutionProgram)
        .options(
            joinedload(InstitutionProgram.institution)
            .joinedload(Institution.district)
            .joinedload(District.state)
        )
        .filter(InstitutionProgram.id == obj.id)
        .first()
    )
    return _to_program_response(full)


@router.put("/{program_id}", response_model=ProgramResponse)
def update_program(
    program_id: int,
    prog_in: ProgramUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    obj = db.query(InstitutionProgram).filter(InstitutionProgram.id == program_id).first()
    if not obj:
        raise HTTPException(status_code=404, detail="Program not found")

    for field in (
        "institution_id", "course_name", "program_level", "raw_level", "stream",
        "branch_specialization", "duration", "affiliating_university",
        "shift", "study_mode", "academic_year", "approved_intake",
        "enrolled_students", "placement_count", "verification_status",
        "data_source", "source_url",
    ):
        val = getattr(prog_in, field, None)
        if val is not None:
            setattr(obj, field, val.strip() if isinstance(val, str) and val.strip() else (None if isinstance(val, str) else val))

    if prog_in.last_verified_at is not None:
        obj.last_verified_at = prog_in.last_verified_at
    elif prog_in.verification_status == "Verified":
        obj.last_verified_at = datetime.utcnow()

    db.commit()
    full = (
        db.query(InstitutionProgram)
        .options(
            joinedload(InstitutionProgram.institution)
            .joinedload(Institution.district)
            .joinedload(District.state)
        )
        .filter(InstitutionProgram.id == program_id)
        .first()
    )
    return _to_program_response(full)


@router.delete("/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_program(
    program_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin"])),
):
    obj = db.query(InstitutionProgram).filter(InstitutionProgram.id == program_id).first()
    if not obj:
        raise HTTPException(status_code=404, detail="Program not found")
    db.delete(obj)
    db.commit()
    return None
