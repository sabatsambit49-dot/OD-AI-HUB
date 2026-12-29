"""Official AICTE 2026-27 live & 2025-26 verified institutional course/intake synchronization."""
import json
import logging
import re
import ssl
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.institution_type import InstitutionType
from app.models.state import State
from app.services.india_directory_service import (
    CROSS_STATE_DISTRICT_ALIASES,
    ITI_DISTRICT_ALIASES,
    STATE_ALIASES,
    clean_district_token,
    normalize_optional_text,
)

logger = logging.getLogger("edutrack.aicte_sync")

AICTE_INSTITUTES_URL = "https://facilities.aicte-india.org/dashboard/pages/php/approvedinstituteserver.php"
AICTE_COURSES_URL = "https://facilities.aicte-india.org/dashboard/pages/php/approvedcourse.php"
AICTE_PORTAL_SOURCE_URL = "https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php#!/approved"
AICTE_2025_26_SNAPSHOT_URL = "https://raw.githubusercontent.com/anburocky3/indian-colleges-data/main/data/institutions-with-programmes.json"

AICTE_STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh",
    "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
    "Dadra and Nagar Haveli", "Daman and Diu", "Delhi", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand",
    "Karnataka", "Kerala", "Ladakh", "Lakshadweep",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan",
    "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
]

AICTE_EXTRA_STATE_MAP = {
    "dadra and nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
}


def _ssl_ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _norm_name(name: Optional[str]) -> str:
    if not name:
        return ""
    s = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    return re.sub(r"\s+", " ", s).strip()


def normalize_program_level(raw_level: Optional[str], course_name: Optional[str] = None) -> str:
    lvl = (raw_level or "").strip().upper()
    cname = (course_name or "").strip().upper()
    if any(k in lvl for k in ("FELLOW", "DOCTORAL", "PH.D", "PHD")):
        return "Doctoral"
    if "INTEGRATED" in lvl or "DUAL" in lvl:
        return "Integrated / Dual Degree"
    if "POST DIPLOMA" in lvl or "POST GRADUATE DIPLOMA" in lvl or lvl.startswith("DIPLOMA") or "DIPLOMA" in lvl:
        return "Diploma"
    if "POST GRADUATE" in lvl or lvl == "PG":
        return "PG"
    if "UNDER GRADUATE" in lvl or lvl == "UG" or "B. VOC" in lvl or "VOCATION" in lvl:
        return "UG"
    if any(k in cname for k in ("PH.D", "PHD", "FELLOW")):
        return "Doctoral"
    if any(k in cname for k in ("MBA", "MCA", "M.TECH", "M.E", "M.PHARM", "M.ARCH", "M.SC", "M.COM", "PGDM")):
        return "PG"
    if "DIPLOMA" in cname:
        return "Diploma"
    return raw_level.strip().title() if raw_level and raw_level.strip() else "Other"


def _parse_int_or_none(val: Any) -> Optional[int]:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("null", "none", "na", "n/a", "-"):
        return None
    try:
        n = int(float(s))
        return n if n >= 0 else None
    except (ValueError, TypeError):
        return None


def _build_geo_lookups(db: Session):
    states_by_key = {s.name.strip().lower(): s for s in db.query(State).all()}
    districts_by_key = {(d.state_id, d.name.strip().lower()): d for d in db.query(District).all()}
    types_by_key = {t.name.strip().lower(): t for t in db.query(InstitutionType).all()}
    return states_by_key, districts_by_key, types_by_key


