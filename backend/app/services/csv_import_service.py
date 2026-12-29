"""Standard CSV import engine.

One *standard* CSV layout feeds every section of the console. Each row is a flat record
that may fill as many levels of the hierarchy as it has data for:

    State, District, Type, Institution, Address, Course, Description, Branch, Year,
    Total Seats, Enrolled Students, Syllabus Title, Syllabus Content

Pipeline for an upload:
  1. parse + map headers
  2. validate every row (pure, DB-aware but read-only, simulates earlier rows of the same file)
  3. save the valid rows (one commit per row) - invalid rows and rows that hit a DB error
     are collected
  4. the collected failed rows are written to  database/recycle_bin/<name>bin.csv  so they can
     be fixed and re-imported later (only the *remaining* rows, never the whole file)
"""
import csv
import io
import os
import re
from collections import Counter
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config import settings
from app.models.academic_year import AcademicYear
from app.models.branch import Branch
from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_program import InstitutionProgram
from app.models.institution_type import InstitutionType
from app.models.state import State
from app.models.syllabus_entry import SyllabusEntry

# --------------------------------------------------------------------------------------
# Standard format
# --------------------------------------------------------------------------------------
STANDARD_COLUMNS = [
    "State", "District", "Type", "Institution", "Address", "Course", "Description",
    "Branch", "Year", "Total Seats", "Enrolled Students", "Syllabus Title", "Syllabus Content",
]
FIELD_KEYS = [
    "state", "district", "type", "institution", "address", "course", "description",
    "branch", "year", "seats", "students", "syllabus_title", "syllabus_content",
]
KEY_TO_COLUMN = dict(zip(FIELD_KEYS, STANDARD_COLUMNS))

SAMPLE_ROWS = [
    ["Odisha", "", "", "", "", "", "", "", "", "", "", "", ""],
    ["Odisha", "Berhampur", "", "", "", "", "", "", "", "", "", "", ""],
    ["", "", "College", "", "", "", "", "", "", "", "", "", ""],
    ["Odisha", "Berhampur", "College", "Example College", "Main Road, Berhampur", "", "", "", "", "", "", "", ""],
    ["Odisha", "Berhampur", "College", "Example College", "", "BCA (Bachelor of Computer Applications)", "3 year program", "", "", "", "", "", ""],
    ["Odisha", "Berhampur", "College", "Example College", "", "BCA (Bachelor of Computer Applications)", "", "General", "", "", "", "", ""],
    ["Odisha", "Berhampur", "College", "Example College", "", "BCA (Bachelor of Computer Applications)", "", "General", "1st Year", "60", "55", "", ""],
    ["Odisha", "Berhampur", "College", "Example College", "", "BCA (Bachelor of Computer Applications)", "", "General", "1st Year", "", "", "Semester 1 Syllabus", "Programming in C, Mathematics"],
]

SECTIONS = ["states", "districts", "types", "institutions", "courses", "branches", "years", "syllabus"]

# Header spellings accepted by the importer (lower-cased, only letters/digits kept)
ALIASES = {
    "state": ["state", "statename", "province"],
    "district": ["district", "city", "districtname", "cityname", "town", "place", "location"],
    "type": ["type", "institutiontype", "typename"],
    "institution": ["institution", "institutionname", "college", "collegename", "nameofcollege",
                    "nameofinstitution", "institute", "university", "school", "collegelist"],
    "address": ["address", "fulladdress"],
    "course": ["course", "coursename", "program", "programme"],
    "description": ["description", "details", "coursedescription"],
    "branch": ["branch", "branchname", "specialization", "specialisation", "department"],
    "year": ["year", "yearlabel", "academicyear"],
    "seats": ["totalseats", "seats", "intake", "sanctionedintake", "capacity"],
    "students": ["enrolledstudents", "studentstrength", "enrolled", "students", "strength", "enrollment"],
    "syllabus_title": ["syllabustitle", "syllabusname", "title"],
    "syllabus_content": ["syllabuscontent", "content", "contenttext", "syllabus", "syllabusdetails"],
}
_ALIAS_TO_KEY = {a: k for k, aliases in ALIASES.items() for a in aliases}

EXTRA_FIELD_ALIASES = {
    "inst_city": ["town", "locality", "instcity"],
    "pin_code": ["pincode", "pin", "postalcode", "zipcode"],
    "phone": ["phone", "contact", "phonenumber", "mobile", "telephone"],
    "email": ["email", "emailaddress", "officialemail"],
    "website": ["website", "url", "web", "officialwebsite"],
    "affiliating_university": ["affiliatinguniversity", "affiliateduniversity", "university", "affiliatedto"],
    "program_level": ["programlevel", "courselevel", "level"],
    "stream": ["stream", "department", "discipline"],
    "duration": ["duration", "courseduration"],
    "academic_year": ["academicsession", "session", "academicyear202627"],
    "data_source": ["datasource", "source"],
    "verification_status": ["verificationstatus", "status"],
}
_EXTRA_ALIAS_TO_KEY = {a: k for k, aliases in EXTRA_FIELD_ALIASES.items() for a in aliases}

