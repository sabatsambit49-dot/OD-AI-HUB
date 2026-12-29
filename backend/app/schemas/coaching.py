from datetime import datetime
from pydantic import BaseModel
from typing import Optional, List


class CoachingCourseBase(BaseModel):
    course_name: str
    exam_category: Optional[str] = None
    subjects: Optional[str] = None
    mode: Optional[str] = None
    price: Optional[float] = None
    description: Optional[str] = None
    syllabus_url: Optional[str] = None


class CoachingCourseCreate(CoachingCourseBase):
    pass


class CoachingCourseUpdate(BaseModel):
    course_name: Optional[str] = None
    exam_category: Optional[str] = None
    subjects: Optional[str] = None
    mode: Optional[str] = None
    price: Optional[float] = None
    description: Optional[str] = None
    syllabus_url: Optional[str] = None


class CoachingCourseResponse(CoachingCourseBase):
    id: int
    coaching_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoachingBase(BaseModel):
    name: str
    street_address: Optional[str] = None
    city: Optional[str] = None
    block_tehsil: Optional[str] = None
    district: Optional[str] = "Ganjam"
    state: Optional[str] = "Odisha"
    pin_code: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    focus_area: Optional[str] = None
    listing_type: Optional[str] = "Coaching Institute"
    data_source: Optional[str] = None


class CoachingCreate(CoachingBase):
    pass


class CoachingUpdate(BaseModel):
    name: Optional[str] = None
    street_address: Optional[str] = None
    city: Optional[str] = None
    block_tehsil: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    pin_code: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    focus_area: Optional[str] = None
    listing_type: Optional[str] = None
    data_source: Optional[str] = None


class CoachingResponse(CoachingBase):
    id: int
    created_at: datetime
    updated_at: datetime
    courses: List[CoachingCourseResponse] = []

    class Config:
        from_attributes = True


class CoachingDetailResponse(CoachingResponse):
    courses: List[CoachingCourseResponse] = []


class CoachingListResponse(BaseModel):
    coachings: List[CoachingResponse]
    total: int
    district: Optional[str] = None
    state: Optional[str] = None