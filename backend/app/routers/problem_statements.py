import os
import re
from datetime import date
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.schemas.problem_statement import (
    ProblemStatementCreate,
    ProblemStatementUpdate,
    ProblemStatementResponse,
    ProblemStatementListResponse,
)
from app.crud import problem_statement_crud
from app.utils.validators import validate_pdf_file
from app.utils.file_upload import save_uploaded_file
from app.utils.auth_utils import require_role
from app.utils.security_helpers import remove_uploaded_file

router = APIRouter(prefix="/problem-statements", tags=["Problem Statements"])


def _safe_filename(raw_name: Optional[str]) -> str:
    base = os.path.basename((raw_name or "document.pdf").strip()) or "document.pdf"
    cleaned = re.sub(r"[^A-Za-z0-9._\-\s]", "_", base).strip()
    return cleaned or "document.pdf"


def _parse_date_opt(raw_date: Optional[str]) -> Optional[date]:
    if not raw_date or not raw_date.strip():
        return None
    try:
        return date.fromisoformat(raw_date.strip()[:10])
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid published_date format. Use YYYY-MM-DD.",
        )


def _save_pdf_batch(uploads: List[UploadFile]) -> List[Dict[str, Any]]:
    valid_uploads = [u for u in uploads if u and u.filename]
    if not valid_uploads:
        return []

    # Validate every file before writing any to disk
    sizes: List[int] = []
    for u in valid_uploads:
        validate_pdf_file(u)
        u.file.seek(0, os.SEEK_END)
        sizes.append(u.file.tell())
        u.file.seek(0)

    saved: List[Dict[str, Any]] = []
    try:
        for u, fsize in zip(valid_uploads, sizes):
            url = save_uploaded_file(u)
            saved.append(
                {
                    "filename": _safe_filename(u.filename),
                    "file_url": url,
                    "file_size": fsize,
                }
            )
    except Exception:
        for item in saved:
            remove_uploaded_file(item["file_url"])
        raise
    return saved


