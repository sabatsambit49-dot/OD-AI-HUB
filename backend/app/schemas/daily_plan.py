import datetime as dt
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

Hours = Optional[float]
Level = Literal["member", "lead", "manager"]
Priority = Literal["low", "medium", "high"]


class RoleIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    manager_role_id: Optional[int] = None


class RolePatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    manager_role_id: Optional[int] = None
    active: Optional[bool] = None


class ProfileIn(BaseModel):
    responsibilities: List[str] = []
    allowed_task_types: List[str] = []
    typical_tasks: List[str] = []
    tools: List[str] = []
    done_rules: List[str] = []
    not_this_role: List[str] = []
    default_daily_hours: float = Field(7, gt=0, le=24)


class TextIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class TeamIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    manager_person_id: Optional[int] = None
    lead_person_id: Optional[int] = None
    lead_can_plan: bool = False


class TeamPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    manager_person_id: Optional[int] = None
    lead_person_id: Optional[int] = None
    lead_can_plan: Optional[bool] = None
    active: Optional[bool] = None


class PersonIn(BaseModel):
    user_id: int
    name: str = Field(..., min_length=1, max_length=160)
    phone: Optional[str] = Field(None, max_length=30)
    team_id: Optional[int] = None
    role_id: Optional[int] = None
    daily_capacity_hours: Hours = Field(None, gt=0, le=24)
    access_level: Level = "member"
    notify_email: bool = True


class PersonPatch(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=160)
    phone: Optional[str] = Field(None, max_length=30)
    team_id: Optional[int] = None
    role_id: Optional[int] = None
    daily_capacity_hours: Hours = Field(None, gt=0, le=24)
    access_level: Optional[Level] = None
    notify_email: Optional[bool] = None
    active: Optional[bool] = None


class TaskIn(BaseModel):
    team_id: int
    date: dt.date
    person_id: int
    title: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = Field(None, max_length=4000)
    done_when: str = Field(..., min_length=1, max_length=2000)
    task_type: Optional[str] = Field(None, max_length=60)
    estimate_h: float = Field(..., gt=0, le=24)
    due_at: Optional[dt.datetime] = None
    priority: Priority = "medium"
    source_note_id: Optional[int] = None


class TaskPatch(BaseModel):
    person_id: Optional[int] = None
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    description: Optional[str] = Field(None, max_length=4000)
    done_when: Optional[str] = Field(None, min_length=1, max_length=2000)
    task_type: Optional[str] = Field(None, max_length=60)
    estimate_h: Optional[float] = Field(None, gt=0, le=24)
    due_at: Optional[dt.datetime] = None
    priority: Optional[Priority] = None


class PublishIn(BaseModel):
    task_ids: Optional[List[int]] = None
    acknowledge_overload: bool = False


class CarryIn(BaseModel):
    task_ids: List[int] = Field(..., min_length=1, max_length=200)
    to_date: dt.date


class NoteIn(BaseModel):
    team_id: int
    date: dt.date
    text: str = Field(..., min_length=3, max_length=4000)
    person_ids: List[int] = []


class AnswersIn(BaseModel):
    answers: Optional[str] = Field(None, max_length=4000)


class EventIn(BaseModel):
    kind: Literal["assigned", "started", "progress", "blocked", "completed", "comment"]
    comment: Optional[str] = Field(None, max_length=2000)
    pct: Optional[int] = Field(None, ge=0, le=100)
