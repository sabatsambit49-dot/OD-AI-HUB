import os
import pandas as pd
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.crud import course_matrix_crud
from app.schemas.course_matrix import CourseMatrixCollegeCreate, CourseMatrixCollegeResponse
from app.utils.auth_utils import require_role
from app.models.institution import Institution
from app.models.catalog import CollegeCourse, InstitutionCourse
from app.services.catalog_service import sync_catalog
from app.models.district import District

router = APIRouter(
    prefix="/course-matrix",
    tags=["Course Matrix"]
)

# Cache the parsed Excel data so we only read the file once per mtime
_CACHE = {}


def _find_excel_file() -> Optional[str]:
    """Find Internship_related_institute.xlsx across project and upload locations."""
    curr_dir = os.path.dirname(os.path.abspath(__file__))          # backend/app/routers
    app_dir = os.path.dirname(curr_dir)                            # backend/app
    backend_dir = os.path.dirname(app_dir)                         # backend
    workspace_dir = os.path.dirname(backend_dir)                   # repo root

    candidates = [
        os.path.join(settings.UPLOAD_DIR, "Internship_related_institute.xlsx"),
        os.path.join(workspace_dir, "database", "Internship_related_institute.xlsx"),
        os.path.join(backend_dir, "uploads", "Internship_related_institute.xlsx"),
        os.path.join(backend_dir, "database", "Internship_related_institute.xlsx"),
        os.path.join(os.getcwd(), "database", "Internship_related_institute.xlsx"),
        os.path.join(os.getcwd(), "uploads", "Internship_related_institute.xlsx"),
        os.path.join(os.getcwd(), "Internship_related_institute.xlsx"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _infer_city_from_name(college_name: str) -> Optional[str]:
    """Extract clean city/district for Excel records whose name ends with ', <Place>'."""
    if not college_name or "," not in college_name:
        return "Ganjam"
    suffix = college_name.rsplit(",", 1)[-1].strip()
    if suffix.lower() == "berhampur":
        return "Berhampur"
    # Known Ganjam district towns in Internship_related_institute.xlsx
    return "Ganjam"


def _parse_excel():
    """Parse the Excel file and return courses and colleges data (cached by file mtime)."""
    file_path = _find_excel_file()

    if not file_path or not os.path.exists(file_path):
        return [], []

    mtime = os.path.getmtime(file_path)
    cached = _CACHE.get(file_path)
    if cached and cached["mtime"] == mtime:
        return cached["courses"], [dict(c) for c in cached["colleges"]]

    try:
        df = pd.read_excel(file_path, sheet_name="Course Matrix", header=None)
        headers = df.iloc[1].tolist()
        headers[0] = "Sl. No." if pd.isna(headers[0]) else headers[0]
        headers[1] = "College Name" if pd.isna(headers[1]) else headers[1]
        df.columns = headers
        df = df.iloc[2:].reset_index(drop=True)
        df = df.dropna(how='all', subset=["College Name"])

        course_columns = headers[2:]
        unique_courses = sorted({
            str(col).strip()
            for col in course_columns
            if pd.notna(col) and str(col).strip()
        })

        colleges_data = []
        for _, row in df.iterrows():
            cname = str(row["College Name"]).strip()
            college = {
                "sl_no": row["Sl. No."],
                "name": cname,
                "city": _infer_city_from_name(cname),
                "courses_offered": [],
                "source": "excel"
            }
            for course in unique_courses:
                if course in df.columns:
                    val = str(row[course]).strip().lower()
                    if val == 'yes':
                        college["courses_offered"].append(course)

            if college["courses_offered"]:
                colleges_data.append(college)

        _CACHE[file_path] = {
            "mtime": mtime,
            "courses": unique_courses,
            "colleges": colleges_data,
        }
        return unique_courses, [dict(c) for c in colleges_data]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error parsing Excel file: {str(e)}"
        )


def _merge_college_entry(merged: Dict[str, Dict[str, Any]], entry: Dict[str, Any], all_courses: set):
    name = (entry.get("name") or "").strip()
    if not name:
        return
    key = name.lower()
    courses = [c.strip() for c in (entry.get("courses_offered") or []) if c and c.strip()]
    for c in courses:
        all_courses.add(c)

    if key in merged:
        combined_courses = set(merged[key].get("courses_offered") or [])
        combined_courses.update(courses)
        merged[key]["courses_offered"] = sorted(combined_courses)
        if entry.get("city") and not merged[key].get("city"):
            merged[key]["city"] = entry["city"]
        # Prefer explicit DB/MC source tag when enriched
        if entry.get("source") == "db":
            merged[key]["source"] = "db"
            merged[key]["sl_no"] = entry.get("sl_no")
    else:
        merged[key] = {
            "sl_no": entry.get("sl_no"),
            "name": name,
            "city": entry.get("city"),
            "courses_offered": sorted(set(courses)),
            "source": entry.get("source"),
        }


@router.get("", response_model=Dict[str, Any])
async def get_course_matrix(db: Session = Depends(get_db)):
    """
    Returns real available courses and colleges merged from DB (CourseMatrixCollege & Institution courses) and verified Excel.
    """
    unique_courses, excel_colleges = _parse_excel()
    all_courses_set = set(unique_courses)
    merged_colleges: Dict[str, Dict[str, Any]] = {}

    for college in excel_colleges:
        _merge_college_entry(merged_colleges, college, all_courses_set)

    # DB colleges (CourseMatrixCollege)
    db_colleges = course_matrix_crud.get_colleges(db)
    for college in db_colleges:
        _merge_college_entry(merged_colleges, {
            "sl_no": college.id,
            "name": college.name,
            "city": college.city,
            "courses_offered": college.courses_offered or [],
            "source": "db",
        }, all_courses_set)

    # Staff-entered institution courses (directory imports are searched on the Institutions page instead)
    sync_catalog(db)
    mc_rows = (
        db.query(Institution.id, Institution.name, District.name, CollegeCourse.name)
        .join(InstitutionCourse, InstitutionCourse.institution_id == Institution.id)
        .join(CollegeCourse, InstitutionCourse.college_course_id == CollegeCourse.id)
        .outerjoin(District, Institution.district_id == District.id)
        .filter(InstitutionCourse.is_manual.is_(True))
        .all()
    )
    for inst_id, inst_name, district_name, course_name in mc_rows:
        _merge_college_entry(merged_colleges, {
            "sl_no": inst_id,
            "name": inst_name.strip(),
            "city": district_name.strip() if district_name else None,
            "courses_offered": [course_name],
            "source": "management_console",
        }, all_courses_set)

    colleges_list = sorted(merged_colleges.values(), key=lambda c: c["name"].lower())

    return {
        "courses": sorted(all_courses_set),
        "colleges": colleges_list,
    }


@router.get("/cities", response_model=List[str])
async def get_course_matrix_cities(db: Session = Depends(get_db)):
    """
    Returns distinct cities across all colleges (from CourseMatrixCollege DB, Excel, and Management Console).
    """
    _, excel_colleges = _parse_excel()
    cities_set = {c["city"].strip() for c in excel_colleges if c.get("city") and c["city"].strip()}
    cities_set.update(course_matrix_crud.get_college_cities(db))

    mc_cities = (
        db.query(District.name)
        .join(Institution, Institution.district_id == District.id)
        .join(InstitutionCourse, InstitutionCourse.institution_id == Institution.id)
        .filter(InstitutionCourse.is_manual.is_(True))
        .distinct()
        .all()
    )
    for (city_name,) in mc_cities:
        if city_name and city_name.strip():
            cities_set.add(city_name.strip())
    return sorted(cities_set)


@router.post("/colleges", response_model=CourseMatrixCollegeResponse, status_code=status.HTTP_201_CREATED)
async def add_college(
    college_in: CourseMatrixCollegeCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"]))
):
    """Add a new college to the course matrix (editor+ only)."""
    return course_matrix_crud.create_college(db, college_in)


@router.get("/colleges", response_model=List[CourseMatrixCollegeResponse])
async def list_colleges(
    city: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """List DB-stored colleges."""
    return course_matrix_crud.get_colleges(db, city=city)


@router.delete("/colleges/{college_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_college(
    college_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"]))
):
    """Delete a DB-stored course matrix college."""
    if not course_matrix_crud.delete_college(db, college_id):
        raise HTTPException(status_code=404, detail="College not found")
    return None
