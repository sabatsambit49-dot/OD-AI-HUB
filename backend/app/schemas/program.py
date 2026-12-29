from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ProgramBase(BaseModel):
    institution_id: int
    course_name: str = Field(..., min_length=1, max_length=300)
    program_level: str = Field("UG", min_length=1, max_length=80)
    raw_level: Optional[str] = None
    stream: Optional[str] = None
    branch_specialization: Optional[str] = None
    duration: Optional[str] = None
    affiliating_university: Optional[str] = None
    shift: Optional[str] = "1st Shift"
    study_mode: Optional[str] = "FULL TIME"
    academic_year: str = Field("2026-27", min_length=2, max_length=40)
    approved_intake: Optional[int] = Field(None, ge=0)
    enrolled_students: Optional[int] = Field(None, ge=0)
    placement_count: Optional[int] = Field(None, ge=0)
    verification_status: Optional[str] = "Pending Verification"
    last_verified_at: Optional[datetime] = None
    data_source: Optional[str] = None
    source_url: Optional[str] = None


class ProgramCreate(ProgramBase):
    pass


class ProgramUpdate(BaseModel):
    institution_id: Optional[int] = None
    course_name: Optional[str] = None
    program_level: Optional[str] = None
    raw_level: Optional[str] = None
    stream: Optional[str] = None
    branch_specialization: Optional[str] = None
    duration: Optional[str] = None
    affiliating_university: Optional[str] = None
    shift: Optional[str] = None
    study_mode: Optional[str] = None
    academic_year: Optional[str] = None
    approved_intake: Optional[int] = Field(None, ge=0)
    enrolled_students: Optional[int] = Field(None, ge=0)
    placement_count: Optional[int] = Field(None, ge=0)
    verification_status: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    data_source: Optional[str] = None
    source_url: Optional[str] = None


class ProgramResponse(ProgramBase):
    id: int
    institution_name: Optional[str] = None
    district_name: Optional[str] = None
    state_name: Optional[str] = None
    fetched_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ProgramPagedResponse(BaseModel):
    total: int
    skip: int
    limit: int
    items: List[ProgramResponse]
    available_academic_years: List[str] = []
    available_program_levels: List[str] = []
    available_streams: List[str] = []
