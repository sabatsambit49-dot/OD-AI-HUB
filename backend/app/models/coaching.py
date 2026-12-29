from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.orm import relationship
from app.database.base import Base


class Coaching(Base):
    __tablename__ = "coaching_centers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    street_address = Column(Text, nullable=True)
    city = Column(String, nullable=True, index=True)          # Village, Town, or City
    block_tehsil = Column(String, nullable=True, index=True)  # Block or Tehsil
    district = Column(String, nullable=True, index=True, default="Ganjam")
    state = Column(String, nullable=True, index=True, default="Odisha")
    pin_code = Column(String, nullable=True, index=True)
    address = Column(Text, nullable=True)                     # Combined full address string
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    website = Column(String, nullable=True)
    focus_area = Column(String, nullable=True)
    listing_type = Column(String, nullable=True, index=True, default="Coaching Institute")  # "Coaching Institute" | "Individual Tutor"
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    courses = relationship("CoachingCourse", back_populates="coaching", cascade="all, delete-orphan")
