import csv
import io
import json
import os
from typing import Optional, List
from pydantic import BaseModel
from fastapi import APIRouter, Depends, Form, HTTPException, Query, status, UploadFile, File
from fastapi.responses import FileResponse, Response
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database.session import get_db, engine
from app.services import csv_import_service as svc, search_service, audit_service
from app.schemas.institution import InstitutionSearchQuery
from app.utils.auth_utils import require_role
from app.utils.security_helpers import sanitize_csv_cell, remove_uploaded_file
from app.config import settings
from sqlalchemy.orm import joinedload
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.course import Course
from app.models.branch import Branch
from app.models.academic_year import AcademicYear
from app.models.district import District
from app.models.state import State
from app.models.institution_type import InstitutionType
from app.models.syllabus_entry import SyllabusEntry
from app.database.migrate import deduplicate_and_trim_all

from app.crud.guards import ensure_unused

router = APIRouter(prefix="/bulk", tags=["Bulk Import & Export"])


@router.get("/export-institutions/{institution_id}")
def export_institution_csv(institution_id: int, db: Session = Depends(get_db)):
    from app.services import institution_service
    tree = institution_service.get_institution_full_tree(db, institution_id)
    if not tree:
        raise HTTPException(status_code=404, detail="Institution not found")

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Institution", "State", "District", "Type", "Course", "Branch", "Year", "Total Seats", "Enrolled Students"])

    inst_name = tree["name"]
    state_name = tree.get("state_name", "")
    district_name = tree.get("district_name", "")
    type_name = tree.get("institution_type_name", "")

    for c in tree.get("courses", []):
        c_name = c["name"]
        for b in c.get("branches", []):
            b_name = b["name"]
            for y in b.get("academic_years", []):
                writer.writerow([
                    sanitize_csv_cell(inst_name),
                    sanitize_csv_cell(state_name),
                    sanitize_csv_cell(district_name),
                    sanitize_csv_cell(type_name),
                    sanitize_csv_cell(c_name),
                    sanitize_csv_cell(b_name),
                    sanitize_csv_cell(y["year_label"]),
                    y["total_seats"],
                    y["student_strength"],
                ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=institution_{institution_id}_report.csv"}
    )


@router.post("/export-institutions")
def export_filtered_institutions_csv(
    filters: InstitutionSearchQuery,
    limit: int = Query(10000, ge=1, le=20000),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin"])),
):
    """Export filtered institution records as formula-sanitized CSV (admin only)."""
    institutions = search_service.search_institutions(
        db=db,
        query=filters.query,
        state_id=filters.state_id,
        district_id=filters.district_id,
        type_id=filters.type_id,
        state_name=filters.state_name,
        district_name=filters.district_name,
        city=filters.city,
        type_name=filters.type_name,
        category=filters.category,
        affiliating_university=filters.affiliating_university,
        course=filters.course,
        program_level=filters.program_level,
        management_type=filters.management_type,
        has_programs=filters.has_programs,
        verification_status=filters.verification_status,
        sort=filters.sort,
        skip=0,
        limit=limit,
    )

    inst_ids = [i.id for i in institutions]
    prog_map = {}
    if inst_ids:
        for row in db.query(InstitutionProgram.institution_id, InstitutionProgram.course_name).filter(
            InstitutionProgram.institution_id.in_(inst_ids)
        ).all():
            prog_map.setdefault(row[0], []).append(row[1])

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Institution Name", "State / UT", "District", "City", "PIN Code",
        "Address", "Institution Type", "Management Type", "Affiliating University",
        "Official Website", "Phone", "Email", "AISHE Code", "AICTE ID",
        "Academic Year", "Verification Status", "Data Source", "Programs Count", "Courses / Programs",
    ])

    for inst in institutions:
        progs = sorted(set(prog_map.get(inst.id, [])))
        writer.writerow([
            inst.id,
            sanitize_csv_cell(inst.name or ""),
            sanitize_csv_cell(inst.district.state.name if inst.district and inst.district.state else ""),
            sanitize_csv_cell(inst.district.name if inst.district else ""),
            sanitize_csv_cell(inst.city or ""),
            sanitize_csv_cell(inst.pin_code or ""),
            sanitize_csv_cell(inst.address or ""),
            sanitize_csv_cell(inst.institution_type.name if inst.institution_type else ""),
            sanitize_csv_cell(inst.management_type or ""),
            sanitize_csv_cell(inst.affiliating_university or ""),
            sanitize_csv_cell(inst.website or ""),
            sanitize_csv_cell(inst.phone or ""),
            sanitize_csv_cell(inst.email or ""),
            sanitize_csv_cell(inst.aishe_code or ""),
            sanitize_csv_cell(inst.aicte_id or ""),
            sanitize_csv_cell(inst.academic_year or ""),
            sanitize_csv_cell(inst.verification_status or ""),
            sanitize_csv_cell(inst.data_source or ""),
            len(progs),
            sanitize_csv_cell(" | ".join(progs[:25])),
        ])

    audit_service.record_audit_log(
        db,
        entity_type="institution",
        action="EXPORT",
        user=current_user,
        details={"exported_count": len(institutions), "filters": filters.model_dump(exclude_none=True)},
    )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=odaihub_institutions_export.csv"},
    )


