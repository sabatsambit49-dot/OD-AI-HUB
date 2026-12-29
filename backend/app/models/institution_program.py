from datetime import datetime
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.models.catalog import InstitutionCourse  # noqa: F401  (registers the FK target)
from app.database.base import Base


class InstitutionProgram(Base):
    """Verified academic course/program record per institution & academic year (e.g. AICTE 2026-27 / 2025-26)."""
    __tablename__ = "institution_programs"

    id = Column(Integer, primary_key=True, index=True)
    institution_id = Column(Integer, ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    institution_course_id = Column(Integer, ForeignKey("institution_courses.id", ondelete="SET NULL"), nullable=True, index=True)
    course_name = Column(String, nullable=False, index=True)
    program_level = Column(String, nullable=False, index=True)   # Normalized: UG, PG, Diploma, Doctoral, Integrated, etc.
    raw_level = Column(String, nullable=True)
    stream = Column(String, nullable=True, index=True)             # Department / Stream
    branch_specialization = Column(String, nullable=True)
    duration = Column(String, nullable=True)
    affiliating_university = Column(String, nullable=True)
    shift = Column(String, nullable=True)
    study_mode = Column(String, nullable=True)                     # FULL TIME, PART TIME
    academic_year = Column(String, nullable=False, index=True)     # e.g. "2026-27", "2025-26"
    approved_intake = Column(Integer, nullable=True)               # Null when source omits capacity
    enrolled_students = Column(Integer, nullable=True)             # Null when enrollment is not reported
    placement_count = Column(Integer, nullable=True)
    verification_status = Column(String, nullable=True, default="Verified", index=True)
    last_verified_at = Column(DateTime, nullable=True)
    data_source = Column(String, nullable=True)
    source_url = Column(String, nullable=True)
    fetched_at = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    institution = relationship("Institution", back_populates="programs")
