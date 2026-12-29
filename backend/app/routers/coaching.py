from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.coaching import (
    CoachingCreate,
    CoachingUpdate,
    CoachingResponse,
    CoachingCourseCreate,
    CoachingCourseUpdate,
    CoachingCourseResponse,
    CoachingDetailResponse,
    CoachingListResponse,
)
from app.crud import coaching_crud
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/coaching", tags=["Coaching"])


@router.get("", response_model=CoachingListResponse)
def list_coachings(
    district: Optional[str] = Query(None, description="Filter by district (e.g. Ganjam)"),
    state: Optional[str] = Query(None, description="Filter by state (e.g. Odisha)"),
    city: Optional[str] = Query(None, description="Filter by town or city"),
    block_tehsil: Optional[str] = Query(None, description="Filter by block or tehsil"),
    exam_category: Optional[str] = Query(None, description="Filter by competitive exam or course category"),
    listing_type: Optional[str] = Query(None, description="Filter by Coaching Institute or Individual Tutor"),
    search: Optional[str] = Query(None, description="Search institute name, locality, PIN code, course, or subject"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    coachings = coaching_crud.get_coachings(
        db,
        district=district,
        state=state,
        city=city,
        block_tehsil=block_tehsil,
        exam_category=exam_category,
        listing_type=listing_type,
        search=search,
        skip=skip,
        limit=limit,
    )
    total = coaching_crud.get_coachings_count(
        db,
        district=district,
        state=state,
        city=city,
        block_tehsil=block_tehsil,
        exam_category=exam_category,
        listing_type=listing_type,
        search=search,
    )
    return {"coachings": coachings, "total": total, "district": district, "state": state}


@router.get("/cities", response_model=List[str])
def get_coaching_cities(
    district: Optional[str] = Query(None, description="Filter towns/cities by district"),
    db: Session = Depends(get_db),
):
    return coaching_crud.get_coaching_cities(db, district=district)


@router.get("/blocks", response_model=List[str])
def get_coaching_blocks(
    district: Optional[str] = Query(None, description="Filter blocks/tehsils by district"),
    db: Session = Depends(get_db),
):
    return coaching_crud.get_coaching_blocks(db, district=district)


@router.get("/districts", response_model=List[str])
def get_coaching_districts(db: Session = Depends(get_db)):
    return coaching_crud.get_coaching_districts(db)


@router.get("/exam-categories", response_model=List[str])
def get_coaching_exam_categories(
    district: Optional[str] = Query(None, description="Filter exam categories by district"),
    db: Session = Depends(get_db),
):
    return coaching_crud.get_coaching_exam_categories(db, district=district)


@router.post("", response_model=CoachingResponse, status_code=status.HTTP_201_CREATED)
def create_coaching(
    coaching_in: CoachingCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    return coaching_crud.create_coaching(db, coaching_in)


@router.get("/{coaching_id}", response_model=CoachingDetailResponse)
def get_coaching_detail(coaching_id: int, db: Session = Depends(get_db)):
    coaching = coaching_crud.get_coaching(db, coaching_id)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    return CoachingDetailResponse.model_validate(coaching)


@router.put("/{coaching_id}", response_model=CoachingResponse)
def update_coaching(
    coaching_id: int,
    coaching_in: CoachingUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    coaching = coaching_crud.update_coaching(db, coaching_id, coaching_in)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    return coaching


@router.delete("/{coaching_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coaching(
    coaching_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin"])),
):
    success = coaching_crud.delete_coaching(db, coaching_id)
    if not success:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    return None


# Coaching Course endpoints
@router.get("/{coaching_id}/courses", response_model=List[CoachingCourseResponse])
def list_coaching_courses(coaching_id: int, db: Session = Depends(get_db)):
    coaching = coaching_crud.get_coaching(db, coaching_id)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    return coaching_crud.get_courses_by_coaching(db, coaching_id)


@router.post("/{coaching_id}/courses", response_model=CoachingCourseResponse, status_code=status.HTTP_201_CREATED)
def add_coaching_course(
    coaching_id: int,
    course_in: CoachingCourseCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    coaching = coaching_crud.get_coaching(db, coaching_id)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    return coaching_crud.create_coaching_course(db, coaching_id, course_in)


@router.put("/{coaching_id}/courses/{course_id}", response_model=CoachingCourseResponse)
def update_coaching_course(
    coaching_id: int,
    course_id: int,
    course_in: CoachingCourseUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    coaching = coaching_crud.get_coaching(db, coaching_id)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    course = coaching_crud.update_coaching_course(db, course_id, course_in)
    if not course or course.coaching_id != coaching_id:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.delete("/{coaching_id}/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coaching_course(
    coaching_id: int,
    course_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin"]))
):
    coaching = coaching_crud.get_coaching(db, coaching_id)
    if not coaching:
        raise HTTPException(status_code=404, detail="Coaching center not found")
    course = coaching_crud.get_coaching_course(db, course_id)
    if not course or course.coaching_id != coaching_id:
        raise HTTPException(status_code=404, detail="Course not found")
    success = coaching_crud.delete_coaching_course(db, course_id)
    if not success:
        raise HTTPException(status_code=404, detail="Course not found")
    return None
