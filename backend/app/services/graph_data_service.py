import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.schemas.graph import (
    AggregateCoverageSummary,
    CourseDistributionItem,
    DataSourceCitation,
    GraphDataResponse,
    GraphDataset,
    InstitutionBreakdownItem,
    InstitutionStatsResponse,
    MissingDataNotice,
    MultiInstitutionStatsResponse,
    ProgramCatalogItem,
    ProgramLevelSummary,
    StreamSummary,
)

logger = logging.getLogger("edutrack.graph_data")
CURRENT_ACADEMIC_YEAR = "2026-27"


def _year_sort_key(year_label: Optional[str]) -> tuple:
    if not year_label:
        return (0, "")
    s = year_label.strip()
    if s == CURRENT_ACADEMIC_YEAR:
        return (3, s)
    if s == "2025-26":
        return (2, s)
    return (1, s)


def get_branch_graph_data(db: Session, branch_id: int) -> GraphDataResponse:
    years = db.query(AcademicYear).filter(AcademicYear.branch_id == branch_id).order_by(AcademicYear.id.asc()).all()

    year_labels = [y.year_label for y in years]
    seats_data = [y.total_seats for y in years]
    enrolled_data = [y.student_strength for y in years]

    total_seats = sum(seats_data)
    total_enrolled = sum(enrolled_data)
    occupancy_rate = (total_enrolled / total_seats * 100) if total_seats > 0 else 0.0

    datasets = [
        GraphDataset(
            label="Total Seats",
            data=seats_data,
            backgroundColor="rgba(51, 102, 204, 0.8)",
            borderColor="#3366cc",
        ),
        GraphDataset(
            label="Students Enrolled",
            data=enrolled_data,
            backgroundColor="rgba(217, 119, 6, 0.8)",
            borderColor="#d97706",
        ),
    ]

    return GraphDataResponse(
        years=year_labels,
        datasets=datasets,
        total_seats=total_seats,
        total_enrolled=total_enrolled,
        occupancy_rate=round(occupancy_rate, 2),
    )


def get_academic_year_graph_data(db: Session, academic_year_id: int) -> GraphDataResponse:
    year = db.query(AcademicYear).filter(AcademicYear.id == academic_year_id).first()
    if not year:
        return GraphDataResponse(years=[], datasets=[])

    return GraphDataResponse(
        years=[year.year_label],
        datasets=[
            GraphDataset(label="Total Seats", data=[year.total_seats], backgroundColor="rgba(51, 102, 204, 0.8)"),
            GraphDataset(label="Students Enrolled", data=[year.student_strength], backgroundColor="rgba(217, 119, 6, 0.8)"),
        ],
        total_seats=year.total_seats,
        total_enrolled=year.student_strength,
        occupancy_rate=round((year.student_strength / year.total_seats * 100) if year.total_seats > 0 else 0.0, 2),
    )


def get_institution_graph_stats(db: Session, institution_id: int) -> InstitutionStatsResponse:
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        return InstitutionStatsResponse(
            institution_id=institution_id,
            institution_name="Unknown",
            total_courses=0,
            total_branches=0,
            total_seats=0,
            total_enrolled=0,
            occupancy_rate=0.0,
            branch_graph=GraphDataResponse(years=[], datasets=[]),
        )

    agg = get_multi_institution_graph_stats(db, [institution_id], sync_live=False)
    return InstitutionStatsResponse(
        institution_id=inst.id,
        institution_name=inst.name,
        total_courses=agg.total_courses,
        total_branches=agg.total_branches,
        total_seats=agg.total_seats,
        total_enrolled=agg.total_enrolled,
        occupancy_rate=agg.occupancy_rate,
        branch_graph=agg.branch_graph,
        course_distribution=agg.course_distribution,
    )


def _chunked(items: List[int], size: int = 500):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _infer_mc_program_level(course_name: str) -> str:
    upper = (course_name or "").upper()
    if any(k in upper for k in ("PH.D", "PHD", "DOCTOR")):
        return "Doctoral"
    if any(k in upper for k in ("M.TECH", "MASTER", "MBA", "MCA", "M.SC", "M.COM", "M.A", "PGDM", "POST GRADUATE", "LL.M")):
        return "PG"
    if "DIPLOMA" in upper or "POLYTECHNIC" in upper:
        return "Diploma"
    if any(k in upper for k in ("B.TECH", "BACHELOR", "B.SC", "B.COM", "B.A", "BCA", "BBA", "B.PHARM", "B.ARCH", "MBBS", "B.ED")):
        return "UG"
    return "UG"


