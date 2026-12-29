"""Student portal, document versions, social statistics, GitHub, and acting on an AI draft."""
import csv
import io
import json
import os
import re
import secrets
import urllib.error
import urllib.request
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field

from app.models.blog_post import BlogPost
from app.models.marketing import ContentItem
from app.models.od import Record
from app.models.od_extra import ContentStat
from app.models.user import User
from app.routers import od_records as records
from app.routers.od_ai import _claim, _job
from app.routers.od_records import _bad, _deny, current
from app.services import mailer
from app.services.marketing_access import marketing_rights
from app.services.od_access import Who, audit, notify

router = APIRouter(prefix="/os", tags=["OD OS more"])


@router.get("/portal")
def portal(who: Who = Depends(current)):
    """A student's own classes, material, work and results."""
    names = records.names_of(who.db)
    mine = records.enrolled_batches(who)
    show = lambda kind, keep: [records.serialise(who, r, names) for r in records.visible(who, kind) if keep(r)]
    own = lambda r: r.data.get("person") == who.user.id
    return {
        "batches": show("batch", lambda r: r.id in mine),
        "materials": show("document", lambda r: r.data.get("batch") in mine),
        "assignments": show("assignment", lambda r: r.data.get("batch") in mine),
        "submissions": show("submission", lambda r: r.created_by_id == who.user.id),
        "grades": show("grade", own), "certificates": show("certificate", own),
        "tickets": show("ticket", lambda r: r.created_by_id == who.user.id),
    }


@router.get("/records/item/{record_id}/versions/{number}")
def old_version(record_id: int, number: int, who: Who = Depends(current)):
    versions = records._get(who, record_id).data.get("_versions") or []
    if not 0 <= number < len(versions):
        raise HTTPException(status_code=404, detail="Version not found")
    value = versions[number]
    if not records.TOKEN.match(value.get("token", "")) or not os.path.isfile(records._path(value["token"])):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(records._path(value["token"]), filename=value["name"], media_type="application/octet-stream")


# ---------------------------------------------------------------- social statistics

def marketer(who: Who = Depends(current)) -> Who:
    if not marketing_rights(who.db, who.user):
        _deny("Your role doesn't include marketing.")
    return who


class StatIn(BaseModel):
    content_id: int
    day: date
    views: int = Field(0, ge=0)
    likes: int = Field(0, ge=0)
    comments: int = Field(0, ge=0)
    shares: int = Field(0, ge=0)


def _save_stat(who, body: StatIn):
    row = who.db.query(ContentStat).filter_by(content_id=body.content_id, day=body.day).first() or ContentStat(
        content_id=body.content_id, day=body.day)
    row.views, row.likes, row.comments, row.shares = body.views, body.likes, body.comments, body.shares
    who.db.add(row)
    who.db.flush()


@router.get("/social")
def social(who: Who = Depends(marketer)):
    latest = {}
    for s in who.db.query(ContentStat).order_by(ContentStat.day):   # platforms report running totals
        latest[s.content_id] = s
    items = who.db.query(ContentItem).filter(ContentItem.status == "published").order_by(ContentItem.id.desc()).limit(200)
    return [{"id": c.id, "title": c.title, "brand": c.brand.name, "platform": c.platform, "url": c.published_url,
             **({k: getattr(latest[c.id], k) for k in ("day", "views", "likes", "comments", "shares")} if c.id in latest else {})}
            for c in items]


@router.post("/social/stats", status_code=201)
def add_stat(body: StatIn, who: Who = Depends(marketer)):
    if not who.db.get(ContentItem, body.content_id):
        _bad("No such post.")
    _save_stat(who, body)
    who.db.commit()
    return {"ok": True}


@router.post("/social/import")
def import_stats(file: UploadFile = File(...), who: Who = Depends(marketer)):
    """CSV with a header: url (or title), date, views, likes, comments, shares."""
    raw = file.file.read(2_000_001)
    if len(raw) > 2_000_000:
        _bad("The file is too large.")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace")))
    done, skipped = 0, []
    for number, row in enumerate(rows, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if isinstance(v, str)}
        item = (who.db.query(ContentItem).filter(ContentItem.published_url == row["url"]).first() if row.get("url")
                else who.db.query(ContentItem).filter(ContentItem.title == row.get("title", "")).first())
        try:
            if not item:
                raise ValueError
            _save_stat(who, StatIn(content_id=item.id, day=row.get("date"),
                                   **{k: int(row.get(k) or 0) for k in ("views", "likes", "comments", "shares")}))
            done += 1
        except ValueError:
            skipped.append(number)
    who.db.commit()
    return {"imported": done, "skipped_lines": skipped[:50]}


# ---------------------------------------------------------------- GitHub (only the repositories you list)

def _repos():
    return [r.strip() for r in os.getenv("GITHUB_REPOS", "").split(",") if re.fullmatch(r"[\w.-]+/[\w.-]+", r.strip())]


