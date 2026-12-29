from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class UserBase(BaseModel):
    username: str
    email: EmailStr
    role: str = "viewer"  # admin, editor, viewer


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)


class UserRegister(BaseModel):
    """Public self-registration payload. Role is never accepted from the client."""
    username: str = Field(..., min_length=2, max_length=64)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    password: Optional[str] = Field(None, min_length=8, max_length=128)


class UserResponse(UserBase):
    id: int
    is_approved: bool = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
