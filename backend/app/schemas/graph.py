from pydantic import BaseModel
from typing import List, Optional


class GraphDataset(BaseModel):
    label: str
    data: List[int]
    backgroundColor: Optional[str] = None
    borderColor: Optional[str] = None


class GraphDataResponse(BaseModel):
    years: List[str]
    datasets: List[GraphDataset]
    total_seats: int = 0
    total_enrolled: int = 0
    occupancy_rate: float = 0.0


class CourseDistributionItem(BaseModel):
    course_id: int
    course_name: str
    program_level: Optional[str] = None
    stream: Optional[str] = None
    total_branches: int = 0
    total_seats: int = 0
    total_enrolled: int = 0
    student_strength: int = 0
    reported_enrolled: Optional[int] = None
    academic_year: Optional[str] = None


class InstitutionStatsResponse(BaseModel):
    institution_id: int
    institution_name: str
    total_courses: int
    total_branches: int
    total_seats: int
    total_enrolled: int
    occupancy_rate: float
    branch_graph: GraphDataResponse
    course_distribution: List[CourseDistributionItem] = []


class InstitutionBreakdownItem(BaseModel):
    institution_id: int
    institution_name: str
    state_name: Optional[str] = None
    district_name: Optional[str] = None
    institution_type_name: Optional[str] = None
    affiliating_university: Optional[str] = None
    aicte_id: Optional[str] = None
    aishe_code: Optional[str] = None
    total_courses: int = 0
    total_branches: int = 0
    total_seats: int = 0
    total_enrolled: int = 0
    reported_enrolled: Optional[int] = None
    occupancy_rate: float = 0.0
    latest_academic_year: Optional[str] = None
    data_source: Optional[str] = None
    data_status: str = "verified"  # "current_2026_27" | "latest_available" | "unavailable"
    levels: List[str] = []


class ProgramCatalogItem(BaseModel):
    institution_id: int
    institution_name: str
    state_name: Optional[str] = None
    district_name: Optional[str] = None
    affiliating_university: Optional[str] = None
    course_name: str
    program_level: str
    raw_level: Optional[str] = None
    stream: Optional[str] = None
    shift: Optional[str] = None
    study_mode: Optional[str] = None
    academic_year: str
    approved_intake: Optional[int] = None
    enrolled_students: Optional[int] = None
    placement_count: Optional[int] = None
    data_source: Optional[str] = None
    source_url: Optional[str] = None
    is_current_year: bool = False


class ProgramLevelSummary(BaseModel):
    level: str
    courses_count: int = 0
    colleges_count: int = 0
    total_intake: int = 0
    reported_enrolled: Optional[int] = None


class StreamSummary(BaseModel):
    stream: str
    courses_count: int = 0
    colleges_count: int = 0
    total_intake: int = 0
    reported_enrolled: Optional[int] = None


class MissingDataNotice(BaseModel):
    institution_id: int
    institution_name: str
    state_name: Optional[str] = None
    district_name: Optional[str] = None
    institution_type_name: Optional[str] = None
    reason: str


class DataSourceCitation(BaseModel):
    name: str
    academic_years: List[str] = []
    records_count: int = 0
    url: Optional[str] = None


class AggregateCoverageSummary(BaseModel):
    target_academic_year: str = "2026-27"
    colleges_with_2026_27_data: int = 0
    colleges_with_older_data_only: int = 0
    colleges_without_course_data: int = 0
    enrolled_reported_courses: int = 0
    total_program_rows: int = 0
    enrolled_reporting_status: str = "not_reported"  # "complete" | "partial" | "not_reported"
    colleges_missing_data: List[MissingDataNotice] = []
    sources_used: List[DataSourceCitation] = []


class AggregateInstitutionsStatsRequest(BaseModel):
    institution_ids: List[int] = []
    academic_year: Optional[str] = None   # None -> auto-prioritize 2026-27 then latest available
    program_level: Optional[str] = None   # UG, PG, Diploma, Doctoral, etc.
    stream: Optional[str] = None
    sync_live: bool = True


class MultiInstitutionStatsResponse(BaseModel):
    institution_ids: List[int]
    selected_count: int
    institution_name: str
    target_academic_year: str = "2026-27"
    available_academic_years: List[str] = []
    available_program_levels: List[str] = []
    available_streams: List[str] = []
    total_courses: int
    total_branches: int
    total_seats: int
    total_enrolled: int
    reported_enrolled_students: Optional[int] = None
    occupancy_rate: float
    branch_graph: GraphDataResponse
    course_distribution: List[CourseDistributionItem] = []
    institution_breakdown: List[InstitutionBreakdownItem] = []
    program_level_breakdown: List[ProgramLevelSummary] = []
    stream_breakdown: List[StreamSummary] = []
    program_catalog: List[ProgramCatalogItem] = []
    total_catalog_count: int = 0
    coverage_summary: AggregateCoverageSummary = AggregateCoverageSummary()
