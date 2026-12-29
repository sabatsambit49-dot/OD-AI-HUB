from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel


class ProblemStatementAttachmentResponse(BaseModel):
    id: int
    problem_statement_id: int
    filename: str
    file_url: str
    file_size: Optional[int] = None
    uploaded_at: datetime

    class Config:
        from_attributes = True


class ProblemStatementBase(BaseModel):
    title: str
    category: Optional[str] = None
    department: Optional[str] = None
    organization: Optional[str] = None
    difficulty: Optional[str] = None
    state_name: Optional[str] = None
    district_name: Optional[str] = None
    city: Optional[str] = None
    published_date: Optional[date] = None
    description: Optional[str] = None
    additional_info: Optional[str] = None
    file_url: Optional[str] = None


class ProblemStatementCreate(ProblemStatementBase):
    pass


class ProblemStatementUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    department: Optional[str] = None
    organization: Optional[str] = None
    difficulty: Optional[str] = None
    state_name: Optional[str] = None
    district_name: Optional[str] = None
    city: Optional[str] = None
    published_date: Optional[date] = None
    description: Optional[str] = None
    additional_info: Optional[str] = None
    file_url: Optional[str] = None


class ProblemStatementResponse(ProblemStatementBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    attachments: List[ProblemStatementAttachmentResponse] = []

    class Config:
        from_attributes = True


class ProblemStatementListResponse(BaseModel):
    problem_statements: List[ProblemStatementResponse]
    total: int
