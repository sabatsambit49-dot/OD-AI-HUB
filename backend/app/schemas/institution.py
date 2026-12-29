from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional, List
from app.schemas.district import DistrictResponse
from app.schemas.institution_type import InstitutionTypeResponse


class MappedCourseItem(BaseModel):
    course_name: str = Field(..., min_length=1, max_length=300)
    program_level: str = Field("UG", min_length=1, max_length=80)
    stream: Optional[str] = None
    branch_specialization: Optional[str] = None
    duration: Optional[str] = None
    academic_year: str = Field("2026-27", min_length=2, max_length=40)
    approved_intake: Optional[int] = Field(None, ge=0)
    enrolled_students: Optional[int] = Field(None, ge=0)
    verification_status: Optional[str] = "Pending Verification"
    data_source: Optional[str] = None
    sync_to_course_matrix: bool = True


class InstitutionBase(BaseModel):
    name: str
    address: Optional[str] = None
    city: Optional[str] = None
    pin_code: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    district_id: int
    institution_type_id: int
    aishe_code: Optional[str] = None
    aicte_id: Optional[str] = None
    aicte_permanent_id: Optional[str] = None
    affiliating_university: Optional[str] = None
    website: Optional[str] = None
    management_type: Optional[str] = None
    established_year: Optional[str] = None
    location_type: Optional[str] = None
    academic_year: Optional[str] = "2026-27"
    verification_status: Optional[str] = "Pending Verification"
    last_verified_at: Optional[datetime] = None
    data_source: Optional[str] = None


class InstitutionCreate(InstitutionBase):
    mapped_courses: Optional[List[MappedCourseItem]] = None


class InstitutionUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    pin_code: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    district_id: Optional[int] = None
    institution_type_id: Optional[int] = None
    aishe_code: Optional[str] = None
    aicte_id: Optional[str] = None
    aicte_permanent_id: Optional[str] = None
    affiliating_university: Optional[str] = None
    website: Optional[str] = None
    management_type: Optional[str] = None
    established_year: Optional[str] = None
    location_type: Optional[str] = None
    academic_year: Optional[str] = None
    verification_status: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    data_source: Optional[str] = None
    mapped_courses: Optional[List[MappedCourseItem]] = None


class InstitutionResponse(InstitutionBase):
    id: int
    created_at: datetime
    updated_at: datetime
    district: Optional[DistrictResponse] = None
    institution_type: Optional[InstitutionTypeResponse] = None

    class Config:
        from_attributes = True


class InstitutionSearchQuery(BaseModel):
    query: Optional[str] = None
    state_id: Optional[int] = None
    district_id: Optional[int] = None
    type_id: Optional[int] = None
    state_name: Optional[str] = None      # matched ignoring case and surrounding spaces
    district_name: Optional[str] = None
    city: Optional[str] = None               # matches Institution.city or District.name
    type_name: Optional[str] = None
    category: Optional[str] = None           # matched against InstitutionType.category
    affiliating_university: Optional[str] = None
    course: Optional[str] = None             # matches program/course/branch/stream name
    program_level: Optional[str] = None      # UG, PG, Diploma, Doctoral, etc.
    management_type: Optional[str] = None    # Government, Private, Aided, etc.
    has_programs: Optional[bool] = None      # Filter to institutions with verified course/program records
    verification_status: Optional[str] = None
    sort: Optional[str] = None               # name_asc (default) | name_desc | newest | oldest


class InstitutionPagedResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: List[InstitutionResponse]
