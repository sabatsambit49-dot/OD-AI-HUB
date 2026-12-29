from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional

class AcademicYearBase(BaseModel):
    year_label: str
    total_seats: int
    student_strength: int
    branch_id: int
    college_name: Optional[str] = None

class AcademicYearCreate(AcademicYearBase):
    # Limits are on input only, so rows already stored can still be read.
    total_seats: int = Field(..., ge=0)
    student_strength: int = Field(..., ge=0)

class AcademicYearUpdate(BaseModel):
    year_label: Optional[str] = None
    total_seats: Optional[int] = Field(None, ge=0)
    student_strength: Optional[int] = Field(None, ge=0)
    branch_id: Optional[int] = None
    college_name: Optional[str] = None

class AcademicYearResponse(AcademicYearBase):
    id: int
    created_at: datetime
    branch_name: Optional[str] = None
    course_name: Optional[str] = None
    institution_name: Optional[str] = None
    institution_id: Optional[int] = None
    city_name: Optional[str] = None

    class Config:
        from_attributes = True
