from pydantic import BaseModel
from typing import Optional

class StateBase(BaseModel):
    name: str
    is_union_territory: Optional[bool] = False
    lgd_code: Optional[str] = None

class StateCreate(StateBase):
    pass

class StateUpdate(BaseModel):
    name: Optional[str] = None
    is_union_territory: Optional[bool] = None
    lgd_code: Optional[str] = None

class StateResponse(StateBase):
    id: int

    class Config:
        from_attributes = True
