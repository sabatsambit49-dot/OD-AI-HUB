"""The work system, exercised as each role."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
P = "/api/v1"
PASSWORD = "work-pass-123"


def _login(username, password=PASSWORD):
    r = client.post(f"{P}/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def world():
    admin = _login("OD_AI_HUB", "test-only-password")
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    teams = {t["name"]: t["id"] for t in setup["teams"]}
    roles = {r["name"]: r["id"] for r in setup["roles"]}
    cast = {
        "sm_lead": ("Social Media", "Team Lead"),
        "sm_member": ("Social Media", "Social Media Executive"),
        "qa_lead": ("Ciinzo Testing", "QA Lead"),
        "tester": ("Ciinzo Testing", "Tester"),
        "developer": ("Ciinzo Testing", "Developer"),
    }
    w = {"admin": admin, "teams": teams, "roles": roles, "id": {}}
    for name, (team, role) in cast.items():
        r = client.post(f"{P}/work/people", headers=admin, json={
            "username": name, "email": f"{name}@example.com", "password": PASSWORD,
            "team_id": teams[team], "role_id": roles[role]})
        assert r.status_code == 201, r.text
        w["id"][name] = r.json()["id"]
        w[name] = _login(name)
    client.post(f"{P}/auth/register", json={"username": "outsider", "email": "o@example.com", "password": PASSWORD})
    pending = client.get(f"{P}/admin/users/pending", headers=admin).json()
    uid = next(u["id"] for u in pending if u["username"] == "outsider")
    client.post(f"{P}/admin/users/{uid}/approve", json={"role": "viewer"}, headers=admin)
    w["id"]["outsider"], w["outsider"] = uid, _login("outsider")
    return w


def _task(world, who, expect=201, **body):
    r = client.post(f"{P}/work/tasks", headers=world[who], json={"title": "t", **body})
    assert r.status_code == expect, (who, body, r.text)
    return r.json()


def _titles(world, who, scope="mine"):
    return {t["title"] for t in client.get(f"{P}/work/tasks?scope={scope}", headers=world[who]).json()}


def test_nothing_works_without_signing_in():
    for path in ("me", "tasks", "bugs", "setup", "overview"):
        assert client.get(f"{P}/work/{path}").status_code == 401, path


def test_what_each_role_is_offered(world):
    def me(who):
        return client.get(f"{P}/work/me", headers=world[who]).json()

    assert me("admin")["is_admin"] and len(me("admin")["assign_teams"]) == 3
    assert [t["name"] for t in me("sm_lead")["assign_teams"]] == ["Social Media"]
    assert me("sm_lead")["bug_view"] == []
    assert me("sm_member")["assign_teams"] == [] and not me("sm_member")["can_view_team"]
    assert me("tester")["bug_view"] == ["Ciinzo"] and me("tester")["bug_manage"] == []
    assert me("developer")["bug_manage"] == ["Ciinzo"] and me("developer")["report_teams"] == []
    assert me("outsider")["memberships"] == []


def test_only_admin_manages_people(world):
    for who in ("sm_lead", "qa_lead", "tester", "outsider"):
        assert client.get(f"{P}/work/setup", headers=world[who]).status_code == 403
        r = client.post(f"{P}/work/roles", headers=world[who], json={"name": "Sneaky", "permissions": []})
        assert r.status_code == 403


def test_tasks_flow_and_privacy(world):
    social = world["teams"]["Social Media"]
    ciinzo = world["teams"]["Ciinzo Testing"]
    ids = world["id"]

    lead_task = _task(world, "sm_lead", title="Post reel", team_id=social, assignee_id=ids["sm_member"],
                      due_date=str(date.today() - timedelta(days=1)))[0]
    _task(world, "sm_lead", 403, team_id=ciinzo, assignee_id=ids["tester"])
    _task(world, "sm_lead", 400, team_id=social, assignee_id=ids["tester"])
    _task(world, "sm_member", 403, team_id=social, assignee_id=ids["sm_lead"])
    _task(world, "tester", 403, team_id=ciinzo, everyone_in_team=True)
    _task(world, "sm_member", title="My private note")
    _task(world, "outsider", title="Outsider to-do")
    everyone = _task(world, "admin", title="Weekly report", team_id=ciinzo, everyone_in_team=True)
    assert {t["assignee"]["username"] for t in everyone} == {"qa_lead", "tester", "developer"}
    _task(world, "admin", title="Admin to-do")

    assert _titles(world, "sm_member") == {"Post reel", "My private note"}
    assert "Post reel" in _titles(world, "sm_lead", "team")
    assert "My private note" not in _titles(world, "sm_lead", "team")
    assert "Weekly report" not in _titles(world, "sm_lead", "team")
    assert _titles(world, "tester") == {"Weekly report"}
    assert _titles(world, "tester", "team") == set()
    assert {"Post reel", "My private note", "Weekly report", "Outsider to-do"} <= _titles(world, "admin", "team")

    url = f"{P}/work/tasks/{lead_task['id']}"
    assert client.patch(url, json={"status": "done"}, headers=world["tester"]).status_code == 404
    assert client.patch(url, json={"title": "easier"}, headers=world["sm_member"]).status_code == 403
    assert client.delete(url, headers=world["sm_member"]).status_code == 403
    done = client.patch(url, json={"status": "done"}, headers=world["sm_member"])
    assert done.status_code == 200 and done.json()["completed_at"]

    rows = {r["person"]["username"]: r for r in client.get(f"{P}/work/overview", headers=world["sm_lead"]).json()}
    assert set(rows) == {"sm_lead", "sm_member"} and rows["sm_member"]["done"] == 1
    assert client.get(f"{P}/work/overview", headers=world["sm_member"]).status_code == 403


def test_bug_flow(world):
    ciinzo = world["teams"]["Ciinzo Testing"]
    report = {"title": "Login button dead", "steps": "Open the app and click Login", "severity": "high",
              "team_id": ciinzo}
    for who in ("developer", "sm_lead", "outsider"):
        assert client.post(f"{P}/work/bugs", json=report, headers=world[who]).status_code == 403, who
    r = client.post(f"{P}/work/bugs", json=report, headers=world["tester"])
    assert r.status_code == 201, r.text
    url = f"{P}/work/bugs/{r.json()['id']}"

    for who in ("sm_member", "outsider"):
        assert client.get(f"{P}/work/bugs", headers=world[who]).status_code == 403
        assert client.patch(url, json={"status": "closed"}, headers=world[who]).status_code == 404

    def patch(who, expect, **body):
        r = client.patch(url, json=body, headers=world[who])
        assert r.status_code == expect, (who, body, r.text)

    patch("tester", 403, status="fixed")
    patch("tester", 403, assignee_id=world["id"]["developer"])
    patch("developer", 400, assignee_id=world["id"]["sm_member"])
    patch("developer", 200, assignee_id=world["id"]["developer"], status="in_progress")
    patch("tester", 403, title="changed after work started")
    patch("developer", 200, status="fixed")
    patch("tester", 200, status="open")    # retest failed
    patch("developer", 200, status="fixed")
    patch("tester", 200, status="closed")  # retest passed

    r = client.post(f"{url}/comments", json={"body": "Verified"}, headers=world["tester"])
    assert r.status_code == 201 and r.json()["comments"][0]["author"]["username"] == "tester"
    assert client.delete(url, headers=world["qa_lead"]).status_code == 403


def test_a_new_role_needs_no_code(world):
    admin = world["admin"]
    r = client.post(f"{P}/work/roles", headers=admin,
                    json={"name": "Product Manager", "permissions": ["bugs.view", "tasks.view_team"]})
    assert r.status_code == 201, r.text
    ciinzo = world["teams"]["Ciinzo Testing"]
    client.put(f"{P}/work/people/{world['id']['outsider']}/membership", headers=admin,
               json={"team_id": ciinzo, "role_id": r.json()["id"]})
    pm = world["outsider"]
    assert client.get(f"{P}/work/bugs", headers=pm).status_code == 200
    assert "Weekly report" in _titles(world, "outsider", "team")
    _task(world, "outsider", 403, team_id=ciinzo, everyone_in_team=True)
    assert client.delete(f"{P}/work/roles/{r.json()['id']}", headers=admin).status_code == 409


def _alerts(world, who):
    return client.get(f"{P}/work/notifications", headers=world[who]).json()


def test_replies_alerts_and_edits(world):
    social, ids = world["teams"]["Social Media"], world["id"]
    for who in ("sm_lead", "sm_member"):
        client.post(f"{P}/work/notifications/read-all", headers=world[who])
    task = _task(world, "sm_lead", title="Carousel", team_id=social, assignee_id=ids["sm_member"])[0]
    url = f"{P}/work/tasks/{task['id']}"
    note = _alerts(world, "sm_member")
    assert note["unread"] == 1 and "Carousel" in note["items"][0]["text"]
    assert _alerts(world, "sm_lead")["unread"] == 0  # not told about your own action

    r = client.post(f"{url}/comments", json={"body": "Live: https://example.com/p/1"}, headers=world["sm_member"])
    assert r.status_code == 201 and r.json()["comments"][0]["author"]["username"] == "sm_member"
    assert _alerts(world, "sm_lead")["items"][0]["link"] == f"/work?tab=team&task={task['id']}"
    assert client.post(f"{url}/comments", json={"body": "hi"}, headers=world["developer"]).status_code == 404

    client.patch(url, json={"status": "done"}, headers=world["sm_member"])
    assert "marked a task done" in _alerts(world, "sm_lead")["items"][0]["text"]
    edited = client.patch(url, json={"title": "Carousel v2", "due_date": "2030-01-05"}, headers=world["sm_lead"])
    assert edited.json()["title"] == "Carousel v2" and edited.json()["due_date"] == "2030-01-05"
    assert "due date" in _alerts(world, "sm_member")["items"][0]["text"]

    first = _alerts(world, "sm_member")["items"][0]["id"]
    assert client.post(f"{P}/work/notifications/{first}/read", headers=world["sm_lead"]).status_code == 404
    assert client.post(f"{P}/work/notifications/{first}/read", headers=world["sm_member"]).status_code == 200


def test_bug_alerts_reach_the_right_people(world):
    ciinzo = world["teams"]["Ciinzo Testing"]
    for who in ("developer", "qa_lead", "tester", "sm_lead"):
        client.post(f"{P}/work/notifications/read-all", headers=world[who])
    bug = client.post(f"{P}/work/bugs", headers=world["tester"],
                      json={"title": "Crash on save", "steps": "press save", "team_id": ciinzo}).json()
    assert _alerts(world, "developer")["unread"] == 1 and _alerts(world, "qa_lead")["unread"] == 1
    assert _alerts(world, "sm_lead")["unread"] == 0 and _alerts(world, "tester")["unread"] == 0
    client.patch(f"{P}/work/bugs/{bug['id']}", headers=world["developer"],
                 json={"assignee_id": world["id"]["developer"], "status": "fixed"})
    assert "marked fixed" in _alerts(world, "tester")["items"][0]["text"]


def test_changing_own_password(world):
    admin = world["admin"]
    client.post(f"{P}/work/people", headers=admin, json={
        "username": "pw_user", "email": "pw@example.com", "password": PASSWORD,
        "team_id": world["teams"]["Social Media"], "role_id": world["roles"]["Social Media Executive"]})
    here, elsewhere = _login("pw_user"), _login("pw_user")
    url = f"{P}/auth/change-password"
    new = "another-pass-456"
    assert client.post(url, headers=here, json={"current_password": "wrong", "new_password": new}).status_code == 400
    assert client.post(url, headers=here, json={"current_password": PASSWORD, "new_password": "short"}).status_code == 422
    assert client.post(url, headers=here, json={"current_password": PASSWORD, "new_password": new}).status_code == 200
    assert client.get(f"{P}/auth/me", headers=here).status_code == 200
    assert client.get(f"{P}/auth/me", headers=elsewhere).status_code == 401
    _login("pw_user", new)


def test_dashboard_is_limited_to_the_teams_a_person_leads(world):
    social, ciinzo = world["teams"]["Social Media"], world["teams"]["Ciinzo Testing"]

    def board(who, query="", expect=200):
        r = client.get(f"{P}/work/dashboard{query}", headers=world[who])
        assert r.status_code == expect, (who, query, r.text)
        return r.json()

    before = board("sm_lead")
    _task(world, "sm_lead", title="Late one", team_id=social, assignee_id=world["id"]["sm_member"],
          due_date=str(date.today() - timedelta(days=3)))
    after = board("sm_lead")
    assert [t["name"] for t in after["teams"]] == ["Social Media"] and not after["shows_bugs"] and after["bugs"] == []
    assert len(after["open"]) == len(before["open"]) + 1
    assert next(t for t in after["overdue"] if t["title"] == "Late one")["days_late"] == 3
    assert all(t["team"] == "Social Media" for t in after["open"] + after["done"])

    board("sm_lead", f"?team_id={ciinzo}", 403)
    board("sm_member", expect=403)
    everything = board("admin")
    assert {c["name"] for c in everything["cards"]} >= {"Social Media", "Ciinzo Testing"} and everything["shows_bugs"]
    assert "My private note" not in {t["title"] for t in everything["open"]}
    assert [c["name"] for c in board("admin", f"?team_id={ciinzo}")["cards"]] == ["Ciinzo Testing"]


def test_dashboard_counts_bugs_against_the_person_fixing_them(world):
    def load(name):
        board = client.get(f"{P}/work/dashboard", headers=world["qa_lead"]).json()
        return next(r["bugs"] for r in board["people"] if r["person"]["username"] == name)

    before = load("developer")
    bug = client.post(f"{P}/work/bugs", headers=world["tester"], json={
        "title": "Slow search", "steps": "search", "team_id": world["teams"]["Ciinzo Testing"]}).json()
    url = f"{P}/work/bugs/{bug['id']}"
    client.patch(url, headers=world["qa_lead"], json={"assignee_id": world["id"]["developer"]})
    assert load("developer") == before + 1
    client.patch(url, headers=world["developer"], json={"status": "fixed"})
    assert load("developer") == before


def test_data_entry_can_add_college_data_and_nothing_more(world):
    admin = world["admin"]
    r = client.post(f"{P}/work/people", headers=admin, json={
        "username": "clerk", "email": "clerk@example.com", "password": PASSWORD,
        "team_id": world["teams"]["Data Entry"], "role_id": world["roles"]["Data Entry"]})
    assert r.status_code == 201, r.text
    clerk = _login("clerk")
    assert client.get(f"{P}/auth/me", headers=clerk).json()["can_enter_data"] is True
    assert client.get(f"{P}/auth/me", headers=world["tester"]).json()["can_enter_data"] is False

    state = client.post(f"{P}/states", json={"name": "Clerk State"}, headers=clerk)
    assert state.status_code == 201, state.text
    url = f"{P}/states/{state.json()['id']}"
    assert client.put(url, json={"name": "Clerk State 2"}, headers=clerk).status_code == 200
    assert client.get(f"{P}/bulk/recycle-bin", headers=clerk).status_code == 200
    assert client.post(f"{P}/states", json={"name": "No"}, headers=world["tester"]).status_code == 403

    assert client.delete(url, headers=clerk).status_code == 403
    assert client.post(f"{P}/bulk/deduplicate", headers=clerk).status_code == 403
    assert client.post(f"{P}/coaching", json={}, headers=clerk).status_code == 403
    assert client.get(f"{P}/work/setup", headers=clerk).status_code == 403

    member = next(p for p in client.get(f"{P}/work/setup", headers=admin).json()["people"]
                  if p["username"] == "clerk")["memberships"][0]["id"]
    client.delete(f"{P}/work/memberships/{member}", headers=admin)
    assert client.post(f"{P}/states", json={"name": "After"}, headers=clerk).status_code == 403


def test_removing_a_person_keeps_the_record(world):
    admin = world["admin"]
    assert client.delete(f"{P}/admin/users/{world['id']['tester']}", headers=admin).status_code == 200
    bugs = client.get(f"{P}/work/bugs", headers=admin).json()
    assert any(b["title"] == "Login button dead" and b["reporter"] is None for b in bugs)
