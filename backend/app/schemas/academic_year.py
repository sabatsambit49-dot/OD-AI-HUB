from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional


class AcademicYearBase(BaseModel):
    year_label: str = Field(..., min_length=1, max_length=100)
    total_seats: int = Field(..., ge=0)
    student_strength: int = Field(..., ge=0)
    branch_id: int
    college_name: Optional[str] = None
    session_id: Optional[int] = None


class AcademicYearCreate(AcademicYearBase):
    pass


class AcademicYearUpdate(BaseModel):
    year_label: Optional[str] = Field(None, min_length=1, max_length=100)
    total_seats: Optional[int] = Field(None, ge=0)
    student_strength: Optional[int] = Field(None, ge=0)
    branch_id: Optional[int] = None
    college_name: Optional[str] = None
    session_id: Optional[int] = None


class AcademicYearResponse(AcademicYearBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