def _resolve_state_and_district(
    raw_state: Optional[str],
    raw_district: Optional[str],
    states_by_key: Dict[str, State],
    districts_by_key: Dict[tuple, District],
) -> Tuple[Optional[State], Optional[District]]:
    if not raw_state:
        return None, None
    s_clean = clean_district_token(raw_state)
    s_lower = s_clean.lower()
    canon_state = AICTE_EXTRA_STATE_MAP.get(s_lower) or STATE_ALIASES.get(s_lower) or s_clean
    state_row = states_by_key.get(canon_state.lower())
    if not state_row:
        return None, None

    if not raw_district:
        return state_row, None
    d_clean = clean_district_token(raw_district)
    d_lower = d_clean.lower()
    state_key = state_row.name.strip().lower()

    cross = CROSS_STATE_DISTRICT_ALIASES.get((state_key, d_lower))
    if cross:
        target_state = states_by_key.get(cross[0].lower())
        if target_state:
            target_dist = districts_by_key.get((target_state.id, cross[1].lower()))
            if target_dist:
                return target_state, target_dist

    mapped = ITI_DISTRICT_ALIASES.get((state_key, d_lower))
    dist_row = (
        districts_by_key.get((state_row.id, mapped.lower()))
        if mapped
        else districts_by_key.get((state_row.id, d_lower))
    )
    if not dist_row:
        # Handle slight punctuation/space variance (e.g. "BENGALURU RURAL" vs "Bengaluru Rural")
        for (sid, dkey), dobj in districts_by_key.items():
            if sid == state_row.id and _norm_name(dkey) == _norm_name(d_lower):
                dist_row = dobj
                break
    return state_row, dist_row


def _build_institution_matcher(db: Session):
    by_aicte_id: Dict[str, Institution] = {}
    by_perm_id: Dict[str, Institution] = {}
    by_dist_exact: Dict[Tuple[int, str], Institution] = {}
    by_dist_norm: Dict[Tuple[int, str], Institution] = {}
    by_state_norm: Dict[Tuple[int, str], Institution] = {}

    # Load minimal district -> state_id map
    dist_to_state = {d.id: d.state_id for d in db.query(District.id, District.state_id).all()}

    for inst in db.query(Institution).all():
        if inst.aicte_id:
            by_aicte_id[inst.aicte_id.strip()] = inst
        if inst.aicte_permanent_id:
            by_perm_id[inst.aicte_permanent_id.strip()] = inst
        n_exact = inst.name.strip().lower()
        n_norm = _norm_name(inst.name)
        by_dist_exact.setdefault((inst.district_id, n_exact), inst)
        if n_norm:
            by_dist_norm.setdefault((inst.district_id, n_norm), inst)
            sid = dist_to_state.get(inst.district_id)
            if sid:
                by_state_norm.setdefault((sid, n_norm), inst)

    return {
        "by_aicte_id": by_aicte_id,
        "by_perm_id": by_perm_id,
        "by_dist_exact": by_dist_exact,
        "by_dist_norm": by_dist_norm,
        "by_state_norm": by_state_norm,
    }


def _match_or_create_institution(
    db: Session,
    matcher: Dict[str, dict],
    aicte_id: Optional[str],
    perm_id: Optional[str],
    name: str,
    address: Optional[str],
    state_row: State,
    dist_row: Optional[District],
    management: Optional[str],
    university: Optional[str],
    fallback_type_id: int,
    year_tag: str,
) -> Tuple[Institution, bool]:
    n_exact = name.strip().lower()
    n_norm = _norm_name(name)

    inst = None
    if aicte_id and aicte_id in matcher["by_aicte_id"]:
        inst = matcher["by_aicte_id"][aicte_id]
    elif perm_id and perm_id in matcher["by_perm_id"]:
        inst = matcher["by_perm_id"][perm_id]
    elif dist_row and (dist_row.id, n_exact) in matcher["by_dist_exact"]:
        inst = matcher["by_dist_exact"][(dist_row.id, n_exact)]
    elif dist_row and n_norm and (dist_row.id, n_norm) in matcher["by_dist_norm"]:
        inst = matcher["by_dist_norm"][(dist_row.id, n_norm)]
    elif n_norm and (state_row.id, n_norm) in matcher["by_state_norm"]:
        inst = matcher["by_state_norm"][(state_row.id, n_norm)]

    created = False
    if inst:
        if aicte_id and year_tag == "2026-27":
            inst.aicte_id = aicte_id
            matcher["by_aicte_id"][aicte_id] = inst
        elif aicte_id and not inst.aicte_id:
            inst.aicte_id = aicte_id
            matcher["by_aicte_id"][aicte_id] = inst
        if perm_id and not inst.aicte_permanent_id:
            inst.aicte_permanent_id = perm_id
            matcher["by_perm_id"][perm_id] = inst
        if address and not inst.address:
            inst.address = address[:500]
        if management and not inst.management_type:
            inst.management_type = management[:200]
        if university and not inst.affiliating_university:
            inst.affiliating_university = university[:300]
    else:
        if not dist_row:
            # Find any valid district in the state if district didn't resolve cleanly
            dist_row = db.query(District).filter(District.state_id == state_row.id).order_by(District.id.asc()).first()
        inst = Institution(
            name=name.strip(),
            address=address[:500] if address else None,
            district_id=dist_row.id,
            institution_type_id=fallback_type_id,
            aicte_id=aicte_id,
            aicte_permanent_id=perm_id,
            affiliating_university=university[:300] if university else None,
            management_type=management[:200] if management else None,
            data_source=f"AICTE Approved Institutions ({year_tag})",
        )
        db.add(inst)
        db.flush()
        created = True
        if aicte_id:
            matcher["by_aicte_id"][aicte_id] = inst
        if perm_id:
            matcher["by_perm_id"][perm_id] = inst
        matcher["by_dist_exact"][(inst.district_id, n_exact)] = inst
        if n_norm:
            matcher["by_dist_norm"][(inst.district_id, n_norm)] = inst
            matcher["by_state_norm"][(state_row.id, n_norm)] = inst

    return inst, created


