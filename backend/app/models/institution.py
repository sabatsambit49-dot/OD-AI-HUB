from datetime import datetime
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.models.catalog import City  # noqa: F401  (registers the FK target)
from app.database.base import Base


class Institution(Base):
    __tablename__ = "institutions"

    id = Column(Integer, primary_key=True, index=True)
    district_id = Column(Integer, ForeignKey("districts.id", ondelete="CASCADE"), nullable=False)
    institution_type_id = Column(Integer, ForeignKey("institution_types.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False, index=True)
    address = Column(String, nullable=True)
    city = Column(String, nullable=True, index=True)
    city_id = Column(Integer, ForeignKey("cities.id", ondelete="SET NULL"), nullable=True, index=True)
    pin_code = Column(String, nullable=True, index=True)
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    aishe_code = Column(String, nullable=True, index=True)
    aicte_id = Column(String, nullable=True, index=True)
    aicte_permanent_id = Column(String, nullable=True, index=True)
    affiliating_university = Column(String, nullable=True)
    website = Column(String, nullable=True)
    management_type = Column(String, nullable=True)
    established_year = Column(String, nullable=True)
    location_type = Column(String, nullable=True)
    academic_year = Column(String, nullable=True, default="2026-27")
    verification_status = Column(String, nullable=True, default="Verified", index=True)
    last_verified_at = Column(DateTime, nullable=True)
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    district = relationship("District", back_populates="institutions")
    institution_type = relationship("InstitutionType", back_populates="institutions")
    courses = relationship("Course", back_populates="institution", cascade="all, delete-orphan")
    programs = relationship("InstitutionProgram", back_populates="institution", cascade="all, delete-orphan")
    events = relationship("Event", back_populates="institution", cascade="all, delete-orphan")
