"""Official Indian geography (LGD) & AISHE / UGC / AICTE / NCVT institution directory sync service."""
import json
import logging
import os
import re
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.district import District
from app.models.institution import Institution
from app.models.institution_type import InstitutionType
from app.models.state import State

logger = logging.getLogger("edutrack.india_directory")

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LGD_GEO_PATH = os.path.join(DATA_DIR, "india_lgd_geography.json")
AISHE_CACHE_DIR = os.path.join(DATA_DIR, "aishe_cache")

AISHE_MIRROR_BASE = "https://raw.githubusercontent.com/arpitagarwala/indian-institutions-data/main/data/json"
ITI_DIRECTORY_CSV_URL = "https://github.com/yashveeeeeeer/india-geodata/releases/download/india-training-institutes-2026-12/cleaned-iti-directory.csv"
COLLEGE_DIRECTORY_CSV_URL = "https://github.com/yashveeeeeeer/india-geodata/releases/download/india-colleges-2026-12/cleaned-college-directory.csv"
OFFICIAL_DATA_SOURCE_LABEL = "AISHE (Ministry of Education, Govt. of India)"
NCVT_DATA_SOURCE_LABEL = "NCVT / DGT (Ministry of Skill Development, Govt. of India)"

STATE_ALIASES = {
    "the dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra & nagar haveli and daman & diu": "Dadra and Nagar Haveli and Daman and Diu",
    "andaman & nicobar islands": "Andaman and Nicobar Islands",
    "jammu & kashmir": "Jammu and Kashmir",
    "nct of delhi": "Delhi",
    "orissa": "Odisha",
    "pondicherry": "Puducherry",
    "uttaranchal": "Uttarakhand",
}

DISTRICT_ALIASES = {
    "eastern west khasi hills": "Eastern West Khasi Hills",
    "jayashankar bhupalapally": "Jayashankar Bhupalapally",
    "jogulamba gadwal": "Jogulamba Gadwal",
    "medchal malkajgiri": "Medchal-Malkajgiri",
    "rajanna sircilla": "Rajanna Sircilla",
    "yadadri bhuvanagiri": "Yadadri Bhuvanagiri",
    "lakshadweep district": "Lakshadweep",
}

# Verified (legacy state, legacy district) -> (current state, current LGD district)
CROSS_STATE_DISTRICT_ALIASES = {
    ("andhra pradesh", "khammam"): ("Telangana", "Khammam"),
    ("jammu and kashmir", "kargil"): ("Ladakh", "Kargil"),
    ("jammu and kashmir", "leh"): ("Ladakh", "Leh Ladakh"),
    ("delhi", "karbi anglong"): ("Assam", "Karbi Anglong"),
}


def clean_district_token(value: Optional[str]) -> str:
    """Strip encoding artifacts (e.g. non-breaking space / 'Â\xa0') and collapse whitespace."""
    if not value:
        return ""
    cleaned = re.sub(r"[\xa0\u00c2]+", " ", str(value))
    return re.sub(r"\s+", " ", cleaned).strip()


