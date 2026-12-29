"""Dashboard, calendar, attendance, search, reports and the audit log."""
import csv
import io
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from app.models import od as m
from app.models.marketing import ContentItem
from app.models.work import WorkTask
from app.routers.od_projects import involved
from app.routers.od_records import _bad, _deny, current, names_of, serialise, visible
from app.services.marketing_access import marketing_rights
from app.services.od_access import Who, audit
from app.services.od_modules import MODULES

router = APIRouter(prefix="/os", tags=["OD OS home"])


def _day(value):
    try:
        return date.fromisoformat(value) if value else date.today()
    except ValueError:
        _bad("Use a date like 2027-01-31")


def _my_tasks(who):
    return who.db.query(WorkTask).filter(WorkTask.assignee_id == who.user.id, WorkTask.status != "done")


def _attendance(a):
    return {"day": a.day, "username": a.user.username, "check_in": a.check_in.isoformat() + "Z",
            "check_out": a.check_out.isoformat() + "Z" if a.check_out else None, "note": a.note}


@router.get("/home")
def home(today: str = None, who: Who = Depends(current)):
    day, names = _day(today), names_of(who.db)
    tasks = _my_tasks(who).order_by(WorkTask.due_date.is_(None), WorkTask.due_date).all()
    meetings = sorted((r for r in visible(who, "meeting") if r.status == "planned" and r.data["date"][:10] >= day.isoformat()),
                      key=lambda r: r.data["date"])[:5]
    pending = 0
    for kind, spec in MODULES.items():
        if spec["pending"]:
            pending += sum(1 for r in visible(who, kind) if r.status == spec["pending"]
                           and any(x in serialise(who, r, names)["moves"] for x in ("approved", "published")))
    mine = who.db.query(m.Attendance).filter_by(user_id=who.user.id, day=day).first()
    return {
        "staff": who.staff,
        "tasks": [{"id": t.id, "title": t.title, "due_date": t.due_date, "priority": t.priority, "status": t.status}
                  for t in tasks[:8]],
        "open_tasks": len(tasks), "overdue": sum(1 for t in tasks if t.due_date and t.due_date < day),
        "approvals": pending,
        "projects": sum(1 for p in who.db.query(m.Project) if p.status in ("planning", "active") and involved(who, p)),
        "announcements": [serialise(who, r, names) for r in visible(who, "announcement")[:5]],
        "meetings": [serialise(who, r, names) for r in meetings],
        "attendance": _attendance(mine) if mine else None,
    }


@router.post("/attendance/check-in")
def check_in(today: str = None, who: Who = Depends(current)):
    if not who.staff:
        _deny()
    day = _day(today)
    if abs((day - date.today()).days) > 1:
        _bad("You can only check in for today.")
    if who.db.query(m.Attendance).filter_by(user_id=who.user.id, day=day).first():
        _bad("You have already checked in today.")
    who.db.add(m.Attendance(user_id=who.user.id, day=day, check_in=datetime.utcnow()))
    who.db.commit()
    return {"ok": True}


@router.post("/attendance/check-out")
def check_out(who: Who = Depends(current)):
    row = (who.db.query(m.Attendance).filter(m.Attendance.user_id == who.user.id, m.Attendance.check_out.is_(None),
                                             m.Attendance.check_in > datetime.utcnow() - timedelta(hours=24))
           .order_by(m.Attendance.id.desc()).first())
    if not row:
        _bad("Check in first.")
    row.check_out = datetime.utcnow()
    who.db.commit()
    return {"ok": True}


def _attendance_rows(who, month):
    start = _day((month or date.today().strftime("%Y-%m")) + "-01")
    end = (start + timedelta(days=32)).replace(day=1)
    query = who.db.query(m.Attendance).filter(m.Attendance.day >= start, m.Attendance.day < end)
    if not who.has("hr.manage"):
        query = query.filter(m.Attendance.user_id == who.user.id)
    return [_attendance(a) for a in query.order_by(m.Attendance.day.desc(), m.Attendance.id.desc())]


@router.get("/attendance")
def attendance(month: str = None, who: Who = Depends(current)):
    return _attendance_rows(who, month)


@router.get("/calendar")
def calendar(month: str, who: Who = Depends(current)):
    start = _day(month + "-01")
    end = (start + timedelta(days=32)).replace(day=1)
    first, last = start.isoformat(), end.isoformat()
    events = []

    def add(when, kind, title, link):
        if when and first <= str(when) < last:
            events.append({"date": str(when)[:10], "type": kind, "title": title, "link": link})

    for r in visible(who, "meeting"):
        if r.status != "cancelled":
            add(r.data.get("date"), "Meeting", r.title, "/os/m/meeting")
    for r in visible(who, "holiday"):
        add(r.data.get("date"), "Holiday", r.title, "/os/m/holiday")
    for r in visible(who, "assignment"):
        add(r.data.get("date"), "Due", r.title, "/os/m/assignment")
    for r in visible(who, "leave"):
        if r.status == "approved":
            day, until = _day(r.data["date"]), _day(r.data["end"])
            while day <= until and day < end:
                add(day, "Leave", names_of(who.db).get(r.created_by_id, "Someone"), "/os/m/leave")
                day += timedelta(days=1)
    for t in _my_tasks(who):
        add(t.due_date, "Task", t.title, "/work?tab=mine")
    for p in who.db.query(m.Project):
        if involved(who, p):
            add(p.due_date, "Deadline", p.name, f"/os/projects/{p.id}")
            for x in p.milestones:
                add(x.due_date, "Milestone", f"{p.key}: {x.title}", f"/os/projects/{p.id}")
    if marketing_rights(who.db, who.user):
        for c in who.db.query(ContentItem).filter(ContentItem.publish_at.isnot(None)):
            add(c.publish_at.date(), "Post", c.title, f"/marketing?item={c.id}")
    return sorted(events, key=lambda e: e["date"])


