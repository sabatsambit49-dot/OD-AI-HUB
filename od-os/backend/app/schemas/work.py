from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models import work as m

Priority = Literal["low", "medium", "high"]
TaskStatus = Literal["todo", "in_progress", "done"]
Severity = Literal["low", "medium", "high", "critical"]
BugStatus = Literal["open", "in_progress", "fixed", "closed", "rejected"]


class _Trimmed(BaseModel):
    model_config = {"str_strip_whitespace": True}


class TaskCreate(_Trimmed):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    priority: Priority = "medium"
    due_date: Optional[date] = None
    team_id: Optional[int] = None
    assignee_id: Optional[int] = None
    everyone_in_team: bool = False


class TaskUpdate(_Trimmed):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    priority: Optional[Priority] = None
    due_date: Optional[date] = None
    status: Optional[TaskStatus] = None
    assignee_id: Optional[int] = None


class BugCreate(_Trimmed):
    title: str = Field(..., min_length=3, max_length=200)
    area: Optional[str] = Field(None, max_length=100)
    steps: str = Field(..., min_length=3)
    expected: Optional[str] = None
    actual: Optional[str] = None
    severity: Severity = "medium"
    team_id: int


class BugUpdate(_Trimmed):
    title: Optional[str] = Field(None, min_length=3, max_length=200)
    area: Optional[str] = Field(None, max_length=100)
    steps: Optional[str] = Field(None, min_length=3)
    expected: Optional[str] = None
    actual: Optional[str] = None
    severity: Optional[Severity] = None
    status: Optional[BugStatus] = None
    assignee_id: Optional[int] = None


class CommentCreate(_Trimmed):
    body: str = Field(..., min_length=1)


class TeamCreate(_Trimmed):
    name: str = Field(..., min_length=2, max_length=100)
    organisation: Literal["OD AI HUB", "Ciinzo"]


class RoleWrite(_Trimmed):
    name: str = Field(..., min_length=2, max_length=100)
    permissions: List[str] = []

    @field_validator("permissions")
    @classmethod
    def known(cls, v):
        unknown = set(v) - set(m.PERMISSIONS)
        if unknown:
            raise ValueError(f"Unknown permission: {', '.join(sorted(unknown))}")
        return sorted(set(v))


class MembershipWrite(BaseModel):
    team_id: int
    role_id: int


class PersonCreate(MembershipWrite):
    username: str = Field(..., min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)