@router.get("", response_model=ProblemStatementListResponse)
def list_problem_statements(
    category: Optional[str] = Query(None, description="Filter by category"),
    difficulty: Optional[str] = Query(None, description="Filter by difficulty"),
    state_name: Optional[str] = Query(None, description="Filter by state"),
    department: Optional[str] = Query(None, description="Filter by department or sector"),
    search: Optional[str] = Query(None, description="Search keyword across title, description, location, department, PDF names"),
    has_pdf: Optional[bool] = Query(None, description="Filter items with PDF files"),
    has_text: Optional[bool] = Query(None, description="Filter items with text descriptions"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    items = problem_statement_crud.get_problem_statements(
        db,
        category=category,
        difficulty=difficulty,
        state_name=state_name,
        department=department,
        search=search,
        has_pdf=has_pdf,
        has_text=has_text,
        skip=skip,
        limit=limit,
    )
    total = problem_statement_crud.get_problem_statements_count(
        db,
        category=category,
        difficulty=difficulty,
        state_name=state_name,
        department=department,
        search=search,
        has_pdf=has_pdf,
        has_text=has_text,
    )
    return {"problem_statements": items, "total": total}


@router.get("/categories", response_model=List[str])
def get_categories(db: Session = Depends(get_db)):
    return problem_statement_crud.get_problem_statement_categories(db)


@router.get("/states", response_model=List[str])
def get_states(db: Session = Depends(get_db)):
    return problem_statement_crud.get_problem_statement_states(db)


@router.get("/{id}", response_model=ProblemStatementResponse)
def get_problem_statement_detail(id: int, db: Session = Depends(get_db)):
    statement = problem_statement_crud.get_problem_statement(db, id)
    if not statement:
        raise HTTPException(status_code=404, detail="Problem statement not found")
    return statement


@router.post("", response_model=ProblemStatementResponse, status_code=status.HTTP_201_CREATED)
def create_problem_statement(
    title: str = Form(...),
    category: Optional[str] = Form(None),
    department: Optional[str] = Form(None),
    organization: Optional[str] = Form(None),
    difficulty: Optional[str] = Form(None),
    state_name: Optional[str] = Form(None),
    district_name: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    published_date: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    additional_info: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    files: Optional[List[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    uploads = list(files or [])
    if file and file.filename:
        uploads.insert(0, file)
    saved_attachments = _save_pdf_batch(uploads)

    statement_in = ProblemStatementCreate(
        title=title.strip(),
        category=category.strip() if category and category.strip() else None,
        department=department.strip() if department and department.strip() else None,
        organization=organization.strip() if organization and organization.strip() else None,
        difficulty=difficulty.strip() if difficulty and difficulty.strip() else None,
        state_name=state_name.strip() if state_name and state_name.strip() else None,
        district_name=district_name.strip() if district_name and district_name.strip() else None,
        city=city.strip() if city and city.strip() else None,
        published_date=_parse_date_opt(published_date),
        description=description.strip() if description and description.strip() else None,
        additional_info=additional_info.strip() if additional_info and additional_info.strip() else None,
        file_url=saved_attachments[0]["file_url"] if saved_attachments else None,
    )
    return problem_statement_crud.create_problem_statement(db, statement_in, attachments_meta=saved_attachments)


@router.put("/{id}", response_model=ProblemStatementResponse)
def update_problem_statement(
    id: int,
    title: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    department: Optional[str] = Form(None),
    organization: Optional[str] = Form(None),
    difficulty: Optional[str] = Form(None),
    state_name: Optional[str] = Form(None),
    district_name: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    published_date: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    additional_info: Optional[str] = Form(None),
    remove_file: Optional[bool] = Form(False),
    file: Optional[UploadFile] = File(None),
    files: Optional[List[UploadFile]] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    existing = problem_statement_crud.get_problem_statement(db, id)
    if not existing:
        raise HTTPException(status_code=404, detail="Problem statement not found")

    old_urls = [att.file_url for att in (existing.attachments or []) if att.file_url]
    if existing.file_url and existing.file_url not in old_urls:
        old_urls.append(existing.file_url)

    uploads = list(files or [])
    if file and file.filename:
        uploads.insert(0, file)
    saved_attachments = _save_pdf_batch(uploads)

    file_url_cmd: Optional[str] = None
    if remove_file:
        file_url_cmd = "__REMOVE__"

    statement_update = ProblemStatementUpdate(
        title=title.strip() if title is not None else None,
        category=(category.strip() or None) if category is not None else None,
        department=(department.strip() or None) if department is not None else None,
        organization=(organization.strip() or None) if organization is not None else None,
        difficulty=(difficulty.strip() or None) if difficulty is not None else None,
        state_name=(state_name.strip() or None) if state_name is not None else None,
        district_name=(district_name.strip() or None) if district_name is not None else None,
        city=(city.strip() or None) if city is not None else None,
        published_date=_parse_date_opt(published_date) if published_date is not None else None,
        description=(description.strip() or None) if description is not None else None,
        additional_info=(additional_info.strip() or None) if additional_info is not None else None,
        file_url=file_url_cmd,
    )

    updated = problem_statement_crud.update_problem_statement(
        db,
        id,
        statement_update,
        new_attachments_meta=saved_attachments,
    )
    if remove_file:
        for url in old_urls:
            remove_uploaded_file(url)
    return updated


@router.post("/{id}/attachments", response_model=ProblemStatementResponse, status_code=status.HTTP_201_CREATED)
def upload_problem_statement_attachments(
    id: int,
    files: Optional[List[UploadFile]] = File(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    existing = problem_statement_crud.get_problem_statement(db, id)
    if not existing:
        raise HTTPException(status_code=404, detail="Problem statement not found")

    uploads = list(files or [])
    if file and file.filename:
        uploads.append(file)
    if not any(u and u.filename for u in uploads):
        raise HTTPException(status_code=400, detail="Please select at least one PDF file to upload.")

    saved_attachments = _save_pdf_batch(uploads)
    return problem_statement_crud.add_attachments(db, id, saved_attachments)


@router.get("/{id}/attachments/{attachment_id}/download")
def download_problem_statement_attachment(id: int, attachment_id: int, db: Session = Depends(get_db)):
    att = problem_statement_crud.get_attachment(db, id, attachment_id)
    if not att:
        raise HTTPException(status_code=404, detail="PDF attachment not found")

    fname_disk = os.path.basename(att.file_url or "")
    file_path = os.path.join(settings.UPLOAD_DIR, fname_disk)
    if not fname_disk or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="Stored PDF file is missing on server")

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=att.filename or "problem-statement.pdf",
    )


@router.delete("/{id}/attachments/{attachment_id}", response_model=ProblemStatementResponse)
def delete_problem_statement_attachment(
    id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    removed_url = problem_statement_crud.delete_attachment(db, id, attachment_id)
    if removed_url is None:
        raise HTTPException(status_code=404, detail="PDF attachment not found")
    remove_uploaded_file(removed_url)
    return problem_statement_crud.get_problem_statement(db, id)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_problem_statement(
    id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    existing = problem_statement_crud.get_problem_statement(db, id)
    if not existing:
        raise HTTPException(status_code=404, detail="Problem statement not found")

    urls_to_remove = [att.file_url for att in (existing.attachments or []) if att.file_url]
    if existing.file_url and existing.file_url not in urls_to_remove:
        urls_to_remove.append(existing.file_url)

    success = problem_statement_crud.delete_problem_statement(db, id)
    if not success:
        raise HTTPException(status_code=404, detail="Problem statement not found")

    for url in urls_to_remove:
        remove_uploaded_file(url)
    return None
