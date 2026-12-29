from datetime import datetime
from pydantic import BaseModel
from typing import Optional

class CourseBase(BaseModel):
    name: str
    description: Optional[str] = None
    institution_id: int

class CourseCreate(CourseBase):
    pass

class CourseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    institution_id: Optional[int] = None

class CourseResponse(BaseModel):
    # The `courses` table is shared with Academy courses (institution_id / name can be NULL),
    # so the response model must be tolerant or the whole list fails validation (HTTP 500).
    id: int
    name: Optional[str] = None
    description: Optional[str] = None
    institution_id: Optional[int] = None
    created_at: Optional[datetime] = None
    institution_name: Optional[str] = None
    city_name: Optional[str] = None

    class Config:
        from_attributes = True
