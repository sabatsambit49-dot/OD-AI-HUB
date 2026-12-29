from datetime import datetime
from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional

class UserBase(BaseModel):
    username: str
    email: EmailStr
    role: str = "viewer"  # admin, editor, viewer

class UserCreate(UserBase):
    password: str

class UserRegister(BaseModel):
    """Public self-registration payload. Role is never accepted from the client."""
    username: str
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def password_long_enough(cls, v):
        if len(v.strip()) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v

class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[str] = None
    password: Optional[str] = None

class UserResponse(UserBase):
    can_enter_data: bool = False
    can_market: bool = False
    is_staff: bool = False
    id: int
    is_approved: bool = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True
