"""Sub-queries for "everything under the colleges of one city"."""
from sqlalchemy import select
from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.course import Course
from app.models.institution import Institution


def course_ids(district_id: int):
    colleges = select(Institution.id).where(Institution.district_id == district_id)
    return select(Course.id).where(Course.institution_id.in_(colleges))


def branch_ids(district_id: int):
    return select(Branch.id).where(Branch.course_id.in_(course_ids(district_id)))


def year_ids(district_id: int):
    return select(AcademicYear.id).where(AcademicYear.branch_id.in_(branch_ids(district_id)))