SECTION_TEMPLATES = {
    "states": (["State"], [["Odisha"], ["Karnataka"]]),
    "cities": (["State", "District"], [["Odisha", "Ganjam"], ["Odisha", "Khordha"]]),
    "districts": (["State", "District"], [["Odisha", "Ganjam"], ["Odisha", "Khordha"]]),
    "types": (["Type"], [["Affiliated College"], ["Technical/Polytechnic"]]),
    "institutions": (
        ["State", "District", "Type", "Institution", "Address", "Town", "Pin Code", "Website", "Phone", "Email", "Affiliating University", "Data Source", "Verification Status"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "Main Road, Berhampur", "Berhampur", "760001", "https://example.edu.in", "0680-2200000", "info@example.edu.in", "BPUT Odisha", "Official Institution Portal", "Verified"]],
    ),
    "programs": (
        ["State", "District", "Type", "Institution", "Course", "Program Level", "Stream", "Duration", "Academic Session", "Total Seats", "Enrolled Students", "Affiliating University", "Data Source", "Verification Status"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "B.Tech in Computer Science & Engineering", "UG", "Engineering & Technology", "4 Years", "2026-27", "120", "110", "BPUT Odisha", "AICTE / Institution Portal", "Verified"]],
    ),
    "courses": (
        ["State", "District", "Type", "Institution", "Course", "Description"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "B.Tech", "4 Year Undergraduate Engineering Degree"]],
    ),
    "branches": (
        ["State", "District", "Type", "Institution", "Course", "Branch"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "B.Tech", "Computer Science & Engineering (CSE)"]],
    ),
    "years": (
        ["State", "District", "Type", "Institution", "Course", "Branch", "Year", "Total Seats", "Enrolled Students"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "B.Tech", "Computer Science & Engineering (CSE)", "2026-27 (1st Year)", "120", "110"]],
    ),
    "syllabus": (
        ["State", "District", "Type", "Institution", "Course", "Branch", "Year", "Syllabus Title", "Syllabus Content"],
        [["Odisha", "Ganjam", "Technical/Polytechnic", "Example Institute of Technology", "B.Tech", "Computer Science & Engineering (CSE)", "2026-27 (1st Year)", "Semester 1 Syllabus", "Engineering Mathematics, C Programming, Digital Logic"]],
    ),
}

# Looser "contains" rules, used ONLY by the raw-data converter
FUZZY_RULES = [
    (("syllabus", "title"), "syllabus_title"),
    (("syllabus",), "syllabus_content"),
    (("college",), "institution"), (("institut",), "institution"), (("universit",), "institution"),
    (("district",), "district"), (("city",), "district"), (("town",), "district"),
    (("state",), "state"),
    (("address",), "address"),
    (("branch",), "branch"), (("special",), "branch"), (("department",), "branch"),
    (("course",), "course"), (("program",), "course"),
    (("year",), "year"),
    (("seat",), "seats"), (("intake",), "seats"),
    (("enrol",), "students"), (("student",), "students"), (("strength",), "students"),
    (("type",), "type"),
]

# What a raw file of each category primarily lists
CATEGORY_PRIMARY = {
    "states": "state", "cities": "district", "types": "type", "institutions": "institution",
    "courses": "course", "branches": "branch", "years": "year", "syllabus": "syllabus_title",
}

ERROR_LABELS = {
    "E_NO_DATA": "Row has no recognised data",
    "E_TOO_LONG": "Value longer than 250 characters",
    "E_NUMBER": "Seats / enrolled students is not a valid number",
    "E_PARENT": "A deeper level is filled but its parent level is missing",
    "E_MISSING": "Required value missing to create a new record",
    "E_DB": "Database rejected the row",
}


class ImportFileError(ValueError):
    """The whole file is unusable (empty, wrong format, no recognisable columns)."""


# --------------------------------------------------------------------------------------
# Parsing helpers
# --------------------------------------------------------------------------------------
def _norm(s) -> str:
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def _clean(v) -> str:
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""


def _l(v: str) -> str:
    return v.lower()