# Verified (state, Census/legacy/AICTE/NCVT district spelling) -> current LGD district name
ITI_DISTRICT_ALIASES = {
    ("andaman and nicobar islands", "andamans"): "South Andamans",
    ("andaman and nicobar islands", "port blair"): "South Andamans",
    ("andhra pradesh", "anantapur"): "Ananthapuramu",
    ("andhra pradesh", "nellore"): "Sri Potti Sriramulu Nellore",
    ("andhra pradesh", "spsr nellore"): "Sri Potti Sriramulu Nellore",
    ("andhra pradesh", "visakhapatanam"): "Visakhapatnam",
    ("andhra pradesh", "vishakhapatnam"): "Visakhapatnam",
    ("andhra pradesh", "y.s.r."): "Y.S.R. Kadapa",
    ("andhra pradesh", "ysr district"): "Y.S.R. Kadapa",
    ("assam", "kamrup metropolitan"): "Kamrup Metro",
    ("assam", "karimganj"): "Sribhumi",
    ("assam", "sibsagar"): "Sivasagar",
    ("bihar", "east champaran"): "Purbi Champaran",
    ("bihar", "kaimur"): "Kaimur (Bhabua)",
    ("bihar", "west champaran"): "Pashchim Champaran",
    ("chhattisgarh", "baloda bazar"): "Balodabazar-Bhatapara",
    ("chhattisgarh", "balrampur"): "Balrampur-Ramanujganj",
    ("chhattisgarh", "dantewada"): "Dakshin Bastar Dantewada",
    ("chhattisgarh", "kabirdham"): "Kabeerdham",
    ("chhattisgarh", "kawardha"): "Kabeerdham",
    ("chhattisgarh", "kanker"): "Uttar Bastar Kanker",
    ("chhattisgarh", "koriya"): "Korea",
    ("delhi", "central delhi"): "Central",
    ("delhi", "east delhi"): "East",
    ("delhi", "north delhi"): "North",
    ("delhi", "north east delhi"): "North East",
    ("delhi", "north west delhi"): "North West",
    ("delhi", "south delhi"): "South",
    ("delhi", "south east delhi"): "South East",
    ("delhi", "south west delhi"): "South West",
    ("delhi", "west delhi"): "West",
    ("gujarat", "ahmadabad"): "Ahmedabad",
    ("gujarat", "banaskantha"): "Banas Kantha",
    ("gujarat", "banas kantha"): "Banas Kantha",
    ("gujarat", "dang"): "Dangs",
    ("gujarat", "the dangs"): "Dangs",
    ("gujarat", "dohad"): "Dahod",
    ("gujarat", "kutch"): "Kachchh",
    ("gujarat", "mehsana"): "Mahesana",
    ("gujarat", "panchmahal"): "Panch Mahals",
    ("gujarat", "sabarkantha"): "Sabar Kantha",
    ("haryana", "charki dadri"): "Charkhi Dadri",
    ("haryana", "gurgaon"): "Gurugram",
    ("haryana", "mahendergarh"): "Mahendragarh",
    ("haryana", "mewat"): "Nuh",
    ("haryana", "sonepat"): "Sonipat",
    ("haryana", "yamuna nagar"): "Yamunanagar",
    ("himachal pradesh", "kulu"): "Kullu",
    ("himachal pradesh", "lahul and spiti"): "Lahaul And Spiti",
    ("jammu and kashmir", "badgam"): "Budgam",
    ("jammu and kashmir", "rajauri"): "Rajouri",
    ("jharkhand", "east singhabhum"): "East Singhbum",
    ("jharkhand", "east singhbhum"): "East Singhbum",
    ("jharkhand", "purbi singhbhum"): "East Singhbum",
    ("jharkhand", "hazaribag"): "Hazaribagh",
    ("jharkhand", "paschim singhbhum"): "West Singhbhum",
    ("jharkhand", "sahibganj"): "Sahebganj",
    ("jharkhand", "sareikela and kharsawan"): "Saraikela Kharsawan",
    ("jharkhand", "seraikela-kharsawan"): "Saraikela Kharsawan",
    ("karnataka", "bagalkot"): "Bagalkote",
    ("karnataka", "bangalore rural"): "Bengaluru Rural",
    ("karnataka", "bangalore urban"): "Bengaluru Urban",
    ("karnataka", "belgaum"): "Belagavi",
    ("karnataka", "bellary"): "Ballari",
    ("karnataka", "bijapur"): "Vijayapura",
    ("karnataka", "chamarajnagar"): "Chamarajanagar",
    ("karnataka", "chikaballapur"): "Chikkaballapura",
    ("karnataka", "chikballapur"): "Chikkaballapura",
    ("karnataka", "chikmagalur"): "Chikkamagaluru",
    ("karnataka", "coorg"): "Kodagu",
    ("karnataka", "d kannada(dk)"): "Dakshina Kannada",
    ("karnataka", "dakshin kannad"): "Dakshina Kannada",
    ("karnataka", "davangere"): "Davanagere",
    ("karnataka", "gulbarga"): "Kalaburagi",
    ("karnataka", "mysore"): "Mysuru",
    ("karnataka", "ramanagara"): "Bengaluru South",
    ("karnataka", "shimoga"): "Shivamogga",
    ("karnataka", "tumkur"): "Tumakuru",
    ("karnataka", "uttar kannad"): "Uttara Kannada",
    ("lakshadweep", "lakshadweep district"): "Lakshadweep",
    ("madhya pradesh", "agar malwa"): "Agar-Malwa",
    ("madhya pradesh", "ashok nagar"): "Ashoknagar",
    ("madhya pradesh", "east nimar"): "Khandwa (East Nimar)",
    ("madhya pradesh", "hoshangabad"): "Narmadapuram",
    ("madhya pradesh", "khandwa"): "Khandwa (East Nimar)",
    ("madhya pradesh", "khargone"): "Khargone (West Nimar)",
    ("madhya pradesh", "narsinghpur"): "Narsimhapur",
    ("madhya pradesh", "narsinhgpur"): "Narsimhapur",
    ("maharashtra", "ahmednagar"): "Ahilyanagar",
    ("maharashtra", "aurangabad"): "Chhatrapati Sambhajinagar",
    ("maharashtra", "mumbai city"): "Mumbai",
    ("maharashtra", "osmanabad"): "Dharashiv",
    ("meghalaya", "jaintia hills"): "West Jaintia Hills",
    ("mizoram", "saiha"): "Siaha",
    ("odisha", "anugul"): "Angul",
    ("odisha", "baleshwar"): "Balasore",
    ("odisha", "boudh (bauda)"): "Boudh",
    ("odisha", "debargarh (deogarh)"): "Deogarh",
    ("odisha", "jagatsingpur"): "Jagatsinghapur",
    ("odisha", "jajapur"): "Jajpur",
    ("odisha", "kendujhar"): "Keonjhar",
    ("odisha", "kendujhar (keonjhar)"): "Keonjhar",
    ("odisha", "subarnapur (sonepur)"): "Sonepur",
    ("odisha", "sundergarh"): "Sundargarh",
    ("puducherry", "pondicherry"): "Puducherry",
    ("punjab", "firozepur"): "Ferozepur",
    ("punjab", "firozpur"): "Ferozepur",
    ("punjab", "mohali"): "S.A.S Nagar",
    ("punjab", "mukatsar"): "Sri Muktsar Sahib",
    ("punjab", "nawanshahr"): "Shahid Bhagat Singh Nagar",
    ("punjab", "taran taran"): "Tarn Taran",
    ("rajasthan", "dungapur"): "Dungarpur",
    ("sikkim", "east district"): "Gangtok",
    ("sikkim", "east sikkim"): "Gangtok",
    ("sikkim", "south district"): "Namchi",
    ("sikkim", "south sikkim"): "Namchi",
    ("sikkim", "west district"): "Gyalshing",
    ("tamil nadu", "kanchipuram"): "Kancheepuram",
    ("tamil nadu", "kanyakumari"): "Kanniyakumari",
    ("tamil nadu", "nilgiris"): "The Nilgiris",
    ("tamil nadu", "thoothukudi"): "Thoothukkudi",
    ("tamil nadu", "tuticorin"): "Thoothukkudi",
    ("tamil nadu", "villupuram"): "Viluppuram",
    ("telangana", "medchal malkajgiri"): "Medchal-Malkajgiri",
    ("telangana", "rangareddi"): "Ranga Reddy",
    ("telangana", "warangal rural"): "Warangal",
    ("telangana", "warangal urban"): "Hanumakonda",
    ("uttar pradesh", "allahabad"): "Prayagraj",
    ("uttar pradesh", "bagpat"): "Baghpat",
    ("uttar pradesh", "barabanki"): "Bara Banki",
    ("uttar pradesh", "bhimnagar (sambhal)"): "Sambhal",
    ("uttar pradesh", "bulandshahar"): "Bulandshahr",
    ("uttar pradesh", "faizabad"): "Ayodhya",
    ("uttar pradesh", "gautham buddha nagar"): "Gautam Buddha Nagar",
    ("uttar pradesh", "j p nagar"): "Amroha",
    ("uttar pradesh", "jyotiba phule nagar"): "Amroha",
    ("uttar pradesh", "kanshi ram nagar"): "Kasganj",
    ("uttar pradesh", "kashiramnagar (kashganj)"): "Kasganj",
    ("uttar pradesh", "kushi nagar"): "Kushinagar",
    ("uttar pradesh", "lakhimpur-kheri"): "Kheri",
    ("uttar pradesh", "mahamaya nagar"): "Hathras",
    ("uttar pradesh", "maharajganj"): "Mahrajganj",
    ("uttar pradesh", "ramabai nagar (kanpur dehat)"): "Kanpur Dehat",
    ("uttar pradesh", "sant kabeer nagar"): "Sant Kabir Nagar",
    ("uttar pradesh", "sant ravidas nagar"): "Bhadohi",
    ("uttar pradesh", "shravasti"): "Shrawasti",
    ("uttar pradesh", "siddharth nagar"): "Siddharthnagar",
    ("uttarakhand", "rudra prayag"): "Rudraprayag",
    ("uttarakhand", "udam singh nagar"): "Udham Singh Nagar",
    ("uttarakhand", "uttar kashi"): "Uttarkashi",
    ("west bengal", "24 paragas north"): "North 24 Parganas",
    ("west bengal", "24 paraganas north"): "North 24 Parganas",
    ("west bengal", "24 paraganas south"): "South 24 Parganas",
    ("west bengal", "bardhaman"): "Purba Bardhaman",
    ("west bengal", "coochbehar"): "Cooch Behar",
    ("west bengal", "dinajpur dakshin"): "Dakshin Dinajpur",
    ("west bengal", "dinajpur uttar"): "Uttar Dinajpur",
    ("west bengal", "maldah"): "Malda",
    ("west bengal", "medinipur east"): "Purba Medinipur",
    ("west bengal", "medinipur west"): "Paschim Medinipur",
    ("west bengal", "utter dinajpur"): "Uttar Dinajpur",
}

