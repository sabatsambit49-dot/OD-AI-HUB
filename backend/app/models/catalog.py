"""Central master data that the rest of the hierarchy links to by permanent ID.

State -> District -> City <- Institution -> InstitutionCourse -> CollegeCourse (unique master)
InstitutionCourse -> InstitutionProgram (per session) and Course -> Branch -> AcademicYear -> Syllabus
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base


class CollegeCourse(Base):
    """One row per college course, however many institutions offer it."""
    __tablename__ = "college_courses"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    name_key = Column(String, nullable=False, unique=True, index=True)  # lower(trim(name))
    level = Column(String, nullable=True)
    department = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class InstitutionCourse(Base):
    """'This institution offers this course'."""
    __tablename__ = "institution_courses"
    __table_args__ = (UniqueConstraint("institution_id", "college_course_id", name="uq_institution_course"),)

    id = Column(Integer, primary_key=True)
    institution_id = Column(Integer, ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    college_course_id = Column(Integer, ForeignKey("college_courses.id", ondelete="RESTRICT"), nullable=False, index=True)
    is_manual = Column(Boolean, default=False, nullable=False)  # entered by staff, shown in the Course Matrix
    created_at = Column(DateTime, default=datetime.utcnow)

    college_course = relationship("CollegeCourse")


class City(Base):
    __tablename__ = "cities"
    __table_args__ = (UniqueConstraint("district_id", "name_key", name="uq_city_district"),)

    id = Column(Integer, primary_key=True)
    district_id = Column(Integer, ForeignKey("districts.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String, nullable=False)
    name_key = Column(String, nullable=False)


class AcademicSession(Base):
    """An academic session such as 2026-27."""
    __tablename__ = "academic_sessions"

    id = Column(Integer, primary_key=True)
    label = Column(String, nullable=False, unique=True)
    is_current = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
