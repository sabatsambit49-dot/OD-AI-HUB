"""Add the all-India college list (and each college's courses) to the database.

Usage (from the backend/ folder, with the same DATABASE_URL as the running server):
    python import_colleges.py                 # reads ../database/all_india_collage_details.csv
    python import_colleges.py other.csv

Only adds: existing colleges are never changed or removed, and running it twice adds nothing new.
Back up the database first.
"""
import csv
import re
import sys
from pathlib import Path

from sqlalchemy import func, insert, select

import app.models  # noqa: F401  (register all models)
from app.crud.unique import norm
from app.database.base import Base
from app.database.migrate import ensure_schema
from app.database.session import engine
from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_type import InstitutionType
from app.models.state import State

DATA_DIR = Path(__file__).resolve().parent.parent / "database"
COURSE_COLUMN = "Courses & Programs Offered"
TYPE_NAMES = {
    "Affiliated College": "College",
    "Constituent / University College": "College",
    "ITI / Vocational Training Institute (NCVT)": "ITI",
}
KEEP_UPPER = {"ITC", "ITI", "IIT", "NIT", "IIM", "IIAS", "IET", "NSB", "OM", "BBS", "GNM", "ANM", "EBM", "MR", "VV",
              "MBA", "MCA", "BBA", "BCA", "MBBS", "BDS", "LLB", "LLM", "PG", "UG", "II", "III", "IV"}
BATCH = 5000


def slug(name):
    """Spelling-tolerant form of a college name."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").casefold())


def tidy(name):
    """Single spaces, and normal capitals instead of ALL CAPITALS."""
    name = " ".join(str(name or "").split())
    if name != name.upper():
        return name
    out = re.sub(r"[A-Z]+(?:'S)?", lambda m: m[0] if m[0] in KEEP_UPPER or len(m[0]) == 1 else m[0].capitalize(), name)
    return re.sub(r"(?<!^)\b(And|Of|For|In)\b", lambda m: m[0].lower(), out)


def tidy_address(address):
    """Drop repeated parts: 'Road, Town, Road, Town' -> 'Road, Town'."""
    parts, seen = [], set()
    for part in str(address or "").split(","):
        part = " ".join(part.split())
        if part and part.casefold() not in seen:
            seen.add(part.casefold())
            parts.append(part)
    return ", ".join(parts) or None


def course_names(text):
    """'MBA (PG, 2026-27) | MBA (PG, 2025-26) | BCA (UG, 2026-27)' -> ['MBA', 'BCA']"""
    names = {}
    for item in str(text or "").split("|"):
        name = tidy(re.sub(r"\s*\([^()]*\b20\d\d-\d\d\)\s*$", "", item.strip()))
        if name:
            names.setdefault(norm(name), name)
    return list(names.values())


def import_colleges(conn, rows, aliases):
    stats = {"states": 0, "districts": 0, "types": 0, "colleges": 0, "courses": 0, "already_there": 0}

    states = {norm(n): i for i, n in conn.execute(select(State.id, State.name))}
    districts = {(s, norm(n)): i for i, s, n in conn.execute(select(District.id, District.state_id, District.name))}
    types = {norm(n): i for i, n in conn.execute(select(InstitutionType.id, InstitutionType.name))}

    def lookup(cache, key, table, values, counter):
        if key not in cache:
            cache[key] = conn.execute(insert(table).values(**values)).inserted_primary_key[0]
            stats[counter] += 1
        return cache[key]

    by_name, exact = {}, {}
    for i, district_id, type_id, name, address in conn.execute(select(
            Institution.id, Institution.district_id, Institution.institution_type_id,
            Institution.name, Institution.address)):
        by_name.setdefault((district_id, slug(name)), i)
        exact[(district_id, type_id, norm(name), norm(address))] = i
    before = dict(by_name)

    next_id = (conn.execute(select(func.max(Institution.id))).scalar() or 0) + 1
    have_courses = {(i, norm(n)) for i, n in conn.execute(
        select(Course.institution_id, Course.name).where(Course.institution_id.isnot(None)))}
    new_colleges, new_courses = [], []

    def flush():
        if new_colleges:
            conn.execute(insert(Institution), new_colleges)
            new_colleges.clear()
        if new_courses:
            conn.execute(insert(Course), new_courses)
            new_courses.clear()

    for row in rows:
        raw = " ".join((row.get("Institution Name") or "").split())
        state = " ".join((row.get("State / UT") or "").split())
        if not raw or not state:
            continue
        district = tidy(row.get("District")) or "Not stated"
        kind = (row.get("Institution Type") or "").strip() or "College"
        kind = TYPE_NAMES.get(kind, kind)
        state_id = lookup(states, norm(state), State, {"name": state}, "states")
        district_id = lookup(districts, (state_id, norm(district)), District,
                             {"name": district, "state_id": state_id}, "districts")
        type_id = lookup(types, norm(kind), InstitutionType, {"name": kind}, "types")

        name = tidy(raw)
        address = tidy_address(row.get("Address"))
        key = (district_id, type_id, norm(name), norm(address))
        college_id = (exact.get(key)
                      or before.get((district_id, slug(raw)))
                      or before.get((district_id, slug(raw.split(",")[0]))))
        if college_id is None and norm(district) == "ganjam" and raw in aliases:
            stats["already_there"] += 1
            continue
        if college_id is None:
            college_id, next_id = next_id, next_id + 1
            exact[key] = college_id
            new_colleges.append({"id": college_id, "name": name, "address": address,
                                 "district_id": district_id, "institution_type_id": type_id})
            stats["colleges"] += 1
        else:
            stats["already_there"] += 1

        for course in course_names(row.get(COURSE_COLUMN)):
            if (college_id, norm(course)) not in have_courses:
                have_courses.add((college_id, norm(course)))
                new_courses.append({"institution_id": college_id, "name": course, "title": course})
                stats["courses"] += 1
        if len(new_colleges) >= BATCH or len(new_courses) >= BATCH:
            flush()
    flush()
    return stats


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR / "all_india_collage_details.csv"
    alias_file = DATA_DIR / "college_aliases.txt"
    aliases = set()
    if alias_file.is_file():
        aliases = {line.strip() for line in alias_file.read_text(encoding="utf-8").splitlines()
                   if line.strip() and not line.startswith("#")}
    csv.field_size_limit(10 ** 7)
    Base.metadata.create_all(engine)
    ensure_schema(engine, Base.metadata)
    with path.open(encoding="utf-8-sig", newline="") as handle, engine.begin() as conn:
        stats = import_colleges(conn, csv.DictReader(handle), aliases)
    print("Added:", ", ".join(f"{v} {k}" for k, v in stats.items() if k != "already_there"))
    print("Already there:", stats["already_there"])


if __name__ == "__main__":
    main()