def _fetch_aicte_state_2026_27(state_name: str) -> Tuple[str, List[list]]:
    params = urllib.parse.urlencode({
        "method": "fetchdata",
        "year": "2026-2027",
        "program": 1,
        "level": 1,
        "institutiontype": 1,
        "Women": 1,
        "Minority": 1,
        "course": 1,
        "state": state_name,
    }, quote_via=urllib.parse.quote)
    url = f"{AICTE_INSTITUTES_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20, context=_ssl_ctx()) as r:
        raw = r.read().decode("utf-8").strip()
        if not raw or raw == "null":
            return state_name, []
        data = json.loads(raw)
        return state_name, data if isinstance(data, list) else []


def sync_live_aicte_institutes_2026_27(db: Session) -> Dict[str, Any]:
    """Fetch live AICTE 2026-27 approved institutions across India and map their 2026-27 AICTE IDs."""
    states_by_key, districts_by_key, types_by_key = _build_geo_lookups(db)
    matcher = _build_institution_matcher(db)
    tech_type = (
        types_by_key.get("technical/polytechnic")
        or types_by_key.get("affiliated college")
        or next(iter(types_by_key.values()))
    )

    all_rows: List[Tuple[str, list]] = []
    errors = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(_fetch_aicte_state_2026_27, st): st for st in AICTE_STATES}
        for fut in as_completed(futs):
            st_name = futs[fut]
            try:
                s_res, rows = fut.result()
                for r in rows:
                    all_rows.append((s_res, r))
            except Exception as exc:
                errors.append(f"{st_name}: {exc}")

    matched = 0
    created = 0
    skipped = 0
    for s_name, r in all_rows:
        if not isinstance(r, list) or len(r) < 5:
            skipped += 1
            continue
        aicte_id = normalize_optional_text(r[0])
        name = normalize_optional_text(r[1])
        address = normalize_optional_text(r[2])
        raw_dist = normalize_optional_text(r[3])
        mgmt = normalize_optional_text(r[4])
        perm_id = normalize_optional_text(r[7]) if len(r) > 7 else None
        if not name or not aicte_id:
            skipped += 1
            continue
        state_row, dist_row = _resolve_state_and_district(s_name, raw_dist, states_by_key, districts_by_key)
        if not state_row:
            skipped += 1
            continue
        _, was_created = _match_or_create_institution(
            db=db,
            matcher=matcher,
            aicte_id=aicte_id,
            perm_id=perm_id,
            name=name,
            address=address,
            state_row=state_row,
            dist_row=dist_row,
            management=mgmt,
            university=None,
            fallback_type_id=tech_type.id,
            year_tag="2026-27",
        )
        if was_created:
            created += 1
        else:
            matched += 1

    db.commit()
    return {
        "academic_year": "2026-27",
        "fetched_rows": len(all_rows),
        "matched_existing": matched,
        "created_new": created,
        "skipped": skipped,
        "errors": errors,
    }


