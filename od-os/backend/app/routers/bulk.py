import csv
import io
import json
import os
from typing import Optional, List
from pydantic import BaseModel
from fastapi import APIRouter, Depends, Form, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from app.database.session import get_db, engine
from app.services import csv_import_service as svc
from app.crud import district_scope
from app.utils.auth_utils import require_role, require_data_entry
from app.config import settings
from app.models.institution import Institution
from app.models.course import Course
from app.models.branch import Branch
from app.models.academic_year import AcademicYear
from app.models.district import District
from app.models.state import State
from app.models.institution_type import InstitutionType
from app.models.syllabus_entry import SyllabusEntry
from app.database.migrate import deduplicate_and_trim_all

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
                writer.writerow([inst_name, state_name, district_name, type_name, c_name, b_name, y["year_label"], y["total_seats"], y["student_strength"]])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=institution_{institution_id}_report.csv"}
    )


# --------------------------------------------------------------------------------------
# Standard CSV import (see app/services/csv_import_service.py)
# --------------------------------------------------------------------------------------
STAFF = require_role(["admin", "editor"])


def _read_upload(file: UploadFile) -> bytes:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File must be a CSV format (.csv)")
    return file.file.read()


@router.get("/template")
def download_standard_template():
    """The one standard CSV layout used by every section."""
    return Response(
        content=svc.standard_template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=odaihub_standard_template.csv"},
    )


@router.post("/validate")
def validate_csv(file: UploadFile = File(...), db: Session = Depends(get_db), current_user=Depends(require_data_entry)):
    """Dry run: report what would be saved / rejected without touching the database."""
    try:
        return svc.import_csv(db, file.filename, _read_upload(file), dry_run=True)
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import-csv", status_code=status.HTTP_200_OK)
def bulk_import_csv(file: UploadFile = File(...), db: Session = Depends(get_db), current_user=Depends(require_data_entry)):
    """Import a standard-format CSV. Valid rows are saved; failed rows go to the recycle bin."""
    try:
        return svc.import_csv(db, file.filename, _read_upload(file))
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/ai-status")
def ai_status(current_user=Depends(require_data_entry)):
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
    current_user=Depends(require_data_entry),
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
def list_recycle_bin(current_user=Depends(require_data_entry)):
    return {"folder": "database/recycle_bin", "files": svc.list_bin_files()}


@router.get("/recycle-bin/{name}/download")
def download_bin_file(name: str, current_user=Depends(require_data_entry)):
    return FileResponse(_bin_path(name), media_type="text/csv", filename=name)


@router.post("/recycle-bin/{name}/import")
def import_from_recycle_bin(name: str, db: Session = Depends(get_db), current_user=Depends(require_data_entry)):
    """Re-import a bin file. Rows that still fail stay in the file; the file is removed when empty."""
    path = _bin_path(name)
    with open(path, "rb") as fh:
        raw = fh.read()
    try:
        return svc.import_csv(db, name, raw, replace_bin=True)
    except svc.ImportFileError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/recycle-bin/{name}")
def delete_bin_file(name: str, current_user=Depends(STAFF)):
    os.remove(_bin_path(name))
    return {"status": "success", "detail": f"{name} removed from the recycle bin."}


class BatchDeleteRequest(BaseModel):
    entity_type: str
    ids: Optional[List[int]] = None
    delete_all: bool = False
    district_id: Optional[int] = None


@router.post("/delete-batch")
def delete_batch(req: BatchDeleteRequest, db: Session = Depends(get_db), current_user=Depends(require_role(["admin"]))):
    """One-click batch deletion for any entity in the management hierarchy."""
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
        for t in targets:
            db.delete(t)
            count += 1

    elif entity in ("courses", "course"):
        q = db.query(Course)
        if req.ids:
            q = q.filter(Course.id.in_(req.ids))
        elif not req.delete_all:
            return {"deleted": 0}
        elif req.district_id:
            q = q.filter(Course.id.in_(district_scope.course_ids(req.district_id)))
        else:
            q = q.filter(Course.institution_id.isnot(None))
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
        elif req.district_id:
            q = q.filter(Branch.id.in_(district_scope.branch_ids(req.district_id)))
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
        elif req.district_id:
            q = q.filter(AcademicYear.id.in_(district_scope.year_ids(req.district_id)))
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
        elif req.district_id:
            q = q.filter(SyllabusEntry.academic_year_id.in_(district_scope.year_ids(req.district_id)))
        targets = q.all()
        for t in targets:
            if t.file_url and t.file_url.startswith("/static/uploads/"):
                p = os.path.join(settings.UPLOAD_DIR, os.path.basename(t.file_url))
                if os.path.isfile(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
            db.delete(t)
            count += 1
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported entity type: '{req.entity_type}'")

    db.commit()
    return {"status": "success", "entity_type": entity, "deleted": count}


@router.post("/deduplicate")
def deduplicate_database(current_user=Depends(STAFF)):
    """One-click cleanup and deduplication of institutions, districts, states, and types."""
    stats = deduplicate_and_trim_all(engine)
    total = sum(stats.values())
    return {
        "status": "success",
        "total_cleaned": total,
        "details": stats,
        "message": f"Successfully cleaned up {total} duplicate records across the database." if total > 0 else "Database is already clean with zero duplicates."
    }