def get_multi_institution_graph_stats(
    db: Session,
    institution_ids: List[int],
    academic_year: Optional[str] = None,
    program_level: Optional[str] = None,
    stream: Optional[str] = None,
    sync_live: bool = True,
) -> MultiInstitutionStatsResponse:
    """Aggregate all courses, levels, streams, intake, and reported enrollment across 1..N institutions."""
    unique_ids: List[int] = []
    seen = set()
    for raw_id in institution_ids or []:
        try:
            iid = int(raw_id)
        except (TypeError, ValueError):
            continue
        if iid > 0 and iid not in seen:
            seen.add(iid)
            unique_ids.append(iid)

    if not unique_ids:
        return MultiInstitutionStatsResponse(
            institution_ids=[],
            selected_count=0,
            institution_name="No Colleges Selected",
            total_courses=0,
            total_branches=0,
            total_seats=0,
            total_enrolled=0,
            occupancy_rate=0.0,
            branch_graph=GraphDataResponse(years=[], datasets=[]),
        )

    # Best-effort live 2026-27 AICTE course hydration when <= 12 AICTE colleges are inspected
    if sync_live and (not academic_year or academic_year == CURRENT_ACADEMIC_YEAR) and len(unique_ids) <= 12:
        try:
            from app.services.aicte_sync_service import sync_live_aicte_courses_for_institutions
            sync_live_aicte_courses_for_institutions(db, unique_ids, force=False)
        except Exception as exc:
            logger.debug("Live AICTE 2026-27 sync skipped: %s", exc)

    insts: List[Institution] = []
    for chunk in _chunked(unique_ids):
        insts.extend(
            db.query(Institution)
            .options(
                joinedload(Institution.district).joinedload(District.state),
                joinedload(Institution.institution_type),
            )
            .filter(Institution.id.in_(chunk))
            .all()
        )

    inst_by_id = {i.id: i for i in insts}
    ordered_ids = [iid for iid in unique_ids if iid in inst_by_id]

    if not ordered_ids:
        return MultiInstitutionStatsResponse(
            institution_ids=[],
            selected_count=0,
            institution_name="No Matching Colleges",
            total_courses=0,
            total_branches=0,
            total_seats=0,
            total_enrolled=0,
            occupancy_rate=0.0,
            branch_graph=GraphDataResponse(years=[], datasets=[]),
        )

    # Fetch verified InstitutionProgram rows
    all_programs: List[InstitutionProgram] = []
    for chunk in _chunked(ordered_ids):
        all_programs.extend(
            db.query(InstitutionProgram).filter(InstitutionProgram.institution_id.in_(chunk)).all()
        )

    # Fetch local Management Console Course -> Branch -> AcademicYear rows
    mc_courses: List[Course] = []
    for chunk in _chunked(ordered_ids):
        mc_courses.extend(db.query(Course).filter(Course.institution_id.in_(chunk)).all())
    mc_course_ids = [c.id for c in mc_courses]

    mc_branches: List[Branch] = []
    for chunk in _chunked(mc_course_ids):
        mc_branches.extend(db.query(Branch).filter(Branch.course_id.in_(chunk)).all())
    mc_branch_ids = [b.id for b in mc_branches]

    mc_years: List[AcademicYear] = []
    for chunk in _chunked(mc_branch_ids):
        mc_years.extend(db.query(AcademicYear).filter(AcademicYear.branch_id.in_(chunk)).all())

    # Organize available years, levels, streams before filtering so UI dropdowns remain accurate
    available_years_set = {p.academic_year for p in all_programs if p.academic_year}
    for y in mc_years:
        if y.year_label:
            available_years_set.add(y.year_label)
    available_academic_years = sorted(available_years_set, key=_year_sort_key, reverse=True)

    # Partition InstitutionProgram per institution: choose requested year, OR latest available per college (2026-27 > 2025-26)
    programs_by_inst_year: Dict[int, Dict[str, List[InstitutionProgram]]] = defaultdict(lambda: defaultdict(list))
    for p in all_programs:
        programs_by_inst_year[p.institution_id][p.academic_year].append(p)

    # Pre-index MC hierarchy per institution
    mc_courses_by_inst: Dict[int, List[Course]] = defaultdict(list)
    for c in mc_courses:
        if c.institution_id:
            mc_courses_by_inst[c.institution_id].append(c)
    mc_branches_by_course: Dict[int, List[Branch]] = defaultdict(list)
    for b in mc_branches:
        mc_branches_by_course[b.course_id].append(b)
    mc_years_by_branch: Dict[int, List[AcademicYear]] = defaultdict(list)
    for y in mc_years:
        mc_years_by_branch[y.branch_id].append(y)

    # Build unified per-institution program records without duplicating across years or sources
    selected_programs_by_inst: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    inst_latest_year: Dict[int, Optional[str]] = {}
    inst_sources: Dict[int, set] = defaultdict(set)

    for iid in ordered_ids:
        year_buckets = programs_by_inst_year.get(iid, {})
        chosen_year = None
        chosen_rows: List[InstitutionProgram] = []

        if academic_year:
            if academic_year in year_buckets:
                chosen_year = academic_year
                chosen_rows = year_buckets[academic_year]
        elif year_buckets:
            chosen_year = max(year_buckets.keys(), key=_year_sort_key)
            chosen_rows = year_buckets[chosen_year]

        if chosen_year:
            inst_latest_year[iid] = chosen_year

        seen_program_names = set()
        for p in chosen_rows:
            seen_program_names.add((p.course_name or "").strip().lower())
            if p.data_source:
                inst_sources[iid].add((p.data_source, p.academic_year, p.source_url))
            selected_programs_by_inst[iid].append({
                "institution_id": iid,
                "course_id": p.id,
                "course_name": p.course_name,
                "program_level": p.program_level,
                "raw_level": p.raw_level,
                "stream": p.stream or "General",
                "shift": p.shift,
                "study_mode": p.study_mode,
                "academic_year": p.academic_year,
                "approved_intake": p.approved_intake,
                "enrolled_students": p.enrolled_students,
                "placement_count": p.placement_count,
                "total_branches": 1,
                "data_source": p.data_source or f"AICTE ({p.academic_year})",
                "source_url": p.source_url,
                "is_current_year": p.academic_year == CURRENT_ACADEMIC_YEAR,
                "mc_years": [],
            })

        # Merge local Management Console courses if distinct OR if no AICTE programs exist
        for mc in mc_courses_by_inst.get(iid, []):
            c_name = (mc.name or mc.title or f"Course #{mc.id}").strip()
            branches_list = mc_branches_by_course.get(mc.id, [])
            ay_list: List[AcademicYear] = []
            for b in branches_list:
                ay_list.extend(mc_years_by_branch.get(b.id, []))

            if academic_year:
                ay_filtered = [y for y in ay_list if y.year_label == academic_year]
                if ay_list and not ay_filtered:
                    continue
                ay_list = ay_filtered

            c_seats = sum(y.total_seats for y in ay_list)
            c_enrolled = sum(y.student_strength for y in ay_list) if ay_list else None
            c_year = ay_list[0].year_label if len({y.year_label for y in ay_list}) == 1 and ay_list else (CURRENT_ACADEMIC_YEAR if not ay_list else ", ".join(sorted({y.year_label for y in ay_list})))

            # Never double-count identically named courses already present in InstitutionProgram for the same college.
            if c_name.lower() in seen_program_names:
                for existing_row in selected_programs_by_inst[iid]:
                    if (existing_row.get("course_name") or "").strip().lower() == c_name.lower():
                        existing_row["total_branches"] = max(existing_row.get("total_branches", 1), len(branches_list) or 1)
                        if ay_list:
                            existing_row["mc_years"] = ay_list
                            if existing_row.get("approved_intake") is None and c_seats:
                                existing_row["approved_intake"] = c_seats
                            if existing_row.get("enrolled_students") is None and c_enrolled is not None:
                                existing_row["enrolled_students"] = c_enrolled
                continue

            if not chosen_rows:
                inst_latest_year[iid] = c_year
            inst_sources[iid].add(("Management Console", c_year, None))

            selected_programs_by_inst[iid].append({
                "institution_id": iid,
                "course_id": mc.id,
                "course_name": c_name,
                "program_level": _infer_mc_program_level(c_name),
                "raw_level": "Local Directory",
                "stream": "College / Department",
                "shift": None,
                "study_mode": None,
                "academic_year": c_year,
                "approved_intake": c_seats,
                "enrolled_students": c_enrolled,
                "placement_count": None,
                "total_branches": len(branches_list) if branches_list else 1,
                "data_source": "Management Console",
                "source_url": None,
                "is_current_year": CURRENT_ACADEMIC_YEAR in (c_year or ""),
                "mc_years": ay_list,
            })

    # Collect available levels and streams from unfiltered selected_programs before level/stream filtering
    all_selected_rows = [row for iid in ordered_ids for row in selected_programs_by_inst.get(iid, [])]
    available_program_levels = sorted({r["program_level"] for r in all_selected_rows if r.get("program_level")})
    available_streams = sorted({r["stream"] for r in all_selected_rows if r.get("stream")})

    # Apply optional program_level & stream filters cleanly
    lvl_filter = program_level.strip().lower() if program_level and program_level.strip() else None
    stream_filter = stream.strip().lower() if stream and stream.strip() else None

    filtered_by_inst: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for iid in ordered_ids:
        for row in selected_programs_by_inst.get(iid, []):
            if lvl_filter and (row.get("program_level") or "").lower() != lvl_filter:
                continue
            if stream_filter and (row.get("stream") or "").lower() != stream_filter:
                continue
            filtered_by_inst[iid].append(row)

    # Compute aggregates across filtered rows
    total_seats = 0
    reported_enrolled_total = 0
    enrolled_reported_courses = 0
    total_program_rows = 0
    total_branches = 0

    course_buckets: Dict[str, Dict[str, Any]] = {}
    level_buckets: Dict[str, Dict[str, Any]] = {}
    stream_buckets: Dict[str, Dict[str, Any]] = {}
    year_chart_map: Dict[str, Dict[str, int]] = {}
    breakdown_list: List[InstitutionBreakdownItem] = []
    program_catalog: List[ProgramCatalogItem] = []
    missing_notices: List[MissingDataNotice] = []
    citation_map: Dict[str, Dict[str, Any]] = {}

    colleges_2026_27 = 0
    colleges_older = 0
    colleges_missing = 0

    for iid in ordered_ids:
        inst_obj = inst_by_id[iid]
        state_name = inst_obj.district.state.name if (inst_obj.district and inst_obj.district.state) else None
        district_name = inst_obj.district.name if inst_obj.district else None
        itype_name = inst_obj.institution_type.name if inst_obj.institution_type else None

        rows = filtered_by_inst.get(iid, [])
        all_rows_for_inst = selected_programs_by_inst.get(iid, [])

        if not all_rows_for_inst:
            colleges_missing += 1
            reason = (
                "Approved by AICTE but no course-level rows returned for the selected academic year."
                if inst_obj.aicte_id
                else f"No verified course-level intake data published in AICTE/AISHE APIs ({itype_name or 'Non-AICTE Institution'}). Add courses manually in Management Console if available."
            )
            missing_notices.append(
                MissingDataNotice(
                    institution_id=iid,
                    institution_name=inst_obj.name,
                    state_name=state_name,
                    district_name=district_name,
                    institution_type_name=itype_name,
                    reason=reason,
                )
            )
            data_status = "unavailable"
        else:
            has_curr = any(r.get("is_current_year") for r in all_rows_for_inst)
            if has_curr:
                colleges_2026_27 += 1
                data_status = "current_2026_27"
            else:
                colleges_older += 1
                data_status = "latest_available"

        inst_seats = 0
        inst_enrolled = 0
        inst_enrolled_reported = False
        inst_branches = 0
        inst_levels = sorted({r["program_level"] for r in rows if r.get("program_level")})

        for r in rows:
            total_program_rows += 1
            seats = r["approved_intake"] or 0
            enr = r["enrolled_students"]
            branches_cnt = r.get("total_branches") or 1

            total_seats += seats
            inst_seats += seats
            total_branches += branches_cnt
            inst_branches += branches_cnt

            if enr is not None:
                reported_enrolled_total += enr
                inst_enrolled += enr
                enrolled_reported_courses += 1
                inst_enrolled_reported = True

            # Citation tracking
            src_name = r.get("data_source") or "Verified Registry"
            cit = citation_map.setdefault(
                src_name,
                {"name": src_name, "academic_years": set(), "records_count": 0, "url": r.get("source_url")},
            )
            if r.get("academic_year"):
                cit["academic_years"].add(r["academic_year"])
            cit["records_count"] += 1

            # Year bar chart points: use granular MC AcademicYear rows when present, otherwise aggregate by row's academic_year
            if r.get("mc_years"):
                for y in r["mc_years"]:
                    yb = year_chart_map.setdefault(y.year_label, {"seats": 0, "enrolled": 0})
                    yb["seats"] += y.total_seats
                    yb["enrolled"] += y.student_strength
            else:
                ylbl = r.get("academic_year") or "Unlisted Year"
                yb = year_chart_map.setdefault(ylbl, {"seats": 0, "enrolled": 0})
                yb["seats"] += seats
                if enr is not None:
                    yb["enrolled"] += enr

            # Course distribution aggregation (by normalized course name)
            cname = r["course_name"].strip()
            ckey = cname.lower()
            cb = course_buckets.get(ckey)
            if not cb:
                cb = {
                    "course_id": r["course_id"],
                    "course_name": cname,
                    "program_level": r["program_level"],
                    "stream": r["stream"],
                    "total_branches": 0,
                    "total_seats": 0,
                    "total_enrolled": 0,
                    "student_strength": 0,
                    "reported_enrolled": None,
                    "academic_year": r["academic_year"],
                }
                course_buckets[ckey] = cb
            cb["total_branches"] += branches_cnt
            cb["total_seats"] += seats
            if enr is not None:
                cb["total_enrolled"] += enr
                cb["student_strength"] += enr
                cb["reported_enrolled"] = (cb["reported_enrolled"] or 0) + enr

            # Program level breakdown
            lvl = r["program_level"]
            lb = level_buckets.setdefault(
                lvl,
                {"level": lvl, "courses_count": 0, "colleges": set(), "total_intake": 0, "reported_enrolled": None},
            )
            lb["courses_count"] += 1
            lb["colleges"].add(iid)
            lb["total_intake"] += seats
            if enr is not None:
                lb["reported_enrolled"] = (lb["reported_enrolled"] or 0) + enr

            # Stream breakdown
            strm = r.get("stream") or "General"
            sb = stream_buckets.setdefault(
                strm.lower(),
                {"stream": strm, "courses_count": 0, "colleges": set(), "total_intake": 0, "reported_enrolled": None},
            )
            sb["courses_count"] += 1
            sb["colleges"].add(iid)
            sb["total_intake"] += seats
            if enr is not None:
                sb["reported_enrolled"] = (sb["reported_enrolled"] or 0) + enr

            program_catalog.append(
                ProgramCatalogItem(
                    institution_id=iid,
                    institution_name=inst_obj.name,
                    state_name=state_name,
                    district_name=district_name,
                    affiliating_university=inst_obj.affiliating_university,
                    course_name=cname,
                    program_level=r["program_level"],
                    raw_level=r.get("raw_level"),
                    stream=r.get("stream"),
                    shift=r.get("shift"),
                    study_mode=r.get("study_mode"),
                    academic_year=r["academic_year"],
                    approved_intake=r["approved_intake"],
                    enrolled_students=r["enrolled_students"],
                    placement_count=r.get("placement_count"),
                    data_source=r.get("data_source"),
                    source_url=r.get("source_url"),
                    is_current_year=bool(r.get("is_current_year")),
                )
            )

        inst_occ = round((inst_enrolled / inst_seats * 100), 2) if (inst_enrolled_reported and inst_seats > 0) else 0.0
        breakdown_list.append(
            InstitutionBreakdownItem(
                institution_id=iid,
                institution_name=inst_obj.name,
                state_name=state_name,
                district_name=district_name,
                institution_type_name=itype_name,
                affiliating_university=inst_obj.affiliating_university,
                aicte_id=inst_obj.aicte_id,
                aishe_code=inst_obj.aishe_code,
                total_courses=len(rows),
                total_branches=inst_branches,
                total_seats=inst_seats,
                total_enrolled=inst_enrolled,
                reported_enrolled=inst_enrolled if inst_enrolled_reported else None,
                occupancy_rate=inst_occ,
                latest_academic_year=inst_latest_year.get(iid),
                data_source=", ".join(sorted({s[0] for s in inst_sources.get(iid, [])})) or None,
                data_status=data_status,
                levels=inst_levels,
            )
        )

    reported_enrolled_final = reported_enrolled_total if enrolled_reported_courses > 0 else None
    occupancy_rate = (reported_enrolled_total / total_seats * 100) if (enrolled_reported_courses > 0 and total_seats > 0) else 0.0

    sorted_years = sorted(year_chart_map.keys())
    graph_data = GraphDataResponse(
        years=sorted_years,
        datasets=[
            GraphDataset(
                label="Total Seats",
                data=[year_chart_map[lbl]["seats"] for lbl in sorted_years],
                backgroundColor="rgba(51, 102, 204, 0.8)",
            ),
            GraphDataset(
                label="Students Enrolled",
                data=[year_chart_map[lbl]["enrolled"] for lbl in sorted_years],
                backgroundColor="rgba(217, 119, 6, 0.8)",
            ),
        ],
        total_seats=total_seats,
        total_enrolled=reported_enrolled_total,
        occupancy_rate=round(occupancy_rate, 2),
    )

    course_distribution = sorted(
        (CourseDistributionItem(**v) for v in course_buckets.values()),
        key=lambda item: (-item.total_seats, item.course_name.lower()),
    )

    program_level_breakdown = sorted(
        (
            ProgramLevelSummary(
                level=v["level"],
                courses_count=v["courses_count"],
                colleges_count=len(v["colleges"]),
                total_intake=v["total_intake"],
                reported_enrolled=v["reported_enrolled"],
            )
            for v in level_buckets.values()
        ),
        key=lambda x: (-x.total_intake, x.level),
    )

    stream_breakdown = sorted(
        (
            StreamSummary(
                stream=v["stream"],
                courses_count=v["courses_count"],
                colleges_count=len(v["colleges"]),
                total_intake=v["total_intake"],
                reported_enrolled=v["reported_enrolled"],
            )
            for v in stream_buckets.values()
        ),
        key=lambda x: (-x.total_intake, x.stream),
    )

    breakdown_list.sort(key=lambda item: (-item.total_seats, -item.total_courses, item.institution_name.lower()))
    program_catalog.sort(key=lambda item: (item.institution_name.lower(), item.program_level, item.course_name.lower()))

    if enrolled_reported_courses == 0:
        reporting_status = "not_reported"
    elif enrolled_reported_courses < total_program_rows:
        reporting_status = "partial"
    else:
        reporting_status = "complete"

    sources_used = [
        DataSourceCitation(
            name=v["name"],
            academic_years=sorted(v["academic_years"], key=_year_sort_key, reverse=True),
            records_count=v["records_count"],
            url=v["url"],
        )
        for v in citation_map.values()
    ]

    coverage_summary = AggregateCoverageSummary(
        target_academic_year=CURRENT_ACADEMIC_YEAR,
        colleges_with_2026_27_data=colleges_2026_27,
        colleges_with_older_data_only=colleges_older,
        colleges_without_course_data=colleges_missing,
        enrolled_reported_courses=enrolled_reported_courses,
        total_program_rows=total_program_rows,
        enrolled_reporting_status=reporting_status,
        colleges_missing_data=missing_notices[:100],
        sources_used=sources_used,
    )

    selected_count = len(ordered_ids)
    title_name = inst_by_id[ordered_ids[0]].name if selected_count == 1 else f"{selected_count} Selected Colleges"

    return MultiInstitutionStatsResponse(
        institution_ids=ordered_ids,
        selected_count=selected_count,
        institution_name=title_name,
        target_academic_year=CURRENT_ACADEMIC_YEAR,
        available_academic_years=available_academic_years,
        available_program_levels=available_program_levels,
        available_streams=available_streams,
        total_courses=total_program_rows,
        total_branches=total_branches,
        total_seats=total_seats,
        total_enrolled=reported_enrolled_total,
        reported_enrolled_students=reported_enrolled_final,
        occupancy_rate=round(occupancy_rate, 2),
        branch_graph=graph_data,
        course_distribution=course_distribution,
        institution_breakdown=breakdown_list,
        program_level_breakdown=program_level_breakdown,
        stream_breakdown=stream_breakdown,
        program_catalog=program_catalog[:2000],
        total_catalog_count=len(program_catalog),
        coverage_summary=coverage_summary,
    )