def ingest_aicte_programmes_snapshot(db: Session, json_path: Optional[str] = None) -> Dict[str, Any]:
    """Ingest verified AICTE programmes dataset (academic year 2025-26) with zero duplicate courses."""
    if json_path:
        with open(json_path, "r", encoding="utf-8") as f:
            records = json.load(f)
    else:
        req = urllib.request.Request(AICTE_2025_26_SNAPSHOT_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=45) as r:
            records = json.loads(r.read().decode("utf-8"))

    states_by_key, districts_by_key, types_by_key = _build_geo_lookups(db)
    matcher = _build_institution_matcher(db)
    tech_type = (
        types_by_key.get("technical/polytechnic")
        or types_by_key.get("affiliated college")
        or next(iter(types_by_key.values()))
    )

    existing_program_keys = {
        (
            r[0],
            r[1],
            (r[2] or "").strip().lower(),
            (r[3] or "").strip().lower(),
            (r[4] or "").strip().lower(),
            (r[5] or "").strip().lower(),
        )
        for r in db.query(
            InstitutionProgram.institution_id,
            InstitutionProgram.academic_year,
            InstitutionProgram.course_name,
            InstitutionProgram.program_level,
            InstitutionProgram.stream,
            InstitutionProgram.shift,
        ).all()
    }

    now = datetime.utcnow()
    inst_matched = 0
    inst_created = 0
    progs_inserted = 0
    progs_skipped = 0
    batch: List[Dict[str, Any]] = []

    for rec in records:
        name = normalize_optional_text(rec.get("institute_name"))
        raw_state = normalize_optional_text(rec.get("state"))
        raw_dist = normalize_optional_text(rec.get("district"))
        aicte_id = normalize_optional_text(rec.get("aicte_id"))
        perm_id = normalize_optional_text(rec.get("other_id"))
        address = normalize_optional_text(rec.get("address"))
        mgmt = normalize_optional_text(rec.get("institution_type"))
        university = normalize_optional_text(rec.get("university"))
        programmes = rec.get("programmes") or []
        if not name or not raw_state or not programmes:
            continue

        state_row, dist_row = _resolve_state_and_district(raw_state, raw_dist, states_by_key, districts_by_key)
        if not state_row:
            continue

        inst, was_created = _match_or_create_institution(
            db=db,
            matcher=matcher,
            aicte_id=aicte_id,
            perm_id=perm_id,
            name=name,
            address=address,
            state_row=state_row,
            dist_row=dist_row,
            management=mgmt,
            university=university,
            fallback_type_id=tech_type.id,
            year_tag="2025-26",
        )
        if was_created:
            inst_created += 1
        else:
            inst_matched += 1

        for p in programmes:
            cname = normalize_optional_text(p.get("course"))
            if not cname:
                continue
            raw_lvl = normalize_optional_text(p.get("level"))
            norm_lvl = normalize_program_level(raw_lvl, cname)
            stream = normalize_optional_text(p.get("programme")) or "General"
            shift = normalize_optional_text(p.get("shift")) or "1st Shift"
            study_mode = normalize_optional_text(p.get("availability")) or "FULL TIME"
            intake = _parse_int_or_none(p.get("intake"))
            enrolled = _parse_int_or_none(p.get("enrollment"))
            placed = _parse_int_or_none(p.get("placement"))

            dup_key = (inst.id, "2025-26", cname.lower(), norm_lvl.lower(), stream.lower(), shift.lower())
            if dup_key in existing_program_keys:
                progs_skipped += 1
                continue
            existing_program_keys.add(dup_key)

            batch.append({
                "institution_id": inst.id,
                "course_name": cname,
                "program_level": norm_lvl,
                "raw_level": raw_lvl,
                "stream": stream,
                "shift": shift,
                "study_mode": study_mode,
                "academic_year": "2025-26",
                "approved_intake": intake,
                "enrolled_students": enrolled,
                "placement_count": placed,
                "data_source": "AICTE Approved Courses Portal (2025-26)",
                "source_url": AICTE_PORTAL_SOURCE_URL,
                "fetched_at": now,
            })
            progs_inserted += 1

            if len(batch) >= 5000:
                db.bulk_insert_mappings(InstitutionProgram, batch)
                db.commit()
                batch.clear()

    if batch:
        db.bulk_insert_mappings(InstitutionProgram, batch)
        db.commit()

    db.commit()
    return {
        "academic_year": "2025-26",
        "institutions_matched": inst_matched,
        "institutions_created": inst_created,
        "programs_inserted": progs_inserted,
        "programs_skipped": progs_skipped,
    }