def decode_bytes(raw: bytes) -> str:
    # utf-8-sig strips the BOM Excel adds; cp1252 is Excel's "CSV (Comma delimited)" on Windows
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def parse_csv(raw: bytes) -> Tuple[List[str], List[Dict[str, str]]]:
    text = decode_bytes(raw)
    if not text.strip():
        raise ImportFileError("The CSV file is empty")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ImportFileError("The CSV file has no header row")
    headers = [h.strip() for h in reader.fieldnames if h is not None and h.strip()]
    rows = []
    for row in reader:
        clean = {k.strip(): (v or "") for k, v in row.items() if k is not None and isinstance(v, (str, type(None)))}
        rows.append(clean)
    return headers, rows


def map_headers_strict(headers: List[str]) -> Dict[str, str]:
    """raw header -> field key, using the standard spellings only."""
    mapping = {}
    used = set()
    for h in headers:
        key = _ALIAS_TO_KEY.get(_norm(h))
        if key and key not in used:
            mapping[h] = key
            used.add(key)
    return mapping


def map_headers_fuzzy(headers: List[str], category: Optional[str]) -> Dict[str, str]:
    mapping = map_headers_strict(headers)
    used = set(mapping.values())
    for h in headers:
        if h in mapping:
            continue
        n = _norm(h)
        for needles, key in FUZZY_RULES:
            if key not in used and all(nd in n for nd in needles):
                mapping[h] = key
                used.add(key)
                break
    primary = CATEGORY_PRIMARY.get(category or "")
    if primary and primary not in used:
        # a bare "Name" column (or the only column) holds the category's main value
        generic = [h for h in headers if h not in mapping and _norm(h) in ("name", "names", "list", "")]
        if not generic and len(headers) == 1 and headers[0] not in mapping:
            generic = [headers[0]]
        if generic:
            mapping[generic[0]] = primary
    return mapping


def normalise_row(raw_row: Dict[str, str], mapping: Dict[str, str], headers: Optional[List[str]] = None) -> Dict[str, str]:
    row = {k: "" for k in FIELD_KEYS}
    for header, key in mapping.items():
        value = _clean(raw_row.get(header, ""))
        if value and not row[key]:
            row[key] = value
    for h, val in raw_row.items():
        ekey = _EXTRA_ALIAS_TO_KEY.get(_norm(h))
        if ekey and _clean(val):
            row[ekey] = _clean(val)
    return row


# --------------------------------------------------------------------------------------
# Catalog: names already in the DB + names introduced earlier in the same file
# --------------------------------------------------------------------------------------
class Catalog:
    def __init__(self, db: Session):
        self.states = {_l(n).strip() for (n,) in db.query(State.name) if n}
        self.districts = set()          # (state, district)
        self.district_names = set()
        for dn, sn in db.query(District.name, State.name).join(State, District.state_id == State.id):
            if dn and sn:
                self.districts.add((_l(sn).strip(), _l(dn).strip()))
                self.district_names.add(_l(dn).strip())
        self.types = {_l(n).strip() for (n,) in db.query(InstitutionType.name) if n}
        self.institutions = {_l(n).strip() for (n,) in db.query(Institution.name) if n}
        self.courses = set()            # (inst, course)
        for cn, inn in db.query(Course.name, Institution.name).join(Institution, Course.institution_id == Institution.id):
            if cn and inn:
                self.courses.add((_l(inn).strip(), _l(cn).strip()))
        self.branches = set()           # (inst, course, branch)
        for bn, cn, inn in (db.query(Branch.name, Course.name, Institution.name)
                            .join(Course, Branch.course_id == Course.id)
                            .join(Institution, Course.institution_id == Institution.id)):
            if cn and inn and bn:
                self.branches.add((_l(inn).strip(), _l(cn).strip(), _l(bn).strip()))
        self.years = set()              # (inst, course, branch, year)
        for yn, bn, cn, inn in (db.query(AcademicYear.year_label, Branch.name, Course.name, Institution.name)
                                .join(Branch, AcademicYear.branch_id == Branch.id)
                                .join(Course, Branch.course_id == Course.id)
                                .join(Institution, Course.institution_id == Institution.id)):
            if cn and inn and bn and yn:
                self.years.add((_l(inn).strip(), _l(cn).strip(), _l(bn).strip(), _l(yn).strip()))
        self.syllabus = set()           # (inst, course, branch, year, title)
        for tn, yn, bn, cn, inn in (db.query(SyllabusEntry.title, AcademicYear.year_label, Branch.name, Course.name, Institution.name)
                                    .join(AcademicYear, SyllabusEntry.academic_year_id == AcademicYear.id)
                                    .join(Branch, AcademicYear.branch_id == Branch.id)
                                    .join(Course, Branch.course_id == Course.id)
                                    .join(Institution, Course.institution_id == Institution.id)):
            if cn and inn and bn and yn and tn:
                self.syllabus.add((_l(inn).strip(), _l(cn).strip(), _l(bn).strip(), _l(yn).strip(), _l(tn).strip()))

    def has_institution(self, name: str) -> bool:
        if not name:
            return False
        cl = _l(name).strip()
        if cl in self.institutions:
            return True
        sim = re.sub(r"\s*[,–-]\s*[A-Za-z\s]+$", "", cl).strip()
        if sim and sim in self.institutions:
            return True
        sim_p = re.sub(r"\s*\([^\)]*\)\s*$", "", cl).strip()
        if sim_p and sim_p in self.institutions:
            return True
        return False

    def register(self, r: Dict[str, str]) -> Counter:
        """Record a (valid) row and return which sections it would create / update."""
        made = Counter()
        inst, course, branch, year = _l(r["institution"]), _l(r["course"]), _l(r["branch"]), _l(r["year"])
        if r["state"] and _l(r["state"]) not in self.states:
            self.states.add(_l(r["state"])); made["states"] += 1
        if r["district"]:
            key = (_l(r["state"]), _l(r["district"]))
            if r["state"] and key not in self.districts:
                self.districts.add(key); made["districts"] += 1
            self.district_names.add(_l(r["district"]))
        if r["type"] and _l(r["type"]) not in self.types:
            self.types.add(_l(r["type"])); made["types"] += 1
        if r["institution"] and inst not in self.institutions:
            self.institutions.add(inst); made["institutions"] += 1
        if r["course"] and (inst, course) not in self.courses:
            self.courses.add((inst, course)); made["courses"] += 1
        if r["branch"] and (inst, course, branch) not in self.branches:
            self.branches.add((inst, course, branch)); made["branches"] += 1
        if r["year"]:
            if (inst, course, branch, year) not in self.years:
                self.years.add((inst, course, branch, year)); made["years"] += 1
            elif r["seats"] or r["students"]:
                made["years_updated"] += 1
        if r["syllabus_title"]:
            key = (inst, course, branch, year, _l(r["syllabus_title"]))
            if key not in self.syllabus:
                self.syllabus.add(key); made["syllabus"] += 1
        return made


