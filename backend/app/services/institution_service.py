from typing import Optional, Dict, Any
from sqlalchemy.orm import Session, joinedload, selectinload
from app.models.institution import Institution
from app.models.district import District
from app.models.course import Course
from app.models.branch import Branch
from app.models.catalog import AcademicSession
from app.models.academic_year import AcademicYear
from app.models.event import Event


def get_institution_full_tree(db: Session, institution_id: int) -> Optional[Dict[str, Any]]:
    inst = (
        db.query(Institution)
        .options(
            joinedload(Institution.district).joinedload(District.state),
            joinedload(Institution.institution_type),
            selectinload(Institution.courses)
            .selectinload(Course.branches)
            .selectinload(Branch.academic_years)
            .selectinload(AcademicYear.syllabus_entries),
            selectinload(Institution.programs),
            selectinload(Institution.events),
        )
        .filter(Institution.id == institution_id)
        .first()
    )
    if not inst:
        return None

    sessions = dict(db.query(AcademicSession.id, AcademicSession.label).all())
    courses_tree = []
    for c in sorted(inst.courses or [], key=lambda x: x.id):
        branches_list = []
        for b in sorted(c.branches or [], key=lambda x: x.id):
            years_list = []
            for y in sorted(b.academic_years or [], key=lambda x: x.id):
                years_list.append({
                    "id": y.id,
                    "year_label": y.year_label,
                    "session_label": sessions.get(y.session_id),
                    "total_seats": y.total_seats,
                    "student_strength": y.student_strength,
                    "syllabi": [
                        {
                            "id": s.id,
                            "title": s.title,
                            "content_text": s.content_text,
                            "file_url": s.file_url,
                            "created_at": s.created_at,
                        }
                        for s in sorted(y.syllabus_entries or [], key=lambda x: x.id)
                    ],
                })

            branches_list.append({
                "id": b.id,
                "name": b.name,
                "academic_years": years_list,
            })

        courses_tree.append({
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "branches": branches_list,
        })

    programs_list = [
        {
            "id": p.id,
            "course_name": p.course_name,
            "program_level": p.program_level,
            "stream": p.stream,
            "branch_specialization": p.branch_specialization,
            "duration": p.duration,
            "shift": p.shift,
            "study_mode": p.study_mode,
            "academic_year": p.academic_year,
            "approved_intake": p.approved_intake,
            "enrolled_students": p.enrolled_students,
            "affiliating_university": p.affiliating_university or inst.affiliating_university,
            "verification_status": p.verification_status or "Verified",
            "data_source": p.data_source,
            "source_url": p.source_url,
        }
        for p in sorted(
            inst.programs or [],
            key=lambda x: (x.academic_year or "", x.program_level or "", x.course_name or ""),
            reverse=True,
        )
    ]

    events = sorted(inst.events or [], key=lambda e: e.event_date)

    return {
        "id": inst.id,
        "name": inst.name,
        "address": inst.address,
        "city": inst.city,
        "pin_code": inst.pin_code,
        "phone": inst.phone,
        "email": inst.email,
        "aishe_code": inst.aishe_code,
        "aicte_id": inst.aicte_id,
        "aicte_permanent_id": inst.aicte_permanent_id,
        "affiliating_university": inst.affiliating_university,
        "website": inst.website,
        "management_type": inst.management_type,
        "established_year": inst.established_year,
        "location_type": inst.location_type,
        "academic_year": inst.academic_year,
        "verification_status": inst.verification_status or "Verified",
        "last_verified_at": inst.last_verified_at,
        "data_source": inst.data_source,
        "district_id": inst.district_id,
        "district_name": inst.district.name if inst.district else None,
        "state_id": inst.district.state_id if inst.district else None,
        "state_name": inst.district.state.name if (inst.district and inst.district.state) else None,
        "state_is_ut": bool(inst.district.state.is_union_territory) if (inst.district and inst.district.state) else False,
        "institution_type_id": inst.institution_type_id,
        "institution_type_name": inst.institution_type.name if inst.institution_type else None,
        "institution_type_category": inst.institution_type.category if inst.institution_type else None,
        "regulatory_body": inst.institution_type.regulatory_body if inst.institution_type else None,
        "created_at": inst.created_at,
        "updated_at": inst.updated_at,
        "courses": courses_tree,
        "programs": programs_list,
        "events": [
            {
                "id": e.id,
                "name": e.name,
                "event_date": e.event_date,
                "description": e.description,
            }
            for e in events
        ],
    }