def _fetch_live_courses_for_aicte_id(aicte_id: str, year_param: str = "2026-2027") -> List[list]:
    url = (
        f"{AICTE_COURSES_URL}?method=fetchdata"
        f"&aicteid={urllib.parse.quote(aicte_id)}"
        f"&course=/1/&year=/{year_param}/"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10, context=_ssl_ctx()) as r:
        raw = r.read().decode("utf-8").strip()
        if not raw or raw == "null":
            return []
        data = json.loads(raw)
        return data if isinstance(data, list) else []


def sync_live_aicte_courses_for_institutions(
    db: Session,
    institution_ids: List[int],
    force: bool = False,
    max_batch: int = 20,
    max_workers: int = 6,
    fallback_to_2025_26: bool = False,
) -> Dict[str, Any]:
    """Fetch live 2026-27 approved courses from AICTE for selected institutions that have an AICTE ID."""
    if not institution_ids:
        return {"synced_institutions": 0, "programs_inserted": 0, "errors": 0}

    # Cap per-call live external fetch batch cleanly so Analytics Hub stays responsive
    target_ids = list(dict.fromkeys(int(i) for i in institution_ids if i))[:max_batch]

    insts = (
        db.query(Institution)
        .filter(Institution.id.in_(target_ids), Institution.aicte_id.isnot(None))
        .all()
    )
    if not insts:
        return {"synced_institutions": 0, "programs_inserted": 0, "errors": 0}

    if not force:
        already_2026 = {
            r[0]
            for r in db.query(InstitutionProgram.institution_id)
            .filter(
                InstitutionProgram.institution_id.in_([i.id for i in insts]),
                InstitutionProgram.academic_year == "2026-27",
            )
            .distinct()
            .all()
        }
        to_fetch = [i for i in insts if i.id not in already_2026]
    else:
        to_fetch = insts

    if not to_fetch:
        return {"synced_institutions": 0, "programs_inserted": 0, "errors": 0}

    existing_keys = {
        (
            r[0],
            r[1],
            (r[2] or "").strip().lower(),
            (r[3] or "").strip().lower(),
            (r[4] or "").strip().lower(),
            (r[5] or "").strip().lower(),
        )
        for r in db.query(
            InstitutionProgram.institution_id,
            InstitutionProgram.academic_year,
            InstitutionProgram.course_name,
            InstitutionProgram.program_level,
            InstitutionProgram.stream,
            InstitutionProgram.shift,
        )
        .filter(InstitutionProgram.institution_id.in_([i.id for i in to_fetch]))
        .all()
    }

    def _fetch_best(aicte_id: str) -> Tuple[str, str, List[list]]:
        rows = _fetch_live_courses_for_aicte_id(aicte_id, "2026-2027")
        if rows:
            return "2026-27", "AICTE Live Portal (2026-27)", rows
        if fallback_to_2025_26:
            rows_old = _fetch_live_courses_for_aicte_id(aicte_id, "2025-2026")
            if rows_old:
                return "2025-26", "AICTE Live Portal (2025-26)", rows_old
        return "2026-27", "AICTE Live Portal (2026-27)", []

    fetched_map: Dict[int, Tuple[str, str, List[list]]] = {}
    errors = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_fetch_best, inst.aicte_id): inst for inst in to_fetch}
        for fut in as_completed(futs):
            inst = futs[fut]
            try:
                ay, src_label, rows = fut.result()
                if rows:
                    fetched_map[inst.id] = (ay, src_label, rows)
            except Exception as exc:
                errors += 1
                logger.debug("Live AICTE course fetch failed for inst=%s (%s): %s", inst.id, inst.aicte_id, exc)

    now = datetime.utcnow()
    inserted = 0
    synced_insts = 0
    inst_by_id = {i.id: i for i in to_fetch}
    batch: List[Dict[str, Any]] = []

    for iid, (ay_label, src_label, rows) in fetched_map.items():
        inst = inst_by_id[iid]
        synced_insts += 1
        for row in rows:
            if not isinstance(row, list) or len(row) < 11:
                continue
            stream = normalize_optional_text(row[3]) or "General"
            university = normalize_optional_text(row[4])
            raw_lvl = normalize_optional_text(row[5])
            cname = normalize_optional_text(row[6])
            shift = normalize_optional_text(row[8]) or "1st Shift"
            study_mode = normalize_optional_text(row[9]) or "FULL TIME"
            intake = _parse_int_or_none(row[10])
            enrolled = _parse_int_or_none(row[11]) if len(row) > 11 else None
            placed = _parse_int_or_none(row[12]) if len(row) > 12 else None

            if not cname:
                continue
            if university and not inst.affiliating_university:
                inst.affiliating_university = university[:300]

            norm_lvl = normalize_program_level(raw_lvl, cname)
            dup_key = (iid, ay_label, cname.lower(), norm_lvl.lower(), stream.lower(), shift.lower())
            if dup_key in existing_keys:
                continue
            existing_keys.add(dup_key)

            batch.append({
                "institution_id": iid,
                "course_name": cname,
                "program_level": norm_lvl,
                "raw_level": raw_lvl,
                "stream": stream,
                "shift": shift,
                "study_mode": study_mode,
                "academic_year": ay_label,
                "approved_intake": intake,
                "enrolled_students": enrolled,
                "placement_count": placed,
                "data_source": src_label,
                "source_url": AICTE_PORTAL_SOURCE_URL,
                "fetched_at": now,
            })
            inserted += 1

    if batch:
        db.bulk_insert_mappings(InstitutionProgram, batch)
    db.commit()
    return {
        "synced_institutions": synced_insts,
        "programs_inserted": inserted,
        "errors": errors,
    }