EMPTY_TOKENS = {"", "-", "--", "na", "n/a", "nil", "none", "null", "not available", "0", "http://", "https://"}


def normalize_optional_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    if text.lower() in EMPTY_TOKENS:
        return None
    return text


def clean_website(value: Any) -> Optional[str]:
    text = normalize_optional_text(value)
    if not text:
        return None
    if " " in text or "." not in text:
        return None
    if not text.lower().startswith(("http://", "https://")):
        text = f"https://{text}"
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or "." not in parsed.netloc:
        return None
    return text[:500]


def clean_address(value: Any, district_name: str, state_name: str) -> Optional[str]:
    text = normalize_optional_text(value)
    if not text:
        return None
    # Strip redundant trailing commas and collapse double commas from AISHE dumps
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        return None
    cleaned = ", ".join(parts)
    if cleaned.lower() in {district_name.lower(), state_name.lower()}:
        return None
    return cleaned[:500]


def clean_year(value: Any) -> Optional[str]:
    text = normalize_optional_text(value)
    if not text:
        return None
    m = re.search(r"\b(1[789]\d{2}|20[0-2]\d)\b", text)
    return m.group(1) if m else None


def _load_lgd_geography() -> Dict[str, Any]:
    with open(LGD_GEO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def sync_geography_and_types(db: Session) -> Dict[str, int]:
    """Ensure all 28 Indian States, 8 Union Territories, official districts, and institutional categories exist."""
    geo = _load_lgd_geography()
    stats = {"states_added": 0, "states_updated": 0, "districts_added": 0, "types_added": 0, "types_updated": 0}

    existing_states = {s.name.strip().lower(): s for s in db.query(State).all()}

    # Merge canonical aliases if an alias row exists without the official row
    for alias_key, canonical_name in STATE_ALIASES.items():
        if alias_key in existing_states and canonical_name.lower() not in existing_states:
            row = existing_states.pop(alias_key)
            row.name = canonical_name
            existing_states[canonical_name.lower()] = row

    state_map: Dict[str, State] = {}
    for entry in geo["states"]:
        sname = entry["name"].strip()
        key = sname.lower()
        row = existing_states.get(key)
        if not row:
            row = State(
                name=sname,
                is_union_territory=bool(entry["is_union_territory"]),
                lgd_code=entry.get("lgd_code"),
            )
            db.add(row)
            db.flush()
            existing_states[key] = row
            stats["states_added"] += 1
        else:
            changed = False
            if row.name != sname:
                row.name = sname
                changed = True
            if bool(row.is_union_territory) != bool(entry["is_union_territory"]):
                row.is_union_territory = bool(entry["is_union_territory"])
                changed = True
            if entry.get("lgd_code") and row.lgd_code != entry["lgd_code"]:
                row.lgd_code = entry["lgd_code"]
                changed = True
            if changed:
                stats["states_updated"] += 1
        state_map[key] = row

    db.flush()

    # Load existing districts per state
    existing_districts: Dict[tuple, District] = {}
    for d in db.query(District).all():
        clean_d = DISTRICT_ALIASES.get(d.name.strip().lower(), d.name.strip())
        if clean_d != d.name:
            d.name = clean_d
        existing_districts[(d.state_id, clean_d.lower())] = d

    for entry in geo["states"]:
        state_row = state_map[entry["name"].strip().lower()]
        for dname in entry["districts"]:
            clean_d = dname.strip()
            d_key = (state_row.id, clean_d.lower())
            if d_key not in existing_districts:
                dist = District(name=clean_d, state_id=state_row.id)
                db.add(dist)
                existing_districts[d_key] = dist
                stats["districts_added"] += 1

    # Sync Institution Types
    existing_types = {t.name.strip().lower(): t for t in db.query(InstitutionType).all()}
    for t_entry in geo["institution_types"]:
        tname = t_entry["name"].strip()
        t_key = tname.lower()
        row = existing_types.get(t_key)
        if not row:
            row = InstitutionType(
                name=tname,
                category=t_entry.get("category"),
                regulatory_body=t_entry.get("regulatory_body"),
            )
            db.add(row)
            existing_types[t_key] = row
            stats["types_added"] += 1
        else:
            changed = False
            if t_entry.get("category") and row.category != t_entry["category"]:
                row.category = t_entry["category"]
                changed = True
            if t_entry.get("regulatory_body") and row.regulatory_body != t_entry["regulatory_body"]:
                row.regulatory_body = t_entry["regulatory_body"]
                changed = True
            if changed:
                stats["types_updated"] += 1

    db.commit()
    return stats


def _load_aishe_dataset(dataset_name: str, fetch_remote: bool = False) -> List[Dict[str, Any]]:
    cache_file = os.path.join(AISHE_CACHE_DIR, f"{dataset_name}.json")
    if not fetch_remote and os.path.exists(cache_file):
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)

    url = f"{AISHE_MIRROR_BASE}/{dataset_name}.json"
    req = urllib.request.Request(url, headers={"User-Agent": "ODAIHUB-Directory/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if isinstance(data, list):
        try:
            os.makedirs(AISHE_CACHE_DIR, exist_ok=True)
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except OSError:
            pass
        return data
    return []


def sync_institutions_from_aishe(
    db: Session,
    fetch_remote: bool = False,
    dataset_names: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Sync verified Indian institutions from AISHE datasets after ensuring LGD states/districts/types."""
    geo_stats = sync_geography_and_types(db)

    states_by_key = {s.name.strip().lower(): s for s in db.query(State).all()}
    districts_by_key = {(d.state_id, d.name.strip().lower()): d for d in db.query(District).all()}
    types_by_key = {t.name.strip().lower(): t for t in db.query(InstitutionType).all()}

    # Build deduplication indexes of existing institutions
    by_aishe_code: Dict[str, Institution] = {}
    by_identity: Dict[tuple, Institution] = {}
    by_name_district: Dict[tuple, Institution] = {}
    for inst in db.query(Institution).all():
        if inst.aishe_code:
            by_aishe_code[inst.aishe_code.strip().upper()] = inst
        norm_name = inst.name.strip().lower()
        by_identity[(inst.district_id, inst.institution_type_id, norm_name)] = inst
        by_name_district[(inst.district_id, norm_name)] = inst

    targets = dataset_names or ["universities", "rnd_institutes", "standalones", "colleges", "all_institutions"]
    inserted = 0
    updated = 0
    skipped = 0
    now = datetime.utcnow()

    for ds in targets:
        try:
            records = _load_aishe_dataset(ds, fetch_remote=fetch_remote)
        except Exception as exc:
            logger.warning("Failed to load AISHE dataset %s: %s", ds, exc)
            continue

        batch: List[Dict[str, Any]] = []
        for rec in records:
            name = normalize_optional_text(rec.get("name"))
            raw_state = normalize_optional_text(rec.get("stateName"))
            raw_dist = normalize_optional_text(rec.get("districtName"))
            if not name or not raw_state or not raw_dist:
                skipped += 1
                continue

            canonical_state = STATE_ALIASES.get(raw_state.lower(), raw_state)
            state_row = states_by_key.get(canonical_state.lower())
            if not state_row:
                skipped += 1
                continue

            canonical_dist = DISTRICT_ALIASES.get(raw_dist.lower(), raw_dist)
            dist_key = (state_row.id, canonical_dist.lower())
            dist_row = districts_by_key.get(dist_key)
            if not dist_row:
                dist_row = District(name=canonical_dist, state_id=state_row.id)
                db.add(dist_row)
                db.flush()
                districts_by_key[dist_key] = dist_row

            raw_type = normalize_optional_text(rec.get("institutionType") or rec.get("universityType"))
            if not raw_type:
                if ds == "rnd_institutes":
                    raw_type = "R&D Institute"
                elif ds == "universities":
                    raw_type = "State Public University"
                elif ds == "standalones":
                    raw_type = "Technical/Polytechnic"
                else:
                    raw_type = "Affiliated College"

            type_row = types_by_key.get(raw_type.lower())
            if not type_row:
                type_row = InstitutionType(name=raw_type, category="College", regulatory_body="AISHE")
                db.add(type_row)
                db.flush()
                types_by_key[raw_type.lower()] = type_row

            aishe_code = normalize_optional_text(rec.get("aisheCode"))
            code_key = aishe_code.upper() if aishe_code else None
            address = clean_address(rec.get("address1") or rec.get("addressLine1"), dist_row.name, state_row.name)
            website = clean_website(rec.get("webSite"))
            management = normalize_optional_text(rec.get("manegement") or rec.get("management") or rec.get("ministryOnosName"))
            established = clean_year(rec.get("yearOfEstablishment"))
            location_type = normalize_optional_text(rec.get("location") or rec.get("locationName"))

            existing = None
            if code_key and code_key in by_aishe_code:
                existing = by_aishe_code[code_key]
            else:
                id_key = (dist_row.id, type_row.id, name.lower())
                existing = by_identity.get(id_key) or by_name_district.get((dist_row.id, name.lower()))

            if existing is True:
                skipped += 1
                continue

            if existing:
                changed = False
                if aishe_code and not existing.aishe_code:
                    existing.aishe_code = aishe_code
                    by_aishe_code[aishe_code.upper()] = existing
                    changed = True
                if website and not existing.website:
                    existing.website = website
                    changed = True
                if management and not existing.management_type:
                    existing.management_type = management
                    changed = True
                if established and not existing.established_year:
                    existing.established_year = established
                    changed = True
                if location_type and not existing.location_type:
                    existing.location_type = location_type
                    changed = True
                if address and not existing.address:
                    existing.address = address
                    changed = True
                if not existing.data_source:
                    existing.data_source = OFFICIAL_DATA_SOURCE_LABEL
                    changed = True
                if changed:
                    updated += 1
                else:
                    skipped += 1
                continue

            # Track seen before queuing batch insert to avoid intra-dataset duplicates
            norm_key = (dist_row.id, type_row.id, name.lower())
            if norm_key in by_identity:
                skipped += 1
                continue
            by_identity[norm_key] = True  # sentinel during batch
            if code_key:
                by_aishe_code[code_key] = True

            batch.append({
                "name": name,
                "address": address,
                "district_id": dist_row.id,
                "institution_type_id": type_row.id,
                "aishe_code": aishe_code,
                "website": website,
                "management_type": management,
                "established_year": established,
                "location_type": location_type,
                "data_source": OFFICIAL_DATA_SOURCE_LABEL,
                "created_at": now,
                "updated_at": now,
            })
            inserted += 1

            if len(batch) >= 4000:
                db.bulk_insert_mappings(Institution, batch)
                db.commit()
                batch.clear()

        if batch:
            db.bulk_insert_mappings(Institution, batch)
            db.commit()
            batch.clear()

    db.commit()
    return {
        "geography": geo_stats,
        "institutions_inserted": inserted,
        "institutions_updated": updated,
        "skipped": skipped,
        "total_institutions": db.query(func.count(Institution.id)).scalar() or 0,
    }


def sync_ncvt_itis(db: Session, csv_path: Optional[str] = None, fetch_remote: bool = True) -> Dict[str, Any]:
    """Import verified DGT / NCVT Industrial Training Institutes without inventing districts."""
    import csv
    import io

    sync_geography_and_types(db)

    if csv_path and os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as f:
            text = f.read()
    elif fetch_remote:
        req = urllib.request.Request(ITI_DIRECTORY_CSV_URL, headers={"User-Agent": "ODAIHUB-Directory/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8")
    else:
        return {"itis_inserted": 0, "itis_skipped": 0}

    states = db.query(State).all()
    states_by_lgd = {(s.lgd_code or "").lstrip("0"): s for s in states if s.lgd_code}
    states_by_name = {s.name.strip().lower(): s for s in states}
    districts_by_key = {(d.state_id, d.name.strip().lower()): d for d in db.query(District).all()}

    iti_type = db.query(InstitutionType).filter(
        func.lower(func.trim(InstitutionType.name)) == "iti / vocational training institute (ncvt)"
    ).first()
    if not iti_type:
        iti_type = InstitutionType(
            name="ITI / Vocational Training Institute (NCVT)",
            category="Vocational & Skill",
            regulatory_body="NCVT / DGT / MSDE",
        )
        db.add(iti_type)
        db.flush()

    existing_codes = {
        row[0].strip().upper()
        for row in db.query(Institution.aishe_code).filter(Institution.aishe_code.isnot(None)).all()
    }
    existing_keys = {
        (row[0], row[1], (row[2] or "").strip().lower())
        for row in db.query(Institution.district_id, Institution.institution_type_id, Institution.name).all()
    }

    inserted = 0
    skipped = 0
    batch: List[Dict[str, Any]] = []
    now = datetime.utcnow()

    for rec in csv.DictReader(io.StringIO(text)):
        iti_name = normalize_optional_text(rec.get("iti_name"))
        iti_code = normalize_optional_text(rec.get("iti_code"))
        raw_dist = normalize_optional_text(rec.get("district"))
        slgd = (rec.get("state_lgd") or "").strip().lstrip("0")
        raw_state = normalize_optional_text(rec.get("state"))

        if not iti_name or not raw_dist:
            skipped += 1
            continue

        dist_clean = clean_district_token(raw_dist)
        dist_key_raw = dist_clean.lower()

        # Prefer raw_state when it matches a real state & resolves the district (avoids dirty state_lgd rows in CSV)
        state_row = None
        dist_row = None
        if raw_state:
            canon_state = STATE_ALIASES.get(raw_state.lower(), raw_state)
            cand_state = states_by_name.get(canon_state.lower())
            if cand_state:
                skey = cand_state.name.strip().lower()
                mapped = ITI_DISTRICT_ALIASES.get((skey, dist_key_raw))
                cand_dist = districts_by_key.get((cand_state.id, (mapped or dist_key_raw).lower()))
                if cand_dist:
                    state_row = cand_state
                    dist_row = cand_dist

        if not state_row:
            state_row = states_by_lgd.get(slgd)
            if not state_row and raw_state:
                canon_state = STATE_ALIASES.get(raw_state.lower(), raw_state)
                state_row = states_by_name.get(canon_state.lower())
        if not state_row:
            skipped += 1
            continue

        if not dist_row:
            state_key = state_row.name.strip().lower()
            cross = CROSS_STATE_DISTRICT_ALIASES.get((state_key, dist_key_raw))
            if cross:
                state_row = states_by_name.get(cross[0].lower()) or state_row
                dist_row = districts_by_key.get((state_row.id, cross[1].lower()))
            else:
                mapped_dist_name = ITI_DISTRICT_ALIASES.get((state_key, dist_key_raw))
                dist_row = (
                    districts_by_key.get((state_row.id, mapped_dist_name.lower()))
                    if mapped_dist_name
                    else districts_by_key.get((state_row.id, dist_key_raw))
                )
        if not dist_row:
            skipped += 1
            continue

        code_upper = iti_code.upper() if iti_code else None
        norm_key = (dist_row.id, iti_type.id, iti_name.lower())
        if (code_upper and code_upper in existing_codes) or norm_key in existing_keys:
            skipped += 1
            continue

        if code_upper:
            existing_codes.add(code_upper)
        existing_keys.add(norm_key)

        tcode = (rec.get("type_code") or "").strip().upper()
        mgmt = "Government ITI" if tcode == "G" else ("Private ITI" if tcode == "P" else None)

        batch.append({
            "name": iti_name,
            "address": f"{dist_row.name}, {state_row.name}",
            "district_id": dist_row.id,
            "institution_type_id": iti_type.id,
            "aishe_code": iti_code,
            "website": None,
            "management_type": mgmt,
            "established_year": None,
            "location_type": None,
            "data_source": NCVT_DATA_SOURCE_LABEL,
            "created_at": now,
            "updated_at": now,
        })
        inserted += 1

        if len(batch) >= 4000:
            db.bulk_insert_mappings(Institution, batch)
            db.commit()
            batch.clear()

    if batch:
        db.bulk_insert_mappings(Institution, batch)
        db.commit()

    return {
        "itis_inserted": inserted,
        "itis_skipped": skipped,
        "total_institutions": db.query(func.count(Institution.id)).scalar() or 0,
    }


def sync_colleges_directory_release(
    db: Session,
    csv_path: Optional[str] = None,
    fetch_remote: bool = True,
) -> Dict[str, Any]:
    """Ingest missing colleges from the india-colleges-2026-12 AISHE release and enrich blank metadata."""
    import csv
    import io

    sync_geography_and_types(db)

    if csv_path and os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as f:
            text = f.read()
    elif fetch_remote:
        req = urllib.request.Request(COLLEGE_DIRECTORY_CSV_URL, headers={"User-Agent": "ODAIHUB-Directory/1.0"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            text = resp.read().decode("utf-8")
    else:
        return {"inserted": 0, "updated": 0, "skipped": 0}

    states = db.query(State).all()
    states_by_lgd = {(s.lgd_code or "").lstrip("0"): s for s in states if s.lgd_code}
    states_by_name = {s.name.strip().lower(): s for s in states}
    districts_by_key = {(d.state_id, d.name.strip().lower()): d for d in db.query(District).all()}
    districts_by_lgd = {(d.lgd_code or "").lstrip("0"): d for d in db.query(District).all() if d.lgd_code}
    dist_to_state = {d.id: d.state_id for d in db.query(District.id, District.state_id).all()}
    types_by_key = {t.name.strip().lower(): t for t in db.query(InstitutionType).all()}

    def _norm(s: Optional[str]) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", (s or "").lower())).strip()

    by_code: Dict[str, Institution] = {}
    by_dist_norm: Dict[tuple, Institution] = {}
    by_state_norm: Dict[tuple, Institution] = {}
    for inst in db.query(Institution).all():
        if inst.aishe_code:
            by_code[inst.aishe_code.strip().upper()] = inst
        nk = _norm(inst.name)
        if nk:
            by_dist_norm.setdefault((inst.district_id, nk), inst)
            sid = dist_to_state.get(inst.district_id)
            if sid:
                by_state_norm.setdefault((sid, nk), inst)

    inserted = 0
    updated = 0
    skipped = 0
    batch: List[Dict[str, Any]] = []
    now = datetime.utcnow()

    for rec in csv.DictReader(io.StringIO(text)):
        name = normalize_optional_text(rec.get("college"))
        code = normalize_optional_text(rec.get("aishe_code"))
        raw_state = normalize_optional_text(rec.get("state"))
        raw_dist = clean_district_token(rec.get("district"))
        slgd = (rec.get("state_lgd") or "").strip().lstrip("0")
        dlgd = (rec.get("dist_lgd") or "").strip().lstrip("0")

        if not name:
            skipped += 1
            continue

        state_row = states_by_lgd.get(slgd)
        if not state_row and raw_state:
            canon = STATE_ALIASES.get(raw_state.lower(), raw_state)
            state_row = states_by_name.get(canon.lower())
        if not state_row:
            skipped += 1
            continue

        dist_row = districts_by_lgd.get(dlgd)
        if dist_row and dist_row.state_id != state_row.id:
            dist_row = None
        if not dist_row and raw_dist:
            skey = state_row.name.strip().lower()
            dlow = raw_dist.lower()
            mapped = ITI_DISTRICT_ALIASES.get((skey, dlow))
            dist_row = districts_by_key.get((state_row.id, (mapped or dlow).lower()))
        if not dist_row:
            skipped += 1
            continue

        code_up = code.upper() if code else None
        nk = _norm(name)
        existing = (
            (by_code.get(code_up) if code_up else None)
            or by_dist_norm.get((dist_row.id, nk))
            or by_state_norm.get((state_row.id, nk))
        )

        affiliated = normalize_optional_text(rec.get("affiliated_to"))
        mgmt = normalize_optional_text(rec.get("management"))
        est = clean_year(rec.get("established"))
        loc_type = normalize_optional_text(rec.get("location"))
        city = normalize_optional_text(rec.get("city"))
        pincode = normalize_optional_text(rec.get("pincode"))
        addr_parts = [p for p in [city, dist_row.name, state_row.name, pincode] if p]
        address = ", ".join(dict.fromkeys(addr_parts)) if addr_parts else None

        if existing is True:
            skipped += 1
            continue

        if existing:
            changed = False
            if affiliated and not existing.affiliating_university:
                existing.affiliating_university = affiliated[:300]
                changed = True
            if mgmt and not existing.management_type:
                existing.management_type = mgmt
                changed = True
            if est and not existing.established_year:
                existing.established_year = est
                changed = True
            if loc_type and not existing.location_type:
                existing.location_type = loc_type
                changed = True
            if address and not existing.address:
                existing.address = address[:500]
                changed = True
            if changed:
                updated += 1
            else:
                skipped += 1
            continue

        raw_type = normalize_optional_text(rec.get("college_type")) or "Affiliated College"
        type_row = types_by_key.get(raw_type.lower())
        if not type_row:
            type_row = InstitutionType(name=raw_type, category="College", regulatory_body="AISHE")
            db.add(type_row)
            db.flush()
            types_by_key[raw_type.lower()] = type_row

        if code_up:
            by_code[code_up] = True
        by_dist_norm[(dist_row.id, nk)] = True
        by_state_norm[(state_row.id, nk)] = True

        batch.append({
            "name": name,
            "address": address[:500] if address else None,
            "district_id": dist_row.id,
            "institution_type_id": type_row.id,
            "aishe_code": code,
            "affiliating_university": affiliated[:300] if affiliated else None,
            "management_type": mgmt,
            "established_year": est,
            "location_type": loc_type,
            "data_source": OFFICIAL_DATA_SOURCE_LABEL,
            "created_at": now,
            "updated_at": now,
        })
        inserted += 1
        if len(batch) >= 2000:
            db.bulk_insert_mappings(Institution, batch)
            db.commit()
            batch.clear()

    if batch:
        db.bulk_insert_mappings(Institution, batch)
    db.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total_institutions": db.query(func.count(Institution.id)).scalar() or 0,
    }


def get_directory_sources_status(db: Session) -> Dict[str, Any]:
    states_count = db.query(func.count(State.id)).filter(
        (State.is_union_territory == False) | (State.is_union_territory.is_(None))
    ).scalar() or 0
    ut_count = db.query(func.count(State.id)).filter(State.is_union_territory == True).scalar() or 0
    districts_count = db.query(func.count(District.id)).scalar() or 0
    types_count = db.query(func.count(InstitutionType.id)).scalar() or 0
    institutions_count = db.query(func.count(Institution.id)).scalar() or 0
    aishe_count = db.query(func.count(Institution.id)).filter(Institution.aishe_code.isnot(None)).scalar() or 0

    cat_rows = (
        db.query(
            func.coalesce(InstitutionType.category, "Other"),
            func.count(Institution.id),
        )
        .outerjoin(Institution, Institution.institution_type_id == InstitutionType.id)
        .group_by(func.coalesce(InstitutionType.category, "Other"))
        .order_by(func.count(Institution.id).desc())
        .all()
    )

    return {
        "states_count": states_count,
        "union_territories_count": ut_count,
        "total_regions": states_count + ut_count,
        "districts_count": districts_count,
        "institution_types_count": types_count,
        "institutions_count": institutions_count,
        "aishe_verified_count": aishe_count,
        "categories": [{"name": c, "count": cnt} for c, cnt in cat_rows],
        "sources": [
            {
                "name": "Local Government Directory (LGD)",
                "authority": "Ministry of Panchayati Raj, Govt. of India",
                "url": "https://lgdirectory.gov.in/",
                "scope": "28 States, 8 Union Territories & official Districts",
            },
            {
                "name": "AISHE Directory",
                "authority": "Ministry of Education, Govt. of India",
                "url": "https://aishe.gov.in/",
                "scope": "Universities, Colleges, Stand-Alone Technical/Nursing/Teacher Training & R&D Institutes",
            },
            {
                "name": "NCVT / DGT ITI Directory",
                "authority": "Ministry of Skill Development & Entrepreneurship, Govt. of India",
                "url": "https://dgt.gov.in/itigrading/",
                "scope": "Industrial Training Institutes (Government & Private ITIs) across India",
            },
        ],
    }
