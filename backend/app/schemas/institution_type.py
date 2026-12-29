from pydantic import BaseModel
from typing import Optional

class InstitutionTypeBase(BaseModel):
    name: str
    category: Optional[str] = None
    regulatory_body: Optional[str] = None

class InstitutionTypeCreate(InstitutionTypeBase):
    pass

class InstitutionTypeUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    regulatory_body: Optional[str] = None

class InstitutionTypeResponse(InstitutionTypeBase):
    id: int

    class Config:
        from_attributes = True