def repair_misplaced_aicte_and_new_districts(db: Session, json_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Re-resolve every AICTE institution to its true LGD district (fixing fallback placements like
    Bagalkote/Adilabad/Ahilyanagar caused by legacy spelling variants), merge duplicates cleanly,
    and assign institutions whose addresses lie in newly carved LGD districts.
    """
    states_by_key, districts_by_key, _ = _build_geo_lookups(db)
    by_aicte: Dict[str, Institution] = {}
    by_perm: Dict[str, Institution] = {}
    non_aicte_by_dist_norm: Dict[Tuple[int, str], Institution] = {}

    for inst in db.query(Institution).all():
        if inst.aicte_id:
            by_aicte[inst.aicte_id.strip()] = inst
        if inst.aicte_permanent_id:
            by_perm[inst.aicte_permanent_id.strip()] = inst
        nk = _norm_name(inst.name)
        if nk:
            non_aicte_by_dist_norm.setdefault((inst.district_id, nk), inst)

    # Collect authoritative (aicte_id/perm_id -> target district_id) from 2025-26 snapshot + live 2026-27
    desired_dist: Dict[int, int] = {}

    if json_path:
        with open(json_path, "r", encoding="utf-8") as f:
            snap = json.load(f)
    else:
        with urllib.request.urlopen(AICTE_2025_26_SNAPSHOT_URL, timeout=60, context=_ssl_ctx()) as r:
            snap = json.loads(r.read().decode("utf-8"))
    for rec in snap:
        aid = normalize_optional_text(rec.get("aicteId"))
        inst = by_aicte.get(aid) if aid else None
        if not inst:
            continue
        if (inst.data_source or "").startswith("AICTE"):
            _, dist_row = _resolve_state_and_district(rec.get("state"), rec.get("district"), states_by_key, districts_by_key)
            if dist_row and dist_row.id != inst.district_id:
                desired_dist[inst.id] = dist_row.id

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(_fetch_aicte_state_2026_27, st) for st in AICTE_STATES]
        for fut in as_completed(futs):
            try:
                s_res, rows = fut.result()
            except Exception:
                continue
            for r in rows:
                if not isinstance(r, list) or len(r) < 5:
                    continue
                aid = normalize_optional_text(r[0])
                pid = normalize_optional_text(r[7]) if len(r) > 7 else None
                raw_dist = normalize_optional_text(r[3])
                inst = (by_aicte.get(aid) if aid else None) or (by_perm.get(pid) if pid else None)
                if not inst:
                    continue
                if (inst.data_source or "").startswith("AICTE"):
                    _, dist_row = _resolve_state_and_district(s_res, raw_dist, states_by_key, districts_by_key)
                    if dist_row and dist_row.id != inst.district_id:
                        desired_dist[inst.id] = dist_row.id

    moved = 0
    merged = 0
    for iid, target_did in desired_dist.items():
        inst = db.query(Institution).filter(Institution.id == iid).first()
        if not inst or inst.district_id == target_did:
            continue
        nk = _norm_name(inst.name)
        dup_target = non_aicte_by_dist_norm.get((target_did, nk))
        if dup_target and dup_target.id != inst.id:
            # Merge AICTE metadata & programs into existing true-district institution
            if inst.aicte_id and not dup_target.aicte_id:
                dup_target.aicte_id = inst.aicte_id
            if inst.aicte_permanent_id and not dup_target.aicte_permanent_id:
                dup_target.aicte_permanent_id = inst.aicte_permanent_id
            if inst.affiliating_university and not dup_target.affiliating_university:
                dup_target.affiliating_university = inst.affiliating_university
            db.query(InstitutionProgram).filter(InstitutionProgram.institution_id == inst.id).update(
                {"institution_id": dup_target.id}, synchronize_session=False
            )
            db.query(Course).filter(Course.institution_id == inst.id).update(
                {"institution_id": dup_target.id}, synchronize_session=False
            )
            db.delete(inst)
            merged += 1
        else:
            inst.district_id = target_did
            if nk:
                non_aicte_by_dist_norm[(target_did, nk)] = inst
            moved += 1

    # Relocate unambiguous institutions in newly carved districts currently empty
    new_dist_rules = [
        ("Arunachal Pradesh", "Itanagar Capital Complex", ("itanagar", "naharlagun", "nirjuli")),
        ("Assam", "Tamulpur", ("tamulpur",)),
        ("Nagaland", "Shamator", ("shamator",)),
        ("Madhya Pradesh", "Maihar", ("maihar", "amarpatan")),
    ]
    new_dist_moved = 0
    for st_name, d_name, kws in new_dist_rules:
        st_row = states_by_key.get(st_name.lower())
        if not st_row:
            continue
        target_d = districts_by_key.get((st_row.id, d_name.lower()))
        if not target_d:
            continue
        state_insts = (
            db.query(Institution)
            .join(District, Institution.district_id == District.id)
            .filter(District.state_id == st_row.id, Institution.district_id != target_d.id)
            .all()
        )
        for inst in state_insts:
            blob = f"{inst.name or ''} {inst.address or ''}".lower()
            if any(re.search(rf"\b{re.escape(kw)}\b", blob) for kw in kws):
                inst.district_id = target_d.id
                new_dist_moved += 1

    db.commit()
    return {
        "aicte_moved_to_true_district": moved,
        "aicte_merged_duplicates": merged,
        "newly_carved_district_relocated": new_dist_moved,
    }
