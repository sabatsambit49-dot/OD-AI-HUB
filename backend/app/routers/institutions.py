from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.institution import (
    InstitutionCreate,
    InstitutionUpdate,
    InstitutionResponse,
    InstitutionSearchQuery,
    InstitutionPagedResponse,
)
from app.crud import institution_crud
from app.services.catalog_service import sync_catalog
from app.services import search_service, institution_service, india_directory_service, audit_service
from app.utils.auth_utils import require_role

router = APIRouter(prefix="/institutions", tags=["Institutions"])
ADMIN_ONLY = require_role(["admin"])


@router.get("", response_model=List[InstitutionResponse])
def list_institutions(
    state_id: Optional[int] = None,
    district_id: Optional[int] = None,
    type_id: Optional[int] = None,
    search: Optional[str] = None,
    has_courses: bool = False,
    skip: int = 0,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    return institution_crud.get_institutions(
        db,
        state_id=state_id,
        district_id=district_id,
        type_id=type_id,
        search=search,
        has_courses=has_courses,
        skip=skip,
        limit=limit,
    )


@router.post("/search", response_model=List[InstitutionResponse])
def search_institutions(
    search_query: InstitutionSearchQuery,
    skip: int = 0,
    limit: int = 5000,
    db: Session = Depends(get_db),
):
    return search_service.search_institutions(
        db=db,
        query=search_query.query,
        state_id=search_query.state_id,
        district_id=search_query.district_id,
        type_id=search_query.type_id,
        state_name=search_query.state_name,
        district_name=search_query.district_name,
        city=search_query.city,
        type_name=search_query.type_name,
        category=search_query.category,
        affiliating_university=search_query.affiliating_university,
        course=search_query.course,
        program_level=search_query.program_level,
        management_type=search_query.management_type,
        has_programs=search_query.has_programs,
        verification_status=search_query.verification_status,
        sort=search_query.sort,
        skip=skip,
        limit=limit,
    )


@router.post("/search-paged", response_model=InstitutionPagedResponse)
def search_institutions_paged(
    search_query: InstitutionSearchQuery,
    skip: int = Query(0, ge=0),
    limit: int = Query(24, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Fast paginated institution directory search returning total count and current page slice."""
    return search_service.search_institutions_paged(
        db=db,
        query=search_query.query,
        state_id=search_query.state_id,
        district_id=search_query.district_id,
        type_id=search_query.type_id,
        state_name=search_query.state_name,
        district_name=search_query.district_name,
        city=search_query.city,
        type_name=search_query.type_name,
        category=search_query.category,
        affiliating_university=search_query.affiliating_university,
        course=search_query.course,
        program_level=search_query.program_level,
        management_type=search_query.management_type,
        has_programs=search_query.has_programs,
        verification_status=search_query.verification_status,
        sort=search_query.sort,
        skip=skip,
        limit=limit,
    )


@router.post("/matching-ids")
def get_matching_institution_ids(
    search_query: InstitutionSearchQuery,
    limit: int = Query(5000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    """Lightweight endpoint returning matching institution IDs & names for bulk multi-select."""
    return search_service.search_institution_ids(
        db=db,
        query=search_query.query,
        state_id=search_query.state_id,
        district_id=search_query.district_id,
        type_id=search_query.type_id,
        state_name=search_query.state_name,
        district_name=search_query.district_name,
        city=search_query.city,
        type_name=search_query.type_name,
        category=search_query.category,
        affiliating_university=search_query.affiliating_university,
        course=search_query.course,
        program_level=search_query.program_level,
        management_type=search_query.management_type,
        has_programs=search_query.has_programs,
        verification_status=search_query.verification_status,
        limit=limit,
    )


@router.get("/filters")
def get_search_filters(db: Session = Depends(get_db)):
    """Unique states/UTs, districts, and institution types (with counts) for search filters."""
    return search_service.get_filter_options(db)


@router.get("/sources-status")
def get_sources_status(db: Session = Depends(get_db)):
    """Authoritative data source metadata and live coverage stats."""
    return india_directory_service.get_directory_sources_status(db)


@router.get("/audit-logs")
def get_institution_audit_logs(
    institution_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    """Admin-only audit history of institution management actions."""
    return audit_service.list_audit_logs(
        db,
        entity_type="institution",
        entity_id=institution_id,
        skip=skip,
        limit=limit,
    )


@router.post("/sync-official")
def sync_official_india_data(
    fetch_remote: bool = Query(False),
    geography_only: bool = Query(False),
    include_itis: bool = Query(False),
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    """Synchronize official LGD Indian States/UTs, Districts, Institution Types, AISHE & NCVT ITI records."""
    if geography_only:
        return {"geography": india_directory_service.sync_geography_and_types(db)}
    res = india_directory_service.sync_institutions_from_aishe(db, fetch_remote=fetch_remote)
    if include_itis:
        iti_res = india_directory_service.sync_ncvt_itis(db, fetch_remote=True)
        res["ncvt_itis"] = iti_res
        res["total_institutions"] = iti_res["total_institutions"]
    audit_service.record_audit_log(
        db,
        entity_type="institution",
        action="SYNC_OFFICIAL",
        user=current_user,
        details={"fetch_remote": fetch_remote, "include_itis": include_itis},
    )
    return res


@router.get("/{id}/dependencies")
def get_institution_dependencies(
    id: int,
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    """Inspect linked programs, courses, branches, years, syllabi, and events before deleting."""
    deps = institution_crud.get_institution_dependencies(db, id)
    if not deps:
        raise HTTPException(status_code=404, detail="Institution not found")
    return deps


@router.get("/{id}", response_model=Dict[str, Any])
def get_institution_detail(id: int, db: Session = Depends(get_db)):
    tree = institution_service.get_institution_full_tree(db, id)
    if not tree:
        raise HTTPException(status_code=404, detail="Institution not found")
    return tree


@router.post("", response_model=InstitutionResponse, status_code=status.HTTP_201_CREATED)
def create_institution(
    inst_in: InstitutionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    inst = institution_crud.create_institution(db, inst_in)
    sync_catalog(db)  # link its city and courses straight away
    audit_service.record_audit_log(
        db,
        entity_type="institution",
        entity_id=inst.id,
        entity_name=inst.name,
        action="CREATE",
        user=current_user,
        details={
            "district_id": inst.district_id,
            "institution_type_id": inst.institution_type_id,
            "verification_status": inst.verification_status,
            "mapped_courses_count": len(inst_in.mapped_courses or []),
        },
    )
    return inst


@router.put("/{id}", response_model=InstitutionResponse)
def update_institution(
    id: int,
    inst_in: InstitutionUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    updated_fields = sorted(inst_in.model_dump(exclude_unset=True).keys())
    inst = institution_crud.update_institution(db, id, inst_in)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found")
    sync_catalog(db)
    audit_service.record_audit_log(
        db,
        entity_type="institution",
        entity_id=inst.id,
        entity_name=inst.name,
        action="UPDATE",
        user=current_user,
        details={"updated_fields": updated_fields},
    )
    return inst


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_institution(
    id: int,
    db: Session = Depends(get_db),
    current_user=Depends(ADMIN_ONLY),
):
    deps = institution_crud.get_institution_dependencies(db, id)
    if not deps:
        raise HTTPException(status_code=404, detail="Institution not found")
    success = institution_crud.delete_institution(db, id)
    if not success:
        raise HTTPException(status_code=404, detail="Institution not found")
    audit_service.record_audit_log(
        db,
        entity_type="institution",
        entity_id=id,
        entity_name=deps["institution_name"],
        action="DELETE",
        user=current_user,
        details={"cascade_removed": deps},
    )
    return None