# --------------------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------------------
def _parse_number(value: str, label: str):
    if value == "":
        return None, None
    try:
        n = int(float(value.replace(",", "")))
    except ValueError:
        return None, f"{label} must be a number (got '{value}')"
    if n < 0:
        return None, f"{label} cannot be negative"
    return n, None


def validate_row(cat: Catalog, r: Dict[str, str]):
    """Returns None for blank rows, else (errors, warnings, made).  `made` is only filled when
    the row is valid (the catalog is updated so later rows of the same file see it)."""
    if not any(r.values()):
        return None
    errors: List[Tuple[str, str]] = []
    warnings: List[str] = []

    if not any(r[k] for k in ("state", "district", "type", "institution", "course", "branch", "year", "syllabus_title")):
        return [("E_NO_DATA", "Row has no State / District / Type / Institution / Course / Branch / Year / Syllabus value")], [], Counter()

    for key in ("state", "district", "type", "institution", "course", "branch", "year", "syllabus_title"):
        if len(r[key]) > 250:
            errors.append(("E_TOO_LONG", f"{KEY_TO_COLUMN[key]} is longer than 250 characters"))

    seats, err = _parse_number(r["seats"], "Total Seats")
    if err:
        errors.append(("E_NUMBER", err))
    students, err = _parse_number(r["students"], "Enrolled Students")
    if err:
        errors.append(("E_NUMBER", err))
    if seats is not None and students is not None and students > seats:
        warnings.append(f"Enrolled Students ({students}) is greater than Total Seats ({seats})")

    # a deeper level needs its parent in the same row
    chain = [("syllabus_title", "year"), ("year", "branch"), ("branch", "course"), ("course", "institution")]
    for child, parent in chain:
        if r[child] and not r[parent]:
            errors.append(("E_PARENT", f"{KEY_TO_COLUMN[child]} is filled but {KEY_TO_COLUMN[parent]} is empty"))
    if (r["seats"] or r["students"]) and not r["year"]:
        errors.append(("E_PARENT", "Seats / Enrolled Students given without a Year"))
    if r["syllabus_content"] and not r["syllabus_title"]:
        errors.append(("E_PARENT", "Syllabus Content given without a Syllabus Title"))
    if r["address"] and not r["institution"]:
        errors.append(("E_PARENT", "Address given without an Institution"))

    # things that must exist or be creatable
    if r["district"] and not r["state"] and _l(r["district"]) not in cat.district_names:
        errors.append(("E_MISSING", f"District '{r['district']}' does not exist yet - State is required to create it"))
    if r["institution"] and not cat.has_institution(r["institution"]):
        missing = [KEY_TO_COLUMN[k] for k in ("state", "district", "type") if not r[k]]
        if missing:
            errors.append(("E_MISSING", f"Institution '{r['institution']}' does not exist yet - "
                                        f"{', '.join(missing)} required to create it"))

    if errors:
        return errors, warnings, Counter()
    return [], warnings, cat.register(r)


