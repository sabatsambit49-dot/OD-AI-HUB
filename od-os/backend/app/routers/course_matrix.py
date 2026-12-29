import os
import pandas as pd
from fastapi import APIRouter, HTTPException, status, Depends, Query
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.database.session import get_db
from app.crud import course_matrix_crud
from app.crud.unique import norm
from app.schemas.course_matrix import CourseMatrixCollegeCreate, CourseMatrixCollegeResponse
from app.utils.auth_utils import require_role
from app.models.institution import Institution
from app.models.course import Course
from app.models.district import District
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy import func, or_

router = APIRouter(
    prefix="/course-matrix",
    tags=["Course Matrix"]
)

# Cache the parsed data so we only read the file once
_CACHE = {}


def _find_excel_file() -> Optional[str]:
    """Find Internship_related_institute.xlsx in possible locations."""
    curr_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(curr_dir)
    portal_dir = os.path.dirname(backend_dir)
    
    candidates = [
        os.path.join(settings.UPLOAD_DIR, "Internship_related_institute.xlsx"),
        os.path.join(backend_dir, "uploads", "Internship_related_institute.xlsx"),
        os.path.join(portal_dir, "database", "Internship_related_institute.xlsx"),
        os.path.join(portal_dir, "backend", "uploads", "Internship_related_institute.xlsx"),
        os.path.join(os.getcwd(), "uploads", "Internship_related_institute.xlsx"),
        os.path.join(os.getcwd(), "Internship_related_institute.xlsx"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _parse_excel():
    """Parse the Excel file and return courses and colleges data."""
    file_path = _find_excel_file()

    if not file_path or not os.path.exists(file_path):
        # Graceful fallback: do not crash with 404
        return [], []

    try:
        # Read the Excel file, ignoring the first row (which is merged headers)
        df = pd.read_excel(file_path, sheet_name="Course Matrix", header=None)

        # Row index 1 (second row in Excel) contains the actual column headers
        headers = df.iloc[1].tolist()

        # Forward-fill any NaN in the first two columns (Sl. No. and College Name)
        headers[0] = "Sl. No." if pd.isna(headers[0]) else headers[0]
        headers[1] = "College Name" if pd.isna(headers[1]) else headers[1]

        # Assign the new headers to the dataframe
        df.columns = headers

        # Drop the first two rows (which were the merged header and the actual header)
        df = df.iloc[2:].reset_index(drop=True)

        # Drop any empty columns or rows if completely NA
        df = df.dropna(how='all', subset=["College Name"])

        course_columns = headers[2:]

        # Clean course columns to get unique valid course names
        unique_courses = []
        for col in course_columns:
            if pd.notna(col) and str(col).strip():
                unique_courses.append(str(col).strip())

        # Deduplicate and sort
        unique_courses = sorted(list(set(unique_courses)))

        # Prepare colleges data
        colleges_data = []
        for index, row in df.iterrows():
            college = {
                "sl_no": row["Sl. No."],
                "name": row["College Name"],
                "city": None,  # Excel doesn't have city column
                "courses_offered": [],
                "source": "excel"
            }
            # Only include courses that are marked "Yes"
            for course in unique_courses:
                if course in df.columns:
                    val = str(row[course]).strip().lower()
                    if val == 'yes':
                        college["courses_offered"].append(course)

            # Only include colleges that offer at least one course
            if college["courses_offered"] or True:
                colleges_data.append(college)

        return unique_courses, colleges_data

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error parsing Excel file: {str(e)}"
        )


@router.get("", response_model=Dict[str, Any])
def get_course_matrix(course: Optional[str] = None, city: Optional[str] = None, q: Optional[str] = None,
                      skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """
    Returns available courses and colleges (merged from Excel, CourseMatrixCollege DB, and Management Console institutions).
    """
    unique_courses, excel_colleges = _parse_excel()

    # Get DB colleges
    db_colleges = course_matrix_crud.get_colleges(db)
    db_colleges_data = []
    for college in db_colleges:
        db_colleges_data.append({
            "sl_no": college.id,
            "name": college.name,
            "city": college.city,
            "courses_offered": college.courses_offered or [],
            "source": "db"
        })

    extra_entries = excel_colleges + db_colleges_data

    offers = db.query(Course.institution_id).filter(Course.institution_id.isnot(None),
                                                    func.trim(Course.name) != "")

    all_courses_set = set(unique_courses)
    all_courses_set.update(n for (n,) in db.query(func.trim(Course.name))
                           .filter(Course.institution_id.isnot(None), func.trim(Course.name) != "").distinct())

    # Excel / matrix-only entries join a college by name plus city, and only if that is unambiguous.
    merged, extra = {}, {}
    for number, entry in enumerate(extra_entries):
        name, town = norm(entry["name"]), norm(entry.get("city"))
        matches = (db.query(Institution.id, District.name)
                   .join(District, Institution.district_id == District.id)
                   .filter(func.lower(func.trim(Institution.name)) == name, Institution.id.in_(offers))
                   .all())
        matches = [m for m in matches if not town or norm(m[1]) == town]
        if len(matches) == 1:
            merged.setdefault(matches[0][0], set()).update(entry["courses_offered"])
            continue
        row = extra.get((name, town))
        if row:
            row["courses_offered"] = sorted(set(row["courses_offered"]) | set(entry["courses_offered"]))
        else:
            extra[(name, town)] = {**entry, "id": f"entry-{number}"}

    text = (q or "").strip().lower()
    wanted_city = (city or "").strip().lower()
    extras = [e for e in extra.values()
              if (not course or course in e["courses_offered"])
              and text in e["name"].lower()
              and (not wanted_city or (e.get("city") or "").strip().lower() == wanted_city)]

    query = db.query(Institution).options(selectinload(Institution.courses), joinedload(Institution.district))
    if course:
        with_course = [i for i, names in merged.items() if course in names]
        query = query.filter(or_(Institution.id.in_(offers.filter(func.trim(Course.name) == course)),
                                 Institution.id.in_(with_course)))
    else:
        query = query.filter(Institution.id.in_(offers))
    if wanted_city:
        query = query.join(District, Institution.district_id == District.id)\
                     .filter(func.lower(func.trim(District.name)) == wanted_city)
    if text:
        query = query.filter(Institution.name.ilike(f"%{text}%"))

    skip, limit = max(skip, 0), min(max(limit, 0), 500)
    total = len(extras) + query.count()

    # Entries that are not in the Management Console come first, then the colleges by name.
    colleges = extras[skip:skip + limit]
    remaining = limit - len(colleges)
    if remaining:
        rows = (query.order_by(Institution.name, Institution.id)
                .offset(max(skip - len(extras), 0)).limit(remaining).all())
        for inst in rows:
            names = {c.name.strip() for c in inst.courses if c.name and c.name.strip()}
            colleges.append({
                "id": f"college-{inst.id}",
                "sl_no": inst.id,
                "name": inst.name.strip(),
                "city": inst.district.name if inst.district else None,
                "courses_offered": sorted(names | merged.get(inst.id, set())),
                "source": "management_console",
            })

    return {
        "courses": sorted(all_courses_set),
        "colleges": colleges,
        "total": total,
    }


@router.get("/cities", response_model=List[str])
async def get_course_matrix_cities(db: Session = Depends(get_db)):
    """
    Returns distinct cities across all colleges (from DB and Management Console).
    """
    cities_set = set(course_matrix_crud.get_college_cities(db))
    mc_cities = (
        db.query(District.name)
        .join(Institution, Institution.district_id == District.id)
        .join(Course, Course.institution_id == Institution.id)
        .distinct()
        .all()
    )
    for (city_name,) in mc_cities:
        if city_name and city_name.strip():
            cities_set.add(city_name.strip())
    return sorted(list(cities_set))


@router.post("/colleges", response_model=CourseMatrixCollegeResponse, status_code=status.HTTP_201_CREATED)
async def add_college(
    college_in: CourseMatrixCollegeCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"]))
):
    """
    Add a new college to the course matrix (editor+ only).
    """
    return course_matrix_crud.create_college(db, college_in)


@router.get("/colleges", response_model=List[CourseMatrixCollegeResponse])
async def list_colleges(
    city: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    List DB-stored colleges (for management).
    """
    return course_matrix_crud.get_colleges(db, city=city)