def _github(path, accept="application/vnd.github+json", body=None):
    request = urllib.request.Request("https://api.github.com" + path, json.dumps(body).encode() if body else None, {
        "Accept": accept, "Authorization": f"Bearer {os.getenv('GITHUB_TOKEN', '')}", "User-Agent": "od-os",
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"GitHub refused the request ({error.code}).")
    except OSError:
        raise HTTPException(status_code=502, detail="GitHub can't be reached.")


def developer(who: Who = Depends(current)) -> Who:
    if not who.has("projects.manage"):
        _deny("Only project managers can use the GitHub connection.")
    return who


def _repo(repo):
    if not os.getenv("GITHUB_TOKEN"):
        _bad("GitHub isn't connected. Set GITHUB_TOKEN and GITHUB_REPOS on the server.")
    if repo not in _repos():
        _deny("That repository isn't on the allowed list.")


@router.get("/github")
def github_status(who: Who = Depends(developer)):
    return {"connected": bool(os.getenv("GITHUB_TOKEN")), "repos": _repos()}


@router.get("/github/pull")
def pull_request(repo: str, number: int, who: Who = Depends(developer)):
    _repo(repo)
    info = json.loads(_github(f"/repos/{repo}/pulls/{number}"))
    checks = json.loads(_github(f"/repos/{repo}/commits/{info['head']['sha']}/check-runs")).get("check_runs", [])
    return {"title": info["title"], "state": info["state"], "files": info["changed_files"],
            "checks": [{"name": c["name"], "result": c.get("conclusion") or c["status"]} for c in checks],
            "diff": _github(f"/repos/{repo}/pulls/{number}", "application/vnd.github.v3.diff")[:6000]}


class CommentIn(BaseModel):
    repo: str
    number: int
    body: str = Field(min_length=1, max_length=8000)


@router.post("/github/comment", status_code=201)
def comment(body: CommentIn, who: Who = Depends(developer)):
    _repo(body.repo)
    _github(f"/repos/{body.repo}/issues/{body.number}/comments", body={"body": body.body})
    audit(who.db, who.user, f"Commented on {body.repo}#{body.number}")
    who.db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- acting on an AI draft, after confirmation

class BlogIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=20000)


@router.post("/ai/jobs/{job_id}/blog")
def to_blog(job_id: int, body: BlogIn, who: Who = Depends(current)):
    job = _job(who, job_id, owner=True)
    if who.user.role not in ("admin", "editor"):
        _deny("Only website editors can add blog posts.")
    _claim(who, job, "blog draft")
    slug = re.sub(r"[^a-z0-9]+", "-", body.title.lower()).strip("-")[:150] or "post"
    who.db.add(BlogPost(slug=f"{slug}-{secrets.token_hex(3)}", title=body.title, body=body.text, status="draft"))
    audit(who.db, who.user, f"Added a blog draft: {body.title}", "ai", job.id)
    who.db.commit()
    return {"ok": True}


class MailIn(BaseModel):
    to: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=20000)


@router.post("/ai/jobs/{job_id}/email")
def to_email(job_id: int, body: MailIn, who: Who = Depends(current)):
    job = _job(who, job_id, owner=True)
    if not (who.admin or "marketing.manage" in marketing_rights(who.db, who.user)):
        _deny("Only the administrator or a marketing manager can send email from OD OS.")
    if not mailer.configured():
        _bad("No mail server is set up.")
    _claim(who, job, "email")
    mailer.queue(who.db, body.to, body.subject, body.text)
    audit(who.db, who.user, f"Sent an email to {body.to}", "ai", job.id)
    who.db.commit()
    return {"ok": True}


class ClassIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    batch: int
    text: str = Field(min_length=1, max_length=20000)
    due: Optional[date] = None


@router.post("/ai/jobs/{job_id}/assignment")
def to_class(job_id: int, body: ClassIn, who: Who = Depends(current)):
    job = _job(who, job_id, owner=True)
    if not who.has("learning.manage"):
        _deny()
    batch = who.db.get(Record, body.batch)
    if not batch or batch.kind != "batch":
        _bad("Choose a batch.")
    _claim(who, job, "class assignment")
    data = {"title": body.title, "type": "Quiz" if job.skill == "quiz" else "Assignment", "batch": batch.id,
            "details": body.text, **({"date": body.due.isoformat()} if body.due else {})}
    who.db.add(Record(kind="assignment", title=body.title, status="", data=data, created_by_id=who.user.id))
    students = [r.data.get("person") for r in who.db.query(Record).filter(Record.kind == "enrolment")
                if r.data.get("batch") == batch.id and r.status == "enrolled"]
    notify(who.db, who.user, students, f"posted an assignment: {body.title}", "/os/portal")
    who.db.commit()
    return {"ok": True}


class DecisionIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field("", max_length=20000)
    owner: Optional[int] = None
    follow_up: Optional[date] = None


@router.post("/ai/jobs/{job_id}/decision")
def to_decision(job_id: int, body: DecisionIn, who: Who = Depends(current)):
    job = _job(who, job_id, owner=True)
    if not who.has("founder.assistant"):
        _deny()
    if body.owner and not who.db.get(User, body.owner):
        _bad("Choose a person.")
    _claim(who, job, "decision")
    data = {"title": body.title, "notes": body.text}
    if body.owner:
        data["person"] = body.owner
    if body.follow_up:
        data["date"] = body.follow_up.isoformat()
    who.db.add(Record(kind="decision", title=body.title, status="open", data=data, created_by_id=who.user.id))
    notify(who.db, who.user, [body.owner], f"made you owner of a decision: {body.title}", "/os/m/decision")
    who.db.commit()
    return {"ok": True}