# --------------------------------------------------------------------------------------
# Saving a valid row
# --------------------------------------------------------------------------------------
def _ci(col, value):
    from sqlalchemy import func
    return func.trim(func.lower(col)) == (value or "").strip().lower()


def _find_institution(db: Session, raw_name: str, district_id: Optional[int] = None) -> Optional[Institution]:
    if not raw_name:
        return None
    cleaned = _clean(raw_name).strip()
    if not cleaned:
        return None

    from sqlalchemy import func
    # 1. Exact match (trimmed, case-insensitive) — scoped to district_id when provided
    q = db.query(Institution).filter(func.trim(func.lower(Institution.name)) == cleaned.lower())
    if district_id is not None:
        return q.filter(Institution.district_id == district_id).first()
    inst = q.first()
    if inst:
        return inst

    # 2. Check if name has a city or location suffix attached (e.g. "College Name, Berhampur")
    simplified = re.sub(r"\s*[,–-]\s*[A-Za-z\s]+$", "", cleaned).strip()
    simplified_paren = re.sub(r"\s*\([^\)]*\)\s*$", "", cleaned).strip()
    for candidate in (simplified, simplified_paren):
        if candidate and candidate.lower() != cleaned.lower():
            cq = db.query(Institution).filter(func.trim(func.lower(Institution.name)) == candidate.lower())
            inst = cq.first()
            if inst:
                return inst

    return None


