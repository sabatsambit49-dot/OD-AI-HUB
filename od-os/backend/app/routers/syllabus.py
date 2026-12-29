import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.syllabus_entry import SyllabusEntryCreate, SyllabusEntryUpdate, SyllabusEntryResponse
from app.crud import syllabus_crud
from app.models.academic_year import AcademicYear
# pyrefly: ignore [missing-import]
from app.utils.validators import validate_pdf_file
from app.utils.file_upload import save_uploaded_file
from app.config import settings
from app.utils.auth_utils import require_role, require_data_entry

router = APIRouter(prefix="/syllabus", tags=["Syllabus"])

@router.get("")
def list_all_syllabus(
    institution_id: Optional[int] = None,
    course_id: Optional[int] = None,
    branch_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 5000,
    db: Session = Depends(get_db),
    district_id: Optional[int] = None,
):
    """Every syllabus entry with its college / course / branch / year, newest first."""
    return syllabus_crud.list_syllabus_overview(db, institution_id, course_id, branch_id, skip, limit, district_id)

@router.get("/branch/{branch_id}", response_model=List[SyllabusEntryResponse])
def get_syllabus_by_branch(branch_id: int, db: Session = Depends(get_db)):
    return syllabus_crud.get_syllabus_by_branch(db, branch_id)

@router.get("/academic-year/{academic_year_id}", response_model=List[SyllabusEntryResponse])
def get_syllabus_by_academic_year(academic_year_id: int, db: Session = Depends(get_db)):
    return syllabus_crud.get_syllabus_by_academic_year(db, academic_year_id)

@router.post("/upload", response_model=SyllabusEntryResponse, status_code=status.HTTP_201_CREATED)
def upload_syllabus_file(
    academic_year_id: int = Form(...),
    title: str = Form(...),
    content_text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(require_data_entry)
):
    if not file and not (content_text or "").strip():
        raise HTTPException(status_code=400, detail="Attach a PDF file or enter syllabus text.")
    # Check before saving the file, so a bad request doesn't leave an orphan upload behind.
    if not db.get(AcademicYear, academic_year_id):
        raise HTTPException(status_code=404, detail="Academic year not found")
    file_url = None
    if file:
        validate_pdf_file(file)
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
    current_user=Depends(require_data_entry)
):
    entry = syllabus_crud.update_syllabus_entry(db, id, syllabus_in)
    if not entry:
        raise HTTPException(status_code=404, detail="Syllabus entry not found")
    return entry

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_syllabus_entry(id: int, db: Session = Depends(get_db), current_user=Depends(require_role(["admin"]))):
    entry = syllabus_crud.get_syllabus_entry(db, id)
    file_url = entry.file_url if entry else None
    success = syllabus_crud.delete_syllabus_entry(db, id)
    if success and file_url and file_url.startswith("/static/uploads/"):
        path = os.path.join(settings.UPLOAD_DIR, os.path.basename(file_url))
        if os.path.isfile(path):
            os.remove(path)
    if not success:
        raise HTTPException(status_code=404, detail="Syllabus entry not found")
    return None