@router.get("/search")
def search(q: str, who: Who = Depends(current)):
    needle = q.strip().lower()
    if len(needle) < 2:
        return []
    out = []
    for kind, spec in MODULES.items():
        for r in visible(who, kind):
            text = " ".join(str(v.get("name") if isinstance(v, dict) else v) for v in r.data.values()).lower()
            if needle in text:
                out.append({"type": spec["label"], "title": r.title, "link": f"/os/m/{kind}"})
    for p in who.db.query(m.Project):
        if involved(who, p):
            if needle in f"{p.name} {p.key} {p.description or ''}".lower():
                out.append({"type": "Project", "title": p.name, "link": f"/os/projects/{p.id}"})
            out += [{"type": "Project task", "title": f"{p.key}-{c.number} {c.task.title}", "link": f"/os/projects/{p.id}"}
                    for c in p.cards if needle in f"{p.key}-{c.number} {c.task.title}".lower()]
    if marketing_rights(who.db, who.user):
        out += [{"type": "Content", "title": c.title, "link": f"/marketing?item={c.id}"}
                for c in who.db.query(ContentItem) if needle in c.title.lower()]
    return out[:100]


def _cell(value):
    text = "" if value is None else str(value.get("name") if isinstance(value, dict) else value)
    # a leading = + - @ would be run as a formula by a spreadsheet
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("/export/{kind}")
def export(kind: str, month: str = None, who: Who = Depends(current)):
    out = io.StringIO()
    writer = csv.writer(out)
    if kind == "attendance":
        writer.writerow(["Day", "Person", "Check in (UTC)", "Check out (UTC)"])
        for a in _attendance_rows(who, month):
            writer.writerow([_cell(a[k]) for k in ("day", "username", "check_in", "check_out")])
    elif kind in MODULES:
        fields, names = MODULES[kind]["fields"], names_of(who.db)
        writer.writerow([f["label"] for f in fields] + ["Status", "Added by"])
        for r in visible(who, kind):
            item = serialise(who, r, names)
            writer.writerow([_cell(item["labels"].get(f["key"], r.data.get(f["key"]))) for f in fields]
                            + [r.status, _cell(item["by"])])
    else:
        raise HTTPException(status_code=404, detail="No such report")
    audit(who.db, who.user, f"Exported {kind}", kind)
    who.db.commit()
    return Response("\ufeff" + out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'})


@router.get("/reports")
def reports(who: Who = Depends(current)):
    if not who.staff:
        _deny()
    cards = []
    projects = [p for p in who.db.query(m.Project) if involved(who, p)]
    cards.append({"title": "Projects", "rows": [
        [p.name, f"{sum(c.board_column == 'completed' for c in p.cards)} of {len(p.cards)} tasks done"] for p in projects]})
    if who.has("tasks.view_team") or who.has("projects.manage"):
        load = {}
        for t in who.db.query(WorkTask).filter(WorkTask.status != "done", WorkTask.assignee_id.isnot(None)):
            load[t.assignee_id] = load.get(t.assignee_id, 0) + 1
        names = names_of(who.db)
        cards.append({"title": "Open tasks per person", "rows": sorted(([names.get(k), v] for k, v in load.items()), key=lambda r: -r[1])})
    if who.has("finance.manage"):
        total = lambda kind, states=None: sum(r.data.get("amount", 0) for r in visible(who, kind, 100000)
                                              if states is None or r.status in states)
        income, spent = total("revenue") + total("fee", ["paid"]), total("expense", ["approved", "paid"])
        cards.append({"title": "Money (₹)", "rows": [["Revenue and paid fees", income], ["Approved expenses", spent],
                                                     ["Balance", income - spent], ["Fees still due", total("fee", ["due"])]]})
    if who.has("learning.manage"):
        cards.append({"title": "Learning and internships", "rows": [
            ["Courses", len(visible(who, "course"))], ["Students enrolled", sum(r.status == "enrolled" for r in visible(who, "enrolment"))],
            ["Active interns", sum(r.status == "active" for r in visible(who, "internship"))],
            ["Applications waiting", sum(r.status == "applied" for r in visible(who, "application"))]]})
    if marketing_rights(who.db, who.user):
        counts = {}
        for c in who.db.query(ContentItem):
            counts[c.status] = counts.get(c.status, 0) + 1
        cards.append({"title": "Marketing content", "rows": sorted(counts.items())})
    return cards


@router.get("/audit")
def audit_log(who: Who = Depends(current)):
    if not who.admin:
        _deny()
    rows = who.db.query(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(300)
    return [{"at": a.created_at.isoformat() + "Z", "by": a.user.username if a.user else "System", "action": a.action}
            for a in rows]