def apply_row(db: Session, r: Dict[str, str], update_existing: bool = False) -> Counter:
    made = Counter()
    state = district = itype = inst = course = branch = year = None

    # Clean and trim all fields
    r = {k: (_clean(v).strip() if v else "") for k, v in r.items()}

    if r.get("state"):
        state = db.query(State).filter(_ci(State.name, r["state"])).first()
        if not state:
            state = State(name=r["state"]); db.add(state); db.flush(); made["states"] += 1
    if r.get("district"):
        q = db.query(District).filter(_ci(District.name, r["district"]))
        if state:
            q = q.filter(District.state_id == state.id)
        district = q.first()
        if not district:
            if not state:
                raise ValueError(f"District '{r['district']}' not found and no State given")
            district = District(name=r["district"], state_id=state.id); db.add(district); db.flush(); made["districts"] += 1
    if r.get("type"):
        itype = db.query(InstitutionType).filter(_ci(InstitutionType.name, r["type"])).first()
        if not itype:
            itype = InstitutionType(name=r["type"]); db.add(itype); db.flush(); made["types"] += 1
    if r.get("institution"):
        inst = _find_institution(db, r["institution"], district.id if district else None)
        if not inst:
            if not (district and itype):
                raise ValueError(f"Institution '{r['institution']}' not found and State/District/Type are incomplete")
            inst = Institution(
                name=r["institution"],
                address=r.get("address") or None,
                city=r.get("inst_city") or None,
                pin_code=r.get("pin_code") or None,
                website=r.get("website") or None,
                phone=r.get("phone") or None,
                email=r.get("email") or None,
                affiliating_university=r.get("affiliating_university") or None,
                academic_year=r.get("academic_year") or "2026-27",
                data_source=r.get("data_source") or "CSV Import",
                verification_status=r.get("verification_status") or "Verified",
                last_verified_at=datetime.utcnow(),
                district_id=district.id,
                institution_type_id=itype.id,
            )
            db.add(inst); db.flush(); made["institutions"] += 1
        else:
            changed = False
            for rkey, attr in (
                ("address", "address"),
                ("inst_city", "city"),
                ("pin_code", "pin_code"),
                ("website", "website"),
                ("phone", "phone"),
                ("email", "email"),
                ("affiliating_university", "affiliating_university"),
                ("data_source", "data_source"),
                ("verification_status", "verification_status"),
            ):
                if r.get(rkey) and (update_existing or not getattr(inst, attr)):
                    setattr(inst, attr, r[rkey])
                    changed = True
            if changed:
                made["institutions_updated"] += 1
    if r.get("course"):
        course = db.query(Course).filter(Course.institution_id == inst.id, _ci(Course.name, r["course"])).first()
        if not course:
            course = Course(
                name=r["course"],
                title=r["course"],
                description=r.get("description") or None,
                short_description=r.get("description") or None,
                institution_id=inst.id,
            )
            db.add(course); db.flush(); made["courses"] += 1
        elif r.get("description") and (update_existing or not course.description):
            course.description = r["description"]
            course.short_description = r["description"]
            made["courses_updated"] += 1

        # Also sync into InstitutionProgram when extended program columns (level/stream/academic_year) are supplied
        if r.get("program_level") or r.get("stream") or r.get("academic_year"):
            ay = r.get("academic_year") or "2026-27"
            lvl = r.get("program_level") or "UG"
            seats_p, _ = _parse_number(r.get("seats", ""), "Total Seats")
            enrolled_p, _ = _parse_number(r.get("students", ""), "Enrolled Students")
            prog = (
                db.query(InstitutionProgram)
                .filter(
                    InstitutionProgram.institution_id == inst.id,
                    _ci(InstitutionProgram.course_name, r["course"]),
                    _ci(InstitutionProgram.program_level, lvl),
                    _ci(InstitutionProgram.academic_year, ay),
                )
                .first()
            )
            if not prog:
                db.add(
                    InstitutionProgram(
                        institution_id=inst.id,
                        course_name=r["course"],
                        program_level=lvl,
                        stream=r.get("stream") or "General",
                        branch_specialization=r.get("branch") or None,
                        duration=r.get("duration") or None,
                        affiliating_university=r.get("affiliating_university") or inst.affiliating_university,
                        academic_year=ay,
                        approved_intake=seats_p,
                        enrolled_students=enrolled_p,
                        data_source=r.get("data_source") or "CSV Import",
                        verification_status=r.get("verification_status") or "Verified",
                        last_verified_at=datetime.utcnow(),
                    )
                )
                db.flush()
                made["programs"] += 1
            elif update_existing:
                if seats_p is not None:
                    prog.approved_intake = seats_p
                if enrolled_p is not None:
                    prog.enrolled_students = enrolled_p
                if r.get("stream"):
                    prog.stream = r["stream"]
                if r.get("duration"):
                    prog.duration = r["duration"]
                made["programs_updated"] += 1
    if r.get("branch"):
        branch = db.query(Branch).filter(Branch.course_id == course.id, _ci(Branch.name, r["branch"])).first()
        if not branch:
            branch = Branch(name=r["branch"], course_id=course.id); db.add(branch); db.flush(); made["branches"] += 1
    if r.get("year"):
        seats, _ = _parse_number(r.get("seats", ""), "Total Seats")
        students, _ = _parse_number(r.get("students", ""), "Enrolled Students")
        year = db.query(AcademicYear).filter(AcademicYear.branch_id == branch.id, _ci(AcademicYear.year_label, r["year"])).first()
        if not year:
            year = AcademicYear(year_label=r["year"], total_seats=seats or 0, student_strength=students or 0,
                                branch_id=branch.id, college_name=inst.name)
            db.add(year); db.flush(); made["years"] += 1
        else:
            changed = False
            if seats is not None:
                year.total_seats = seats; changed = True
            if students is not None:
                year.student_strength = students; changed = True
            if changed:
                made["years_updated"] += 1
    if r.get("syllabus_title"):
        entry = db.query(SyllabusEntry).filter(SyllabusEntry.academic_year_id == year.id,
                                               _ci(SyllabusEntry.title, r["syllabus_title"])).first()
        if not entry:
            db.add(SyllabusEntry(academic_year_id=year.id, title=r["syllabus_title"],
                                 content_text=r.get("syllabus_content") or None))
            db.flush(); made["syllabus"] += 1
    return made


# --------------------------------------------------------------------------------------
# Recycle bin
# --------------------------------------------------------------------------------------
def bin_dir() -> str:
    os.makedirs(settings.RECYCLE_BIN_DIR, exist_ok=True)
    return settings.RECYCLE_BIN_DIR


def _safe_stem(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename or "upload"))[0]
    stem = re.sub(r"[^A-Za-z0-9._ -]", "_", stem).strip(" .") or "upload"
    return stem[:80]


def bin_name_for(filename: str) -> str:
    """colleges.csv -> collegesbin.csv"""
    return f"{_safe_stem(filename)}bin.csv"


def resolve_bin_file(name: str) -> str:
    """Path of an existing bin file, rejecting anything that is not a plain file name in the bin."""
    if not name or name != os.path.basename(name) or not name.lower().endswith(".csv") or name.startswith("."):
        raise FileNotFoundError(name)
    path = os.path.join(bin_dir(), name)
    if not os.path.isfile(path):
        raise FileNotFoundError(name)
    return path


