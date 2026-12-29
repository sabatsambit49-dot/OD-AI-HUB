from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship
from app.database.base import Base

class State(Base):
    __tablename__ = "states"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False, index=True)
    is_union_territory = Column(Boolean, default=False, nullable=True)
    lgd_code = Column(String, nullable=True)

    districts = relationship("District", back_populates="state", cascade="all, delete-orphan")
