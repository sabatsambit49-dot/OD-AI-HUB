import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.syllabus_entry import SyllabusEntryCreate, SyllabusEntryUpdate, SyllabusEntryResponse
from app.crud import syllabus_crud, academic_year_crud
# pyrefly: ignore [missing-import]
from app.utils.validators import validate_pdf_file
from app.utils.file_upload import save_uploaded_file
from app.utils.security_helpers import remove_uploaded_file
from app.config import settings
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/syllabus", tags=["Syllabus"])

@router.get("")
def list_all_syllabus(
    institution_id: Optional[int] = None,
    course_id: Optional[int] = None,
    branch_id: Optional[int] = None,
    session_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 5000,
    db: Session = Depends(get_db),
):
    """Every syllabus entry with its college / course / branch / year, newest first."""
    return syllabus_crud.list_syllabus_overview(db, institution_id, course_id, branch_id, skip, limit, session_id)

@router.get("/branch/{branch_id}", response_model=List[SyllabusEntryResponse])
def get_syllabus_by_branch(branch_id: int, db: Session = Depends(get_db)):
    return syllabus_crud.get_syllabus_by_branch(db, branch_id)

@router.get("/academic-year/{academic_year_id}", response_model=List[SyllabusEntryResponse])
def get_syllabus_by_academic_year(academic_year_id: int, db: Session = Depends(get_db)):
    return syllabus_crud.get_syllabus_by_academic_year(db, academic_year_id)

@router.post("/upload", response_model=SyllabusEntryResponse, status_code=status.HTTP_201_CREATED)
def upload_syllabus_file(
    title: str = Form(...),
    academic_year_id: Optional[int] = Form(None),
    branch_id: Optional[int] = Form(None),
    session_id: Optional[int] = Form(None),
    content_text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"]))
):
    if not file and not (content_text or "").strip():
        raise HTTPException(status_code=400, detail="Attach a PDF file or enter syllabus text.")
    if file:
        validate_pdf_file(file)
    if academic_year_id:
        if not academic_year_crud.get_academic_year(db, academic_year_id):
            raise HTTPException(status_code=404, detail="Academic year not found")
    elif branch_id and session_id:
        academic_year_id = academic_year_crud.get_or_create_for_session(db, branch_id, session_id).id
    else:
        raise HTTPException(status_code=400, detail="Choose a branch and an academic year.")
    file_url = None
    if file:
        file_url = save_uploaded_file(file)
        
    syllabus_in = SyllabusEntryCreate(
        academic_year_id=academic_year_id,
        title=title,
        content_text=content_text,
        file_url=file_url
    )
    return syllabus_crud.create_syllabus_entry(db, syllabus_in)

@router.put("/{id}", response_model=SyllabusEntryResponse)
def update_syllabus_entry(
    id: int,
    syllabus_in: SyllabusEntryUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"]))
):
    entry = syllabus_crud.update_syllabus_entry(db, id, syllabus_in)
    if not entry:
        raise HTTPException(status_code=404, detail="Syllabus entry not found")
    return entry


@router.put("/{id}/file", response_model=SyllabusEntryResponse)
def update_syllabus_with_file(
    id: int,
    academic_year_id: Optional[int] = Form(None),
    branch_id: Optional[int] = Form(None),
    session_id: Optional[int] = Form(None),
    title: Optional[str] = Form(None),
    content_text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    existing = syllabus_crud.get_syllabus_entry(db, id)
    if not existing:
        raise HTTPException(status_code=404, detail="Syllabus entry not found")
    old_url = existing.file_url
    if not academic_year_id and branch_id and session_id:
        academic_year_id = academic_year_crud.get_or_create_for_session(db, branch_id, session_id).id
    file_url = None
    if file and file.filename:
        validate_pdf_file(file)
        file_url = save_uploaded_file(file)
    entry = syllabus_crud.update_syllabus_entry(
        db,
        id,
        SyllabusEntryUpdate(
            academic_year_id=academic_year_id,
            title=title.strip() if title else None,
            content_text=content_text,
            file_url=file_url,
        ),
    )
    if file_url and old_url and old_url != file_url:
        remove_uploaded_file(old_url)
    return entry

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_syllabus_entry(id: int, db: Session = Depends(get_db), current_user=Depends(require_role(["admin"]))):
    entry = syllabus_crud.get_syllabus_entry(db, id)
    file_url = entry.file_url if entry else None
    success = syllabus_crud.delete_syllabus_entry(db, id)
    if success:
        remove_uploaded_file(file_url)
    if not success:
        raise HTTPException(status_code=404, detail="Syllabus entry not found")
    return None