def _read_bin(path: str):
    with open(path, "rb") as fh:
        return parse_csv(fh.read())


def _write_bin(path: str, headers: List[str], rows: List[Dict[str, str]]):
    cols = [h for h in headers if _norm(h) != "error"] + ["Error"]
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(row)


def list_bin_files() -> List[dict]:
    out = []
    for name in sorted(os.listdir(bin_dir())):
        if not name.lower().endswith(".csv") or name.startswith("."):
            continue
        path = os.path.join(bin_dir(), name)
        try:
            _, rows = _read_bin(path)
        except Exception:
            rows = []
        st = os.stat(path)
        out.append({
            "name": name,
            "rows": len(rows),
            "size_bytes": st.st_size,
            "modified": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
        })
    return out


def _store_failed(source_name: str, headers: List[str], failed: List[Dict[str, str]], replace: bool) -> Optional[str]:
    """Write the failed rows. `replace` (re-import from the bin) overwrites the file with just the
    remaining rows and deletes it when nothing is left; a normal upload merges into any earlier
    bin file of the same name."""
    name = source_name if replace else bin_name_for(source_name)
    path = os.path.join(bin_dir(), name)
    if replace:
        if not failed:
            if os.path.isfile(path):
                os.remove(path)
            return None
        _write_bin(path, headers, failed)
        return name
    if not failed:
        return None
    merged_headers = list(headers)
    old_rows: List[Dict[str, str]] = []
    if os.path.isfile(path):
        try:
            old_headers, old_rows = _read_bin(path)
            for h in old_headers:
                if h not in merged_headers:
                    merged_headers.append(h)
        except Exception:
            old_rows = []

    def sig(row):
        return tuple(sorted((k, row.get(k, "")) for k in row if _norm(k) != "error"))

    # every failed row of this upload is kept (even identical lines); only copies left over from an
    # earlier upload of the same file are dropped so re-uploading does not pile up duplicates
    new_sigs = {sig(r) for r in failed}
    unique = [r for r in old_rows if sig(r) not in new_sigs] + list(failed)
    _write_bin(path, merged_headers, unique)
    return name


# --------------------------------------------------------------------------------------
# Public entry points
# --------------------------------------------------------------------------------------
def _accuracy(total: int, failed: int) -> float:
    return 100.0 if total == 0 else round((total - failed) * 100.0 / total, 1)


def _build_report(filename, total, saved, duplicates, failed_list, warnings, created, mapping, headers,
                  dry_run, bin_file, bin_rows):
    by_code = Counter(code for _, code, _ in failed_list)
    return {
        "filename": filename,
        "dry_run": dry_run,
        "total_rows": total,
        "saved": saved,
        "duplicates": duplicates,
        "failed": len(failed_list),
        "accuracy": _accuracy(total, len(failed_list)),
        "created": dict(created),
        "errors_by_code": [{"code": c, "label": ERROR_LABELS.get(c, c), "count": n} for c, n in by_code.most_common()],
        "errors": [{"row": row, "code": code, "message": msg} for row, code, msg in failed_list[:100]],
        "warnings": [{"row": row, "message": msg} for row, msg in warnings[:50]],
        "mapped_columns": {h: KEY_TO_COLUMN[k] for h, k in mapping.items()},
        "ignored_columns": [h for h in headers if h not in mapping and _norm(h) != "error"],
        "bin_file": bin_file,
        "bin_rows": bin_rows,
    }


def process_rows(db: Session, filename: str, headers: List[str], rows: List[Dict[str, str]],
                 mapping: Dict[str, str], dry_run: bool, replace_bin: bool = False, update_existing: bool = False) -> dict:
    cat = Catalog(db)
    saved = duplicates = 0
    created: Counter = Counter()
    failed_list: List[Tuple[int, str, str]] = []
    failed_rows: List[Dict[str, str]] = []
    warnings: List[Tuple[int, str]] = []
    total = 0

    for line_no, raw_row in enumerate(rows, start=2):
        r = normalise_row(raw_row, mapping)
        verdict = validate_row(cat, r)
        if verdict is None:
            continue                       # blank line
        total += 1
        errors, warns, made = verdict
        for w in warns:
            warnings.append((line_no, w))
        code = msg = None
        if errors:
            code, msg = errors[0][0], "; ".join(m for _, m in errors)
        elif not dry_run:
            try:
                made = apply_row(db, r, update_existing=update_existing)
                db.commit()                # each row is its own unit: one bad row never undoes the good ones
            except Exception as exc:
                db.rollback()
                code, msg = "E_DB", f"{type(exc).__name__}: {exc}"
        if code:
            failed_list.append((line_no, code, msg))
            bad = dict(raw_row)
            bad["Error"] = msg
            failed_rows.append(bad)
            continue
        if made:
            saved += 1
            created.update(made)
        else:
            duplicates += 1

    bin_file = None
    bin_rows = 0
    if not dry_run:
        bin_file = _store_failed(filename, headers, failed_rows, replace_bin)
        bin_rows = len(failed_rows) if bin_file else 0
    return _build_report(filename, total, saved, duplicates, failed_list, warnings, created, mapping, headers,
                         dry_run, bin_file, bin_rows)


