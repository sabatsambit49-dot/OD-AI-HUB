"""Every number here is computed from tasks and their event log."""
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.daily_plan import DpPerson, DpPlan, DpTask, DpTaskEvent
from app.services.daily_plan import clock, plans


def _pct(part: int, whole: int):
    return round(100 * part / whole) if whole else None


def _completions(db: Session, person_ids, first: date, last: date) -> list:
    """(person_id, completed_at_utc, due_at) for tasks whose latest status is completed."""
    start = clock.to_utc(datetime.combine(first, time.min))
    end = clock.to_utc(datetime.combine(last + timedelta(days=1), time.min))
    ids = [r[0] for r in db.query(DpTaskEvent.task_id).join(DpTask, DpTask.id == DpTaskEvent.task_id)
           .filter(DpTaskEvent.kind == "completed", DpTaskEvent.at >= start, DpTaskEvent.at < end,
                   DpTask.person_id.in_(person_ids), DpTask.state == "published").distinct()]
    events = plans.latest_events(db, ids)
    out = []
    for task in db.query(DpTask).filter(DpTask.id.in_(ids)) if ids else []:
        status = events[task.id]["status"]
        if status.kind == "completed" and start <= status.at < end:
            out.append((task.person_id, status.at, task.due_at))
    return out


def _on_time(rows) -> dict:
    good = sum(1 for _, at, due in rows if at <= due)
    return {"completed": len(rows), "on_time": good, "on_time_pct": _pct(good, len(rows))}


def _people(db: Session, team_ids: list, person_id: int = None, since: date = None, until: date = None) -> list:
    """Current members, plus anyone who had tasks in these teams' plans during the period."""
    worked = db.query(DpTask.person_id).join(DpPlan).filter(
        DpPlan.team_id.in_(team_ids), DpPlan.date >= since, DpPlan.date <= until, DpTask.state == "published")
    query = db.query(DpPerson).filter(DpPerson.team_id.in_(team_ids) | DpPerson.id.in_(worked))
    if person_id:
        query = query.filter(DpPerson.id == person_id)
    return query.order_by(DpPerson.name).all()


def progress(db: Session, team_ids: list, day: date, person_id: int = None) -> dict:
    people = _people(db, team_ids, person_id, day, day)
    ids = [p.id for p in people]
    tasks = (db.query(DpTask).join(DpPlan)
             .filter(DpTask.person_id.in_(ids), DpPlan.date == day, DpPlan.team_id.in_(team_ids),
                     DpTask.state == "published").all()) if ids else []
    events = plans.latest_events(db, [t.id for t in tasks])
    week = _completions(db, ids, day - timedelta(days=6), day) if ids else []
    now = clock.now()

    rows, views = [], []
    for person in people:
        mine = [plans.task_view(db, t, events) for t in tasks if t.person_id == person.id]
        if not mine and not plans.is_active(db, person):
            continue
        for view in mine:
            last = events[view["id"]]["last"]
            view["quiet"] = bool(view["status"] in ("started", "progress") and
                                 clock.working_hours_between(last.at, now) >= settings.DAILY_PLAN_QUIET_HOURS)
            view["stuck"] = view["carry_count"] >= 3
        done = sum(1 for v in mine if v["status"] == "completed")
        blocked = sum(1 for v in mine if v["status"] == "blocked")
        working = sum(1 for v in mine if v["status"] in ("started", "progress"))
        hours = round(sum(v["estimate_h"] for v in mine), 2)
        cap = plans.capacity(db, person)
        row = {
            "person_id": person.id, "name": person.name, "active": plans.is_active(db, person),
            "assigned": len(mine), "completed": done, "blocked": blocked, "in_progress": working,
            "not_started": len(mine) - done - blocked - working, "done_pct": _pct(done, len(mine)),
            "hours": hours, "capacity": cap, "load_pct": round(100 * hours / cap) if cap else None,
            "overloaded": bool(cap and hours > cap * plans.OVERLOAD),
            "quiet": sum(1 for v in mine if v["quiet"]),
            "carried_in": sum(1 for v in mine if v["carried_from_task_id"]),
            **{"week_" + k: v for k, v in _on_time([r for r in week if r[0] == person.id]).items()},
            "tasks": mine,
        }
        row["needs_help"] = bool(blocked or row["quiet"] or row["overloaded"] or any(v["stuck"] for v in mine))
        rows.append(row)
        views.extend(mine)

    rows.sort(key=lambda r: (-r["blocked"], -r["quiet"], 101 if r["done_pct"] is None else r["done_pct"], r["name"]))
    total = lambda key: sum(r[key] for r in rows)
    capacity = sum(r["capacity"] for r in rows if r["active"])
    return {
        "date": day.isoformat(),
        "totals": {
            "assigned": total("assigned"), "completed": total("completed"),
            "pending": total("assigned") - total("completed"), "blocked": total("blocked"),
            "quiet": total("quiet"), "carried_in": total("carried_in"),
            "done_pct": _pct(total("completed"), total("assigned")),
            "on_time_pct_7d": _on_time(week)["on_time_pct"], "completed_7d": len(week),
            "hours": round(total("hours"), 2), "capacity": round(capacity, 2),
            "load_pct": round(100 * total("hours") / capacity) if capacity else None,
        },
        "people": rows,
        "blocked": [v for v in views if v["status"] == "blocked"],
        "quiet": [v for v in views if v["quiet"]],
    }


def trends(db: Session, team_ids: list, weeks: int = 6, person_id: int = None) -> dict:
    """Done-rate (of tasks planned that week) and on-time rate (of tasks completed that week)."""
    monday = clock.today() - timedelta(days=clock.today().weekday())
    starts = [monday - timedelta(weeks=n) for n in range(weeks - 1, -1, -1)]
    people = _people(db, team_ids, person_id, starts[0], monday + timedelta(days=6))
    ids = [p.id for p in people]
    planned = (db.query(DpTask.id, DpTask.person_id, DpPlan.date).join(DpPlan)
               .filter(DpTask.person_id.in_(ids), DpPlan.team_id.in_(team_ids), DpPlan.date >= starts[0],
                       DpTask.state == "published").all()) if ids else []
    events = plans.latest_events(db, [r[0] for r in planned])
    done = {t for t, slot in events.items() if slot["status"] and slot["status"].kind == "completed"}
    completions = _completions(db, ids, starts[0], monday + timedelta(days=6)) if ids else []

    def series(pid=None):
        out = []
        for start in starts:
            end = start + timedelta(days=7)
            mine = [r for r in planned if start <= r[2] < end and (pid is None or r[1] == pid)]
            finished = sum(1 for r in mine if r[0] in done)
            comp = [c for c in completions if (pid is None or c[0] == pid)
                    and start <= clock.to_local(c[1]).date() < end]
            out.append({"week": start.isoformat(), "planned": len(mine), "done": finished,
                        "done_pct": _pct(finished, len(mine)), **_on_time(comp)})
        return out

    return {"team": series(), "people": [{"person_id": p.id, "name": p.name, "weeks": series(p.id)} for p in people]}