# --------------------------------------------------------------------------------------
# Standard CSV import (see app/services/csv_import_service.py)
# --------------------------------------------------------------------------------------
STAFF = require_role(["admin", "editor"])
ADMIN_ONLY = require_role(["admin"])


def _read_upload(file: UploadFile) -> bytes:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be a CSV format (.csv)")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    raw = file.file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV file exceeds maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB}MB.",
        )
    return raw


@router.get("/template")
def download_standard_template():
    """The one standard CSV layout used by every section."""
    return Response(
        content=svc.standard_template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=odaihub_standard_template.csv"},
    )


@router.get("/template/{section}")
def download_section_template(section: str):
    """Per-section CSV template (states, cities, types, institutions, programs, courses, branches, years, syllabus)."""
    clean_sec = "".join(ch for ch in section.lower() if ch.isalnum() or ch == "_") or "standard"
    return Response(
        content=svc.section_template_csv(clean_sec),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=odaihub_{clean_sec}_template.csv"},
    )


@router.post("/validate")
def validate_csv(file: UploadFile = File(...), db: Session = Depends(get_db), current_user=Depends(STAFF)):
    """Dry run: report what would be saved / rejected without touching the database."""
    try:
        return svc.import_csv(db, file.filename, _read_upload(file), dry_run=True)
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import-csv", status_code=status.HTTP_200_OK)
def bulk_import_csv(
    file: UploadFile = File(...),
    update_existing: bool = Query(False),
    db: Session = Depends(get_db),
    current_user=Depends(STAFF),
):
    """Import a standard-format CSV. Valid rows are saved; failed rows go to the recycle bin."""
    try:
        res = svc.import_csv(db, file.filename, _read_upload(file), update_existing=update_existing)
        audit_service.record_audit_log(
            db,
            entity_type="institution",
            entity_name=file.filename,
            action="BULK_IMPORT",
            user=current_user,
            details={"saved": res.get("saved"), "duplicates": res.get("duplicates"), "failed": res.get("failed"), "update_existing": update_existing},
        )
        return res
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/ai-status")
def ai_status(current_user=Depends(STAFF)):
    """Tells the UI whether the Gemini option can be offered (the key itself is never exposed)."""
    from app.services import gemini_service
    from app.config import settings
    return {"available": gemini_service.is_configured(), "model": settings.GEMINI_MODEL,
            "max_rows": gemini_service.max_rows()}


