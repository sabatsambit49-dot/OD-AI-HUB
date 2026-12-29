"""Team Daily Plan: a full day, access limits, AI drafting (model replaced), retries and carry-over."""
import datetime as dt
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.bootstrap import ADMIN_PASSWORD, ADMIN_USERNAME
from app.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models.daily_plan import DpJob, DpTaskEvent, DpTaskInbox
from app.services.daily_plan import clock, planner, sync, worker

client = TestClient(app)
API = "/api/v1/daily-plan"


def own_address():
    """Keeps these logins out of the per-address rate limit the other tests share."""
    return {"X-Forwarded-For": f"10.9.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}


def login(username, password):
    r = client.post("/api/v1/auth/login", headers=own_address(), json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def call(method, path, who, expect=200, **kw):
    r = client.request(method, f"{API}{path}", headers=who, **kw)
    assert r.status_code == expect, f"{method} {path}: {r.status_code} {r.text}"
    return r.json() if r.content else None


def new_account(owner, tag):
    name = f"dp_{tag}_{uuid.uuid4().hex[:6]}"
    secret = uuid.uuid4().hex
    r = client.post("/api/v1/auth/register", headers=own_address(), json={"username": name, "email": f"{name}@example.com", "password": secret})
    assert r.status_code == 201, r.text
    uid = next(u["id"] for u in client.get("/api/v1/admin/users/all", headers=owner).json() if u["username"] == name)
    assert client.post(f"/api/v1/admin/users/{uid}/approve", headers=owner, json={"role": "viewer"}).status_code == 200
    return uid, login(name, secret)


@pytest.fixture(scope="module")
def world():
    owner = login(ADMIN_USERNAME, ADMIN_PASSWORD)
    accounts = {tag: new_account(owner, tag) for tag in ("mgr", "lead", "dev", "data", "other", "outsider")}
    role = call("POST", "/roles", owner, 201, json={"name": f"Data Researcher {uuid.uuid4().hex[:4]}"})
    call("PUT", f"/roles/{role['id']}/profile", owner,
         json={"responsibilities": ["verify records"], "allowed_task_types": ["research", "update"],
               "done_rules": ["source noted"], "default_daily_hours": 7})

    def person(tag, **kw):
        return call("POST", "/people", owner, 201, json={"user_id": accounts[tag][0], "name": tag.title(), **kw})

    manager = person("mgr", access_level="manager")
    team = call("POST", "/teams", owner, 201,
                json={"name": f"Data {uuid.uuid4().hex[:4]}", "manager_person_id": manager["id"]})
    other_team = call("POST", "/teams", owner, 201, json={"name": f"Other {uuid.uuid4().hex[:4]}"})
    lead = person("lead", team_id=team["id"], role_id=role["id"], access_level="lead")
    dev = person("dev", team_id=team["id"], role_id=role["id"], daily_capacity_hours=6)
    data = person("data", team_id=team["id"], role_id=role["id"])
    other = person("other", team_id=other_team["id"], role_id=role["id"])
    call("PATCH", f"/teams/{team['id']}", owner, json={"lead_person_id": lead["id"]})
    return dict(owner=owner, role=role, team=team, other_team=other_team, lead=lead, dev=dev, data=data,
                other=other, accounts=accounts, **{f"as_{k}": v[1] for k, v in accounts.items()})


def task_body(w, person, title, hours=2, **kw):
    return {"team_id": w["team"]["id"], "date": clock.today().isoformat(), "person_id": person["id"],
            "title": title, "done_when": "Checked and recorded", "estimate_h": hours,
            "due_at": f"{clock.today().isoformat()}T23:59", **kw}


def test_full_day_access_metrics_and_carry_over(world):
    w = world
    today = clock.today().isoformat()
    mgr, dev, data, lead = w["as_mgr"], w["as_dev"], w["as_data"], w["as_lead"]
    tid = w["team"]["id"]

    # Access limits are enforced by the API itself.
    assert client.get(f"{API}/me").status_code == 401
    assert call("GET", "/me", w["as_outsider"])["level"] is None
    call("GET", f"/progress?team_id={tid}", w["as_outsider"], 403)
    assert call("GET", "/me", mgr)["level"] == "manager"
    call("GET", f"/plan?team_id={w['other_team']['id']}", mgr, 403)
    call("POST", "/tasks", dev, 403, json=task_body(w, w["dev"], "Self assigned"))
    call("POST", "/tasks", lead, 403, json=task_body(w, w["dev"], "Lead may not plan"))
    call("GET", "/people", dev, 403)
    call("GET", "/integration", mgr, 403)
    call("POST", "/tasks", mgr, 400, json=task_body(w, w["other"], "Wrong team"))
    call("POST", "/teams", mgr, 403, json={"name": "Nope"})

    a = call("POST", "/tasks", mgr, 201, json=task_body(w, w["dev"], "Verify college records", 3))
    b = call("POST", "/tasks", mgr, 201, json=task_body(w, w["dev"], "Add missing courses", 5))
    c = call("POST", "/tasks", mgr, 201, json=task_body(w, w["data"], "Update website", 2))
    throwaway = call("POST", "/tasks", mgr, 201, json=task_body(w, w["data"], "Unneeded", 1))
    call("DELETE", f"/tasks/{throwaway['id']}", mgr, 204)

    # Drafts are invisible to the team.
    assert call("GET", "/my/tasks", dev)["today"] == []
    call("POST", f"/tasks/{a['id']}/events", dev, 404, json={"kind": "started"})

    # Capacity warning (8 h planned, 6 h capacity) must be acknowledged.
    plan = call("GET", f"/plan?team_id={tid}&date={today}", mgr)
    assert plan["warnings"] and plan["plan"]["status"] == "draft"
    pid = plan["plan"]["id"]
    call("POST", f"/plans/{pid}/publish", mgr, 409, json={})
    call("PATCH", f"/tasks/{b['id']}", mgr, json={"estimate_h": 3})
    assert call("POST", f"/plans/{pid}/publish", mgr, json={})["published"] == 3
    assert call("POST", f"/plans/{pid}/publish", mgr, json={})["published"] == 0   # retry is harmless

    mine = call("GET", "/my/tasks", dev)["today"]
    assert sorted(t["title"] for t in mine) == ["Add missing courses", "Verify college records"]
    assert [n["kind"] for n in call("GET", "/notifications", dev)].count("assigned") == 2
    # Someone else's task looks like it does not exist.
    call("GET", f"/tasks/{c['id']}/events", dev, 404)
    call("POST", f"/tasks/{c['id']}/events", dev, 404, json={"kind": "completed"})

    call("POST", f"/tasks/{a['id']}/events", dev, 201, json={"kind": "started"})
    call("POST", f"/tasks/{a['id']}/events", dev, 201, json={"kind": "completed"})
    call("POST", f"/tasks/{b['id']}/events", dev, 400, json={"kind": "blocked"})
    call("POST", f"/tasks/{b['id']}/events", dev, 201, json={"kind": "blocked", "comment": "No source file"})
    assert "blocked" in [n["kind"] for n in call("GET", "/notifications", mgr)]

    p = call("GET", f"/progress?team_id={tid}", mgr)
    t = p["totals"]
    assert (t["assigned"], t["completed"], t["pending"], t["blocked"], t["done_pct"], t["on_time_pct_7d"]) == \
        (3, 1, 2, 1, 33, 100)
    assert p["people"][0]["name"] == "Dev" and p["people"][0]["load_pct"] == 100   # blocked sorts first
    assert p["blocked"][0]["blocker"] == "No source file"
    own = call("GET", "/progress", data)
    assert [r["name"] for r in own["people"]] == ["Data"]

    # The event log cannot be rewritten, through the ORM or with SQL.
    db = SessionLocal()
    event = db.query(DpTaskEvent).first()
    with pytest.raises(Exception):
        db.execute(text("DELETE FROM dp_task_events WHERE id = :i"), {"i": event.id})
    db.rollback()
    event.kind = "completed"
    with pytest.raises(Exception):
        db.commit()
    db.close()

    # Roll-up and carry-over (drafts on the next day, only once).
    tomorrow = (clock.today() + dt.timedelta(days=1)).isoformat()
    call("POST", f"/plans/{pid}/carry-over", mgr, 409, json={"task_ids": [b["id"]], "to_date": tomorrow})
    summary = call("POST", f"/plans/{pid}/close", mgr)
    assert (summary["assigned"], summary["completed"], len(summary["blocked_tasks"])) == (3, 1, 1)
    call("POST", f"/tasks/{b['id']}/events", dev, 409, json={"kind": "completed"})
    body = {"task_ids": [a["id"], b["id"], c["id"]], "to_date": tomorrow}
    assert call("POST", f"/plans/{pid}/carry-over", mgr, json=body)["created"] == 2
    assert call("POST", f"/plans/{pid}/carry-over", mgr, json=body)["created"] == 0
    nxt = call("GET", f"/plan?team_id={tid}&date={tomorrow}", mgr)
    assert {t["state"] for t in nxt["tasks"]} == {"draft"}
    assert {t["carried_from_task_id"] for t in nxt["tasks"]} == {b["id"], c["id"]}
    history = call("GET", f"/plan?team_id={tid}&date={today}", mgr)["history"]
    assert [h["action"] for h in history] == ["PUBLISH", "CLOSE"]
    weeks = call("GET", f"/trends?team_id={tid}", mgr)["team"]
    assert sum(x["done"] for x in weeks) == 1


def test_ai_drafts_only_and_validated(world, monkeypatch):
    w = world
    mgr, tid = w["as_mgr"], w["team"]["id"]
    day = (clock.today() + dt.timedelta(days=3)).isoformat()
    body = {"team_id": tid, "date": day, "text": "Verify Ganjam college records and update the website."}

    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    call("POST", "/draft", mgr, 503, json=body)

    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-only")
    seen = {}

    def item(person_id, title, **kw):
        return {"person_id": person_id, "title": title, "done_when": "Listed with a source", "estimate_h": 2,
                "priority": "high", "source_quote": "Verify Ganjam college records", **kw}

    def fake(payload):
        seen["prompt"] = payload["user"]
        return {"objective": "Clean Ganjam data", "deadline": "", "questions": ["Which pages of the website?"],
                "tasks": [item(w["dev"]["id"], "Verify records", task_type="research"),
                          item(w["other"]["id"], "Not on this team"),
                          item(w["data"]["id"], "Design a poster", task_type="design"),
                          item(w["data"]["id"], "No condition", done_when=""),
                          item(w["data"]["id"], "Update pages", source_quote="invented phrase")]}

    monkeypatch.setattr(planner, "call_model", fake)
    result = call("POST", "/draft", mgr, json=body)
    assert result["drafted"] == 2 and len(result["rejected"]) == 3 and result["questions"]
    assert "@example.com" not in seen["prompt"] and seen["prompt"].rstrip().endswith("website.")

    plan = call("GET", f"/plan?team_id={tid}&date={day}", mgr)
    tasks = {t["title"]: t for t in plan["tasks"]}
    assert {t["state"] for t in tasks.values()} == {"draft"}          # nothing is published by the agent
    assert tasks["Update pages"]["source_quote"] is None
    assert call("GET", f"/my/tasks?date={day}", w["as_dev"])["today"] == []

    # Manager edits are recorded, and a redraft does not duplicate tasks.
    call("PATCH", f"/tasks/{tasks['Verify records']['id']}", mgr, json={"person_id": w["data"]["id"]})
    run = call("GET", f"/runs/{result['run_id']}", mgr)
    assert run["edits"][0]["action"] == "moved"
    note_id = result["note_id"]
    first_prompt = seen["prompt"]
    again = call("POST", f"/notes/{note_id}/redraft", mgr, json={"answers": "The college pages."})
    titles = [t["title"] for t in call("GET", f"/plan?team_id={tid}&date={day}", mgr)["tasks"]]
    assert titles.count("Update pages") == 1 and "Verify records" in titles
    # The draft being replaced is not shown to the model as existing work; the edited one is.
    context = seen["prompt"].split("MANAGER NOTE")[0]
    assert "Update pages" not in context and "Verify records" in context and "Update pages" not in first_prompt
    assert "past_manager_edits" in seen["prompt"] and "moved" in seen["prompt"]
    assert again["run_id"] != result["run_id"]
    call("POST", "/draft", w["as_dev"], 403, json=body)


def test_inactive_people_and_sync_retries(world, monkeypatch):
    w = world
    owner, mgr = w["owner"], w["as_mgr"]
    day = (clock.today() + dt.timedelta(days=5)).isoformat()
    body = {**task_body(w, w["data"], "Sync me"), "date": day, "due_at": f"{day}T17:00"}

    call("PATCH", f"/people/{w['data']['id']}", owner, json={"active": False})
    call("POST", "/tasks", mgr, 400, json=body)
    call("PATCH", f"/people/{w['data']['id']}", owner, json={"active": True})

    monkeypatch.setattr(settings, "DAILY_PLAN_SYNC", "inbox")
    task = call("POST", "/tasks", mgr, 201, json=body)
    pid = task["plan_id"]
    original = sync.adapter.upsert_task
    monkeypatch.setattr(sync.adapter, "upsert_task", lambda *a: (_ for _ in ()).throw(ConnectionError("down")))
    call("POST", f"/plans/{pid}/publish", mgr, json={})

    db = SessionLocal()
    worker.run_due_jobs(db)
    job = db.query(DpJob).filter(DpJob.kind == "push_task").one()
    assert job.status == "pending" and job.attempts == 1 and "down" in job.last_error
    # The team still has the task while the other side is down.
    assert any(t["title"] == "Sync me" for t in call("GET", f"/my/tasks?date={day}", w["as_data"])["today"])

    monkeypatch.setattr(sync.adapter, "upsert_task", original)
    call("POST", "/integration/run", owner)
    call("POST", "/integration/run", owner)
    db.expire_all()
    keys = [r.idempotency_key for r in db.query(DpTaskInbox)]
    assert keys.count(f"{pid}:{task['id']}") == 1 and len(keys) == len(set(keys))
    mine = db.query(DpTaskInbox).filter(DpTaskInbox.idempotency_key == f"{pid}:{task['id']}").one()

    mine.ext_status, mine.ext_status_at = "completed", clock.now() + dt.timedelta(seconds=5)
    db.commit()
    assert call("POST", "/integration/run", owner)["pulled"] == 1
    assert call("POST", "/integration/run", owner)["pulled"] == 0
    events = call("GET", f"/tasks/{task['id']}/events", mgr)
    assert events[-1]["kind"] == "completed" and events[-1]["actor"] == "External system"
    db.close()


def test_reminders_and_recap_are_sent_once(world, monkeypatch):
    w = world
    day = clock.today() + dt.timedelta(days=9)
    task = call("POST", "/tasks", w["as_mgr"], 201,
                json={**task_body(w, w["dev"], "Due soon"), "date": day.isoformat(), "due_at": f"{day}T12:00"})
    call("POST", f"/plans/{task['plan_id']}/publish", w["as_mgr"], json={})
    monkeypatch.setattr(clock, "now", lambda: clock.to_utc(dt.datetime.combine(day, dt.time(11, 30))))
    db = SessionLocal()
    worker.run_checks(db)
    worker.run_checks(db)
    monkeypatch.setattr(clock, "now", lambda: clock.to_utc(dt.datetime.combine(day, dt.time(19, 30))))
    worker.run_checks(db)
    worker.run_checks(db)
    db.close()
    kinds = [n["kind"] for n in call("GET", "/notifications", w["as_dev"]) if n["task_id"] == task["id"]]
    assert kinds.count("deadline") == 1
    recaps = [n for n in call("GET", "/notifications", w["as_mgr"]) if n["kind"] == "recap" and day.isoformat() in n["title"]]
    assert len(recaps) == 1


def test_moving_teams_keeps_history_and_accounts_can_still_be_deleted(world):
    w = world
    owner, tid, today = w["owner"], w["team"]["id"], clock.today().isoformat()
    call("PATCH", f"/people/{w['dev']['id']}", owner, json={"team_id": w["other_team"]["id"]})
    names = [p["name"] for p in call("GET", f"/progress?team_id={tid}&date={today}", w["as_mgr"])["people"]]
    assert "Dev" in names
    # The existing Users screen can still delete an account that belongs to a team member.
    assert client.delete(f"/api/v1/admin/users/{w['accounts']['dev'][0]}", headers=owner).status_code == 200
    person = next(p for p in call("GET", "/people", owner) if p["id"] == w["dev"]["id"])
    assert person["eligible"] is False and person["user_id"] is None


def test_a_session_cannot_be_reused_for_another_username(world):
    import jwt
    token = world["as_data"]["Authorization"].split()[1]
    claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    forged = jwt.encode({**claims, "sub": ADMIN_USERNAME}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    r = client.get(f"{API}/integration", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401, r.text


def test_notes_without_ai_task_history_and_overview_are_scoped(world, monkeypatch):
    w = world
    mgr, tid = w["as_mgr"], w["team"]["id"]
    day = (clock.today() + dt.timedelta(days=12)).isoformat()
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    note = call("POST", "/notes", mgr, 201, json={"team_id": tid, "date": day, "text": "Check the school list."})
    call("POST", "/notes", w["as_data"], 403, json={"team_id": tid, "date": day, "text": "Not allowed"})
    call("POST", "/notes", mgr, 403, json={"team_id": w["other_team"]["id"], "date": day, "text": "Not mine"})
    call("POST", f"/notes/{note['id']}/redraft", mgr, 503, json={})
    task = call("POST", "/tasks", mgr, 201, json={**task_body(w, w["data"], "From the note"), "date": day,
                                                  "due_at": f"{day}T12:00", "source_note_id": note["id"]})
    call("POST", f"/plans/{task['plan_id']}/publish", mgr, json={})
    plan = call("GET", f"/plan?team_id={tid}&date={day}", mgr)
    assert plan["notes"][0]["text"] == "Check the school list." and plan["tasks"][0]["source_note_id"] == note["id"]

    path = f"/people/{w['data']['id']}/tasks"
    for who in (mgr, w["as_data"], w["owner"], w["as_lead"]):
        assert "From the note" in [t["title"] for t in call("GET", path, who)["items"]]
    call("GET", f"/people/{w['other']['id']}/tasks", mgr, 404)
    call("GET", path, w["as_other"], 404)
    call("GET", path, w["as_outsider"], 403)

    assert [t["id"] for t in call("GET", f"/overview?date={day}", mgr)["teams"]] == [tid]
    assert len(call("GET", "/overview", w["owner"])["teams"]) >= 2
    call("GET", "/overview", w["as_data"], 403)


def test_publishing_one_task_only_checks_that_persons_load(world):
    w = world
    day = (clock.today() + __import__('datetime').timedelta(days=40)).isoformat()
    people = {p["id"]: p for p in call("GET", "/people", w["owner"])}
    busy, free = people[w["data"]["id"]], people[w["lead"]["id"]]
    heavy = call("POST", "/tasks", w["as_mgr"], expect=201, json=task_body(w, busy, "Too much work", 23, date=day))
    light = call("POST", "/tasks", w["as_mgr"], expect=201, json=task_body(w, free, "Small job", 1, date=day))
    plan_id = call("GET", f"/plan?team_id={w['team']['id']}&date={day}", w["as_mgr"])["plan"]["id"]
    done = call("POST", f"/plans/{plan_id}/publish", w["as_mgr"], json={"task_ids": [light["id"]]})
    assert done["published"] == 1 and done["warnings"] == []
    call("POST", f"/plans/{plan_id}/publish", w["as_mgr"], expect=409, json={"task_ids": [heavy["id"]]})


def test_a_line_break_in_a_title_cannot_break_the_email(world, monkeypatch):
    from types import SimpleNamespace
    from app.services.daily_plan import notify
    sent = []

    class Server:
        def __init__(self, *a, **kw): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def send_message(self, message): sent.append(message["Subject"])

    monkeypatch.setattr(notify, "email_configured", lambda: True)
    monkeypatch.setattr(notify.smtplib, "SMTP", Server)
    db = SimpleNamespace(get=lambda *a: SimpleNamespace(email="someone@example.com"))
    notify.send_email(db, {"user_id": 1, "title": "Line one\nBcc: x@example.com", "body": ""})
    assert sent == ["Line one Bcc: x@example.com"]


@pytest.mark.parametrize("answer", [{"tasks": 5}, {"tasks": [], "questions": "Which?"}])
def test_a_wrongly_shaped_model_answer_is_reported(world, monkeypatch, answer):
    w = world
    monkeypatch.setattr(planner, "is_configured", lambda: True)
    monkeypatch.setattr(planner, "call_model", lambda payload: answer)
    day = (clock.today() + __import__("datetime").timedelta(days=50)).isoformat()
    body = {"team_id": w["team"]["id"], "date": day, "text": "Check the records", "person_ids": []}
    out = call("POST", "/draft", w["as_mgr"], expect=502, json=body)
    assert "unexpected shape" in out["detail"]
