"""One set of endpoints for every module in services/od_modules.py, plus files and approvals."""
import os
import re
import uuid
from datetime import date, datetime
from typing import Any, Dict
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.od import Record
from app.models.user import User
from app.services.od_access import Who, audit, holders, notify
from app.services.od_modules import MODULES, OFFBOARDING, ONBOARDING
from app.utils.auth_utils import get_current_user

router = APIRouter(prefix="/os", tags=["OD OS modules"])

FILES_DIR = os.getenv("OD_FILES_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "private_files")
FILE_TYPES = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt", ".md",
              ".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".mp4"}
MAX_FILE = 20 * 1024 * 1024
TOKEN = re.compile(r"^[0-9a-f]{32}\.[a-z0-9]{1,5}$")


def current(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Who:
    return Who(db, user)


def _deny(message="You don't have permission to do that."):
    raise HTTPException(status_code=403, detail=message)


def _bad(message):
    raise HTTPException(status_code=400, detail=message)


def _module(kind):
    if kind not in MODULES:
        raise HTTPException(status_code=404, detail="No such module")
    return MODULES[kind]


def _people_in(spec, data):
    return {data.get(f["key"]) for f in spec["fields"] if f["type"] == "person"} - {None}


def enrolled_batches(who: Who) -> set:
    """The class batches this person studies in."""
    if not hasattr(who, "_batches"):
        who._batches = {r.data.get("batch") for r in who.db.query(Record).filter(Record.kind == "enrolment")
                        if r.data.get("person") == who.user.id and r.status != "dropped"}
    return who._batches


def can_add(who: Who, kind: str) -> bool:
    rule = MODULES[kind]["add"]
    if rule == "anyone":
        return who.staff or bool(enrolled_batches(who))
    if rule == "student":
        return bool(enrolled_batches(who))
    return who.has(rule)


def can_see(who: Who, record: Record) -> bool:
    spec = MODULES[record.kind]
    if who.has(spec["manage"]) or record.created_by_id == who.user.id or who.user.id in _people_in(spec, record.data):
        return True
    kind, data = record.kind, record.data
    if kind in ("batch", "assignment", "course") and enrolled_batches(who):
        batches = enrolled_batches(who)
        if (kind == "batch" and record.id in batches) or (kind == "assignment" and data.get("batch") in batches):
            return True
        if kind == "course" and any((who.db.get(Record, b) and who.db.get(Record, b).data.get("course")) == record.id for b in batches):
            return True
    if kind == "document":
        if who.user.id in data.get("shared", []) or data.get("batch") in enrolled_batches(who):
            return True
        if data.get("access") == "Only selected people":
            return False
    if kind == "course" and record.status != "published":
        return False
    return who.has(spec["see"])


def can_edit(who: Who, record: Record) -> bool:
    spec = MODULES[record.kind]
    if who.has(spec["manage"]):
        return True
    # your own entry, until somebody has acted on it
    return record.created_by_id == who.user.id and record.status in (spec["initial"], "changes")


def allowed_moves(who: Who, record: Record) -> list:
    spec = MODULES[record.kind]
    mine = record.created_by_id == who.user.id
    named = who.user.id in _people_in(spec, record.data)
    out = []
    for target, (sources, rule) in spec["moves"].items():
        if record.status not in sources:
            continue
        manages = who.has(spec["manage"])
        ok = {
            "manage": manages,
            "owner": mine or manages,
            "people": mine or named or manages,
            # nobody decides their own request, apart from the admin
            "decide": (manages or who.has("approvals.decide")) and (who.admin or not (mine or named)),
        }[rule]
        if ok:
            out.append(target)
    return out


def _stale(db, record) -> bool:
    """A Ciinzo document not touched since the newest release may describe an old version."""
    if record.kind != "document" or (record.data.get("folder") or "").lower() != "ciinzo":
        return False
    latest = max((r.data.get("date", "") for r in db.query(Record).filter(Record.kind == "release")), default="")
    return bool(latest) and record.updated_at.date().isoformat() < latest


def serialise(who: Who, record: Record, names: dict) -> dict:
    spec = MODULES[record.kind]
    labels = {}
    for f in spec["fields"]:
        value = record.data.get(f["key"])
        if value and f["type"] == "person":
            labels[f["key"]] = names.get(value, "someone who left")
        elif value and f["type"] == "people":
            labels[f["key"]] = ", ".join(names.get(v, "someone who left") for v in value)
        elif value and f["type"].startswith("record:"):
            other = who.db.get(Record, value)
            labels[f["key"]] = other.title if other else "(deleted)"
    return {"id": record.id, "kind": record.kind, "title": record.title, "status": record.status,
            "data": record.data, "labels": labels, "by": names.get(record.created_by_id),
            "created_at": record.created_at.isoformat() + "Z", "can_edit": can_edit(who, record),
            "can_delete": who.has(spec["manage"]) or can_edit(who, record) and record.created_by_id == who.user.id,
            "moves": allowed_moves(who, record), "stale": _stale(who.db, record)}


def names_of(db):
    return dict(db.query(User.id, User.username))


def visible(who: Who, kind: str, limit=2000):
    rows = who.db.query(Record).filter(Record.kind == kind).order_by(Record.id.desc()).limit(limit)
    return [r for r in rows if can_see(who, r)]


def _clean(who: Who, spec, data: dict, old: dict) -> dict:
    out = {}
    for f in spec["fields"]:
        key, type_, value = f["key"], f["type"], data.get(f["key"])
        if f.get("manage") and not who.has(spec["manage"]):
            if old.get(key) not in (None, ""):
                out[key] = old[key]        # only staff set scores and replies
            continue
        if isinstance(value, str):
            value = value.strip()
        if value in (None, "", []):
            if f["required"]:
                _bad(f"{f['label']} is needed.")
            continue
        try:
            if type_ == "number":
                value = float(value)
                if not 0 <= value <= 1_000_000_000:
                    raise ValueError
                value = int(value) if value == int(value) else value
            elif type_ == "date":
                value = date.fromisoformat(value).isoformat()
            elif type_ == "datetime":
                value = datetime.fromisoformat(value).replace(tzinfo=None).isoformat(timespec="minutes")
            elif type_ == "person":
                value = int(value)
                if not who.db.get(User, value):
                    raise ValueError
            elif type_ == "people":
                value = sorted({int(v) for v in value})[:200]
                if any(not who.db.get(User, v) for v in value):
                    raise ValueError
            elif type_.startswith("record:"):
                value = int(value)
                other = who.db.get(Record, value)
                if not other or other.kind != type_.split(":")[1] or not can_see(who, other):
                    raise ValueError
            elif type_ == "select":
                if value not in f["options"]:
                    raise ValueError
            elif type_ == "link":
                parsed = urlparse(str(value))
                if parsed.scheme not in ("http", "https") or not parsed.netloc or len(value) > 500:
                    raise ValueError
            elif type_ == "file":
                token = value.get("token", "")
                # a new file must be one this person uploaded; an unchanged one is kept as it is
                if value != old.get(key) and not (TOKEN.match(token) and os.path.isfile(_path(token))
                                                  and _uploader(token) == who.user.id):
                    raise ValueError
                value = {"token": token, "name": str(value.get("name", "file"))[:150]}
            else:
                value = str(value)
                if len(value) > (20000 if type_ == "long" else 200):
                    _bad(f"{f['label']} is too long.")
        except (ValueError, TypeError, AttributeError):
            _bad(f"{f['label']} isn't valid.")
        out[key] = value
    if out.get("date") and out.get("end") and out["end"] < out["date"]:
        _bad("The end can't be before the start.")
    return out


class RecordIn(BaseModel):
    data: Dict[str, Any]


class MoveIn(BaseModel):
    status: str


@router.get("/modules")
def modules(who: Who = Depends(current)):
    out = {}
    for kind, spec in MODULES.items():
        add = can_add(who, kind)
        # a module is listed if you can use it, or something in it is about you
        if who.has(spec["see"]) or add or visible(who, kind, 200):
            out[kind] = {"section": spec["section"], "label": spec["label"], "fields": spec["fields"],
                         "statuses": spec["statuses"], "can_add": add,
                         "can_manage": who.has(spec["manage"])}
    people = [{"id": u.id, "username": u.username}
              for u in who.db.query(User).order_by(User.username) if u.is_approved] if who.staff else []
    return {"modules": out, "people": people, "staff": who.staff, "admin": who.admin, "permissions": sorted(who.perms)}


@router.get("/records/{kind}")
def list_records(kind: str, who: Who = Depends(current)):
    _module(kind)
    names = names_of(who.db)
    return [serialise(who, r, names) for r in visible(who, kind)]


def _get(who, record_id) -> Record:
    record = who.db.get(Record, record_id)
    if not record or record.kind not in MODULES or not can_see(who, record):
        raise HTTPException(status_code=404, detail="Not found")
    return record


@router.post("/records/{kind}", status_code=201)
def add_record(kind: str, body: RecordIn, who: Who = Depends(current)):
    spec = _module(kind)
    if not can_add(who, kind):
        _deny()
    data = _clean(who, spec, body.data, {})
    if kind == "onboarding" and not data.get("checklist"):
        data["checklist"] = ONBOARDING if data["type"] == "Onboarding" else OFFBOARDING
    record = Record(kind=kind, title=data["title"], status=spec["initial"], data=data, created_by_id=who.user.id)
    who.db.add(record)
    who.db.flush()
    link = f"/os/m/{kind}"
    if spec["notify_all"]:
        everyone = [u.id for u in who.db.query(User) if Who(who.db, u).staff]
        notify(who.db, who.user, everyone, f"announced: {record.title}", link)
    elif spec["pending"] and record.status == spec["pending"]:
        notify(who.db, who.user, holders(who.db, spec["manage"]), f"sent for approval: {record.title}", "/os/approvals")
    if kind in ("ticket", "submission"):
        notify(who.db, who.user, holders(who.db, spec["manage"]), f"sent: {record.title}", link)
    notify(who.db, who.user, _people_in(spec, data), f"added you to {spec['label'].lower()}: {record.title}", link)
    audit(who.db, who.user, f"Added {spec['label']}: {record.title}", kind, record.id)
    who.db.commit()
    return serialise(who, record, names_of(who.db))


@router.put("/records/item/{record_id}")
def edit_record(record_id: int, body: RecordIn, who: Who = Depends(current)):
    record = _get(who, record_id)
    spec = MODULES[record.kind]
    if not can_edit(who, record):
        _deny("This can't be changed any more.")
    old = record.data
    record.data = _clean(who, spec, body.data, old)
    versions = list(old.get("_versions") or [])
    if old.get("file") and old.get("file") != record.data.get("file"):
        versions.append(dict(old["file"], at=datetime.utcnow().isoformat() + "Z", by=who.user.username))
    if versions:
        record.data = dict(record.data, _versions=versions[-20:])
    record.title = record.data["title"]
    audit(who.db, who.user, f"Edited {spec['label']}: {record.title}", record.kind, record.id)
    who.db.commit()
    return serialise(who, record, names_of(who.db))


@router.post("/records/item/{record_id}/move")
def move_record(record_id: int, body: MoveIn, who: Who = Depends(current)):
    record = _get(who, record_id)
    spec = MODULES[record.kind]
    if body.status not in allowed_moves(who, record):
        _deny("You can't make that change.")
    record.status = body.status
    if body.status == spec["pending"]:
        notify(who.db, who.user, holders(who.db, spec["manage"]), f"sent for approval: {record.title}", "/os/approvals")
    else:
        notify(who.db, who.user, {record.created_by_id} | _people_in(spec, record.data),
               f"marked '{record.title}' {body.status}", f"/os/m/{record.kind}")
    audit(who.db, who.user, f"{spec['label']}: {record.title} -> {body.status}", record.kind, record.id)
    who.db.commit()
    return serialise(who, record, names_of(who.db))


@router.delete("/records/item/{record_id}", status_code=204)
def delete_record(record_id: int, who: Who = Depends(current)):
    record = _get(who, record_id)
    spec = MODULES[record.kind]
    if not (who.has(spec["manage"]) or can_edit(who, record) and record.created_by_id == who.user.id):
        _deny()
    used = [r for r in who.db.query(Record).filter(Record.kind != record.kind)
            if any(f["type"] == f"record:{record.kind}" and r.data.get(f["key"]) == record.id
                   for f in MODULES.get(r.kind, {}).get("fields", []))]
    if used:
        raise HTTPException(status_code=409, detail=f"Still used by {len(used)} other entries. Remove those first.")
    audit(who.db, who.user, f"Deleted {spec['label']}: {record.title}", record.kind, record.id)
    who.db.delete(record)
    who.db.commit()


@router.get("/approvals")
def approvals(who: Who = Depends(current)):
    names = names_of(who.db)
    waiting, mine = [], []
    for kind, spec in MODULES.items():
        if not spec["pending"]:
            continue
        for r in who.db.query(Record).filter(Record.kind == kind, Record.status.in_([spec["pending"], "changes"])):
            if not can_see(who, r):
                continue
            item = dict(serialise(who, r, names), label=spec["label"])
            if r.status == spec["pending"] and any(m in item["moves"] for m in ("approved", "published")):
                waiting.append(item)
            elif r.created_by_id == who.user.id:
                mine.append(item)
    return {"waiting": waiting, "mine": mine}


# ---------------------------------------------------------------- files: never served from a public folder

def _path(token):
    return os.path.join(FILES_DIR, token)


def _uploader(token):
    try:
        with open(_path(token) + ".owner", encoding="utf-8") as f:
            return int(f.read())
    except (OSError, ValueError):
        return None


@router.post("/files", status_code=201)
def upload(file: UploadFile = File(...), who: Who = Depends(current)):
    if not (who.staff or enrolled_batches(who)):
        _deny()
    name = os.path.basename(file.filename or "file")[-150:]
    extension = os.path.splitext(name)[1].lower()
    if extension not in FILE_TYPES:
        _bad("That kind of file isn't allowed.")
    content = file.file.read(MAX_FILE + 1)
    if len(content) > MAX_FILE:
        _bad("Files can be at most 20 MB.")
    os.makedirs(FILES_DIR, exist_ok=True)
    token = uuid.uuid4().hex + extension
    with open(_path(token), "wb") as f:
        f.write(content)
    with open(_path(token) + ".owner", "w", encoding="utf-8") as f:
        f.write(str(who.user.id))
    return {"token": token, "name": name}


@router.get("/records/item/{record_id}/file/{key}")
def download(record_id: int, key: str, who: Who = Depends(current)):
    value = _get(who, record_id).data.get(key)
    if not isinstance(value, dict) or not TOKEN.match(value.get("token", "")) or not os.path.isfile(_path(value["token"])):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(_path(value["token"]), filename=value["name"], media_type="application/octet-stream")