@router.post("/convert")
def convert_raw_csv(
    file: UploadFile = File(...),
    category: str = Form(...),
    defaults: Optional[str] = Form(None),
    use_ai: bool = Form(False),
    db: Session = Depends(get_db),
    current_user=Depends(STAFF),
):
    """Convert a raw list (e.g. only college names) into the standard layout + validation report."""
    try:
        parsed = json.loads(defaults) if defaults else {}
        if not isinstance(parsed, dict):
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=400, detail="defaults must be a JSON object")
    try:
        return svc.convert_raw(db, file.filename, _read_upload(file), category, parsed, use_ai=use_ai)
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---- recycle bin -------------------------------------------------------------------------
def _bin_path(name: str) -> str:
    try:
        return svc.resolve_bin_file(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Recycle bin file not found")


@router.get("/recycle-bin")
def list_recycle_bin(current_user=Depends(STAFF)):
    return {"folder": "database/recycle_bin", "files": svc.list_bin_files()}


@router.get("/recycle-bin/{name}/download")
def download_bin_file(name: str, current_user=Depends(STAFF)):
    return FileResponse(_bin_path(name), media_type="text/csv", filename=name)


@router.post("/recycle-bin/{name}/import")
def import_from_recycle_bin(name: str, db: Session = Depends(get_db), current_user=Depends(STAFF)):
    """Re-import a bin file. Rows that still fail stay in the file; the file is removed when empty."""
    path = _bin_path(name)
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        return svc.import_csv(db, name, raw, replace_bin=True)
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/recycle-bin/{name}")
def delete_bin_file(name: str, current_user=Depends(ADMIN_ONLY)):
    os.remove(_bin_path(name))
    return {"status": "success", "detail": f"{name} removed from the recycle bin."}


class BatchDeleteRequest(BaseModel):
    entity_type: str
    ids: Optional[List[int]] = None
    delete_all: bool = False
    district_id: Optional[int] = None


@router.post("/delete-batch")
def delete_batch(req: BatchDeleteRequest, db: Session = Depends(get_db), current_user=Depends(ADMIN_ONLY)):
    """One-click batch deletion for any entity in the management hierarchy (admin only)."""
    entity = (req.entity_type or "").lower().strip()
    count = 0

    if entity in ("institutions", "institution"):
        q = db.query(Institution)
        if req.ids:
            q = q.filter(Institution.id.in_(req.ids))
        elif req.delete_all and req.district_id:
            q = q.filter(Institution.district_id == req.district_id)
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("cities", "district", "districts"):
        q = db.query(District)
        if req.ids:
            q = q.filter(District.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        ensure_unused(db, "district", [t.id for t in targets])
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("states", "state"):
        q = db.query(State)
        if req.ids:
            q = q.filter(State.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        ensure_unused(db, "state", [t.id for t in targets])
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("types", "institution_types", "institutiontype"):
        q = db.query(InstitutionType)
        if req.ids:
            q = q.filter(InstitutionType.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        ensure_unused(db, "institution type", [t.id for t in targets])
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("courses", "course"):
        # Only delete institution hierarchy courses; never wipe standalone Academy courses.
        q = db.query(Course).filter(Course.institution_id.isnot(None))
        if req.ids:
            q = q.filter(Course.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("branches", "branch"):
        q = db.query(Branch)
        if req.ids:
            q = q.filter(Branch.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("years", "academicyear", "academic_years"):
        q = db.query(AcademicYear)
        if req.ids:
            q = q.filter(AcademicYear.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("programs", "program", "institution_programs"):
        q = db.query(InstitutionProgram)
        if req.ids:
            q = q.filter(InstitutionProgram.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("syllabus", "syllabus_entries"):
        q = db.query(SyllabusEntry)
        if req.ids:
            q = q.filter(SyllabusEntry.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        targets = q.all()
        for t in targets:
            remove_uploaded_file(t.file_url)
            db.delete(t)
            count += 1
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported entity type: '{req.entity_type}'")

    db.commit()
    audit_service.record_audit_log(
        db,
        entity_type="institution" if entity in ("institutions", "institution") else entity,
        action="BULK_DELETE",
        user=current_user,
        details={"deleted": count, "delete_all": req.delete_all, "district_id": req.district_id, "ids_count": len(req.ids or [])},
    )
    return {"status": "success", "entity_type": entity, "deleted": count}


@router.get("/duplicates-preview")
def preview_duplicates(db: Session = Depends(get_db), current_user=Depends(ADMIN_ONLY)):
    """Read-only duplicate scan across hierarchy entities so admins can review before cleaning."""
    from collections import defaultdict

    def _dup_groups(rows, key_fn):
        g = defaultdict(list)
        for rid, name in rows:
            g[key_fn(name)].append(rid)
        return sum(len(ids) - 1 for ids in g.values() if len(ids) > 1)

    st_dups = _dup_groups(db.query(State.id, State.name).all(), lambda n: (n or "").strip().lower())
    ty_dups = _dup_groups(db.query(InstitutionType.id, InstitutionType.name).all(), lambda n: (n or "").strip().lower())

    d_groups = defaultdict(int)
    for _did, dname, sid in db.query(District.id, District.name, District.state_id).all():
        d_groups[(sid, (dname or "").strip().lower())] += 1
    dt_dups = sum(cnt - 1 for cnt in d_groups.values() if cnt > 1)

    i_groups = defaultdict(int)
    for _iid, iname, did, tid in db.query(Institution.id, Institution.name, Institution.district_id, Institution.institution_type_id).all():
        i_groups[(did, tid, (iname or "").strip().lower())] += 1
    inst_dups = sum(cnt - 1 for cnt in i_groups.values() if cnt > 1)

    total = st_dups + dt_dups + ty_dups + inst_dups
    return {
        "total_duplicates": total,
        "details": {
            "states": st_dups,
            "districts": dt_dups,
            "types": ty_dups,
            "institutions": inst_dups,
        },
    }


@router.post("/deduplicate")
def deduplicate_database(db: Session = Depends(get_db), current_user=Depends(ADMIN_ONLY)):
    """One-click cleanup and deduplication of institutions, districts, states, and types."""
    stats = deduplicate_and_trim_all(engine)
    total = sum(stats.values())
    audit_service.record_audit_log(
        db,
        entity_type="institution",
        action="DEDUPLICATE",
        user=current_user,
        details={"total_cleaned": total, "stats": stats},
    )
    return {
        "status": "success",
        "total_cleaned": total,
        "details": stats,
        "message": f"Successfully cleaned up {total} duplicate records across the database." if total > 0 else "Database is already clean with zero duplicates."
    }
