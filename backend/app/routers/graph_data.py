import csv
import io
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.graph import (
    GraphDataResponse,
    InstitutionStatsResponse,
    AggregateInstitutionsStatsRequest,
    MultiInstitutionStatsResponse,
)
from app.services import graph_data_service
from app.utils.security_helpers import sanitize_csv_cell

from app.utils.auth_utils import require_role
from app.services import aicte_sync_service

router = APIRouter(prefix="/graph-data", tags=["Graph Data Visualization"])


@router.get("/institution/{id}", response_model=InstitutionStatsResponse)
def get_institution_stats(id: int, db: Session = Depends(get_db)):
    return graph_data_service.get_institution_graph_stats(db, id)


@router.post("/institutions/aggregate", response_model=MultiInstitutionStatsResponse)
def get_multi_institution_stats(
    payload: AggregateInstitutionsStatsRequest,
    db: Session = Depends(get_db),
):
    return graph_data_service.get_multi_institution_graph_stats(
        db,
        payload.institution_ids,
        academic_year=payload.academic_year,
        program_level=payload.program_level,
        stream=payload.stream,
        sync_live=payload.sync_live,
    )


@router.post("/institutions/sync-2026-27")
def sync_institutions_2026_27(
    payload: AggregateInstitutionsStatsRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_role(["admin", "editor"])),
):
    """Explicitly refresh live AICTE 2026-27 course and intake data for selected institutions."""
    return aicte_sync_service.sync_live_aicte_courses_for_institutions(
        db,
        payload.institution_ids,
        force=True,
    )


@router.get("/branch/{id}", response_model=GraphDataResponse)
def get_branch_graph(id: int, db: Session = Depends(get_db)):
    return graph_data_service.get_branch_graph_data(db, id)


@router.post("/export")
def export_graph_data(payload: Dict[str, Any]):
    years = payload.get("years", [])
    datasets = payload.get("datasets", [])

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Year"] + [sanitize_csv_cell(d.get("label", "Value")) for d in datasets])

    for idx, year in enumerate(years):
        row = [sanitize_csv_cell(year)]
        for d in datasets:
            data_arr = d.get("data", [])
            val = data_arr[idx] if idx < len(data_arr) else 0
            row.append(sanitize_csv_cell(val))
        writer.writerow(row)

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=graph_export.csv"},
    )