def import_csv(db: Session, filename: str, raw: bytes, dry_run: bool = False, replace_bin: bool = False, update_existing: bool = False) -> dict:
    headers, rows = parse_csv(raw)
    mapping = map_headers_strict(headers)
    if not mapping:
        found = ", ".join(f"'{h}'" for h in headers[:8]) or "none"
        raise ImportFileError(
            f"This file is not in the standard format - none of its columns ({found}) match. "
            "If it is a raw list, use Batch CSV Import -> Convert raw data to turn it into the standard CSV first. "
            "Otherwise its first row must be a header such as: " + ", ".join(STANDARD_COLUMNS)
        )
    return process_rows(db, filename, headers, rows, mapping, dry_run, replace_bin, update_existing=update_existing)


def standard_template_csv() -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(STANDARD_COLUMNS)
    w.writerows(SAMPLE_ROWS)
    return out.getvalue()


def section_template_csv(section: str) -> str:
    key = (section or "").strip().lower()
    if key not in SECTION_TEMPLATES:
        return standard_template_csv()
    cols, sample = SECTION_TEMPLATES[key]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    w.writerows(sample)
    return out.getvalue()


def convert_raw(db: Session, filename: str, raw: bytes, category: str, defaults: Optional[Dict[str, str]] = None,
                use_ai: bool = False) -> dict:
    """Turn any raw list (e.g. just college names) into the standard layout and report how many
    rows would pass validation if it were imported."""
    if category not in CATEGORY_PRIMARY:
        raise ImportFileError(f"Unknown category '{category}'. Use one of: {', '.join(CATEGORY_PRIMARY)}")
    headers, rows = parse_csv(raw)
    mapping = map_headers_fuzzy(headers, category)
    defaults = {k: _clean(v) for k, v in (defaults or {}).items() if k in FIELD_KEYS and _clean(v)}
    ai_info = None

    non_blank = [r for r in rows if any(_clean(v) for v in r.values())]
    ai_rows: List[Optional[Dict[str, str]]] = []
    if use_ai:
        from app.services import gemini_service
        try:
            ai_rows, notes = gemini_service.transform_rows(non_blank, FIELD_KEYS, category, defaults)
        except gemini_service.GeminiError as exc:
            raise ImportFileError(f"AI conversion failed: {exc}")
        ai_info = {
            "used": True,
            "model": settings.GEMINI_MODEL,
            "rows_sent": len(non_blank),
            "rows_fallback": sum(1 for r in ai_rows if r is None),
            "notes": notes,
        }
    elif not mapping:
        raise ImportFileError("Could not recognise any column in this file. Add a header row such as 'College Name', "
                              "or tick the Gemini AI option to let AI map the columns.")

    converted: List[Dict[str, str]] = []
    for i, raw_row in enumerate(non_blank):
        r = ai_rows[i] if use_ai and ai_rows[i] is not None else normalise_row(raw_row, mapping)
        if not any(r.values()):
            continue
        for k, v in defaults.items():
            if not r[k]:
                r[k] = v
        converted.append({KEY_TO_COLUMN[k]: r[k] for k in FIELD_KEYS})

    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=STANDARD_COLUMNS)
    w.writeheader()
    w.writerows(converted)

    std_mapping = {KEY_TO_COLUMN[k]: k for k in FIELD_KEYS}
    report = process_rows(db, filename, STANDARD_COLUMNS, converted, std_mapping, dry_run=True)
    report["mapped_columns"] = {h: KEY_TO_COLUMN[k] for h, k in mapping.items()} if not use_ai else {}
    report["ignored_columns"] = [h for h in headers if h not in mapping] if not use_ai else []
    report["ai"] = ai_info
    report["defaults_applied"] = {KEY_TO_COLUMN[k]: v for k, v in defaults.items()}
    stem = _safe_stem(filename)
    return {"filename": f"{stem}_standard.csv", "csv_text": out.getvalue(), "rows": len(converted), "report": report}
