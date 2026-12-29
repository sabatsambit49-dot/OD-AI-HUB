"""OD OS modules, projects and who may see what."""
from datetime import date

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
P = "/api/v1"


def _login(name, password="pw-for-tests-1"):
    r = client.post(f"{P}/auth/login", json={"username": name, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_os_modules_and_projects(tmp_path, monkeypatch):
    from app.routers import od_records
    monkeypatch.setattr(od_records, "FILES_DIR", str(tmp_path))
    admin = _login("OD_AI_HUB", "test-only-password")
    client.post(f"{P}/work/teams", headers=admin, json={"name": "OS Tests", "organisation": "OD AI HUB"})
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    team = next(t["id"] for t in setup["teams"] if t["name"] == "OS Tests")
    roles = {r["name"]: r["id"] for r in setup["roles"]}
    who, ids = {}, {}
    for name, role in [("os_dev", "Developer"), ("os_other", "Developer"), ("os_hr", "HR Manager"), ("os_pm", "Project Manager")]:
        r = client.post(f"{P}/work/people", headers=admin, json={"username": name, "email": name + "@example.com",
                        "password": "pw-for-tests-1", "team_id": team, "role_id": roles[role]})
        assert r.status_code in (200, 201), r.text
        who[name] = _login(name)
        ids[name] = client.get(f"{P}/auth/me", headers=who[name]).json()["id"]
    dev, other, hr, pm = who["os_dev"], who["os_other"], who["os_hr"], who["os_pm"]

    def add(user, kind, **data):
        return client.post(f"{P}/os/records/{kind}", headers=user, json={"data": data})

    def move(user, item, status):
        return client.post(f"{P}/os/records/item/{item}/move", headers=user, json={"status": status})

    # leave: private, approved by HR, never by yourself
    leave = add(dev, "leave", title="Family", type="Casual", date="2027-01-04", end="2027-01-05")
    assert leave.status_code == 201, leave.text
    leave = leave.json()["id"]
    assert client.get(f"{P}/os/records/leave", headers=other).json() == []
    assert move(dev, leave, "approved").status_code == 403
    assert move(hr, leave, "approved").status_code == 200
    assert client.delete(f"{P}/os/records/item/{leave}", headers=dev).status_code == 403
    own = add(hr, "leave", title="Mine", type="Sick", date="2027-01-04", end="2027-01-04").json()["id"]
    assert move(hr, own, "approved").status_code == 403
    assert add(dev, "leave", title="x", type="Casual", date="2027-01-05", end="2027-01-04").status_code == 400
    # finance is closed to others
    assert add(dev, "revenue", title="x", amount=1, date="2027-01-01").status_code == 403
    assert add(dev, "document", title="x", link="javascript:alert(1)").status_code == 400
    # files are private and checked
    assert client.post(f"{P}/os/files", headers=dev, files={"file": ("a.html", b"<script>", "text/html")}).status_code == 400
    up = client.post(f"{P}/os/files", headers=dev, files={"file": ("bill.pdf", b"%PDF-1", "application/pdf")}).json()
    assert add(other, "expense", title="steal", amount=1, date="2027-01-01", file=up).status_code == 400
    bill = add(dev, "expense", title="=cmd()", amount=250, date="2027-01-01", file=up).json()["id"]
    assert client.get(f"{P}/os/records/item/{bill}/file/file", headers=dev).content == b"%PDF-1"
    assert client.get(f"{P}/os/records/item/{bill}/file/file", headers=other).status_code == 404
    assert client.get(f"{P}/os/records/item/{bill}/file/file").status_code == 401
    assert "'=cmd()" in client.get(f"{P}/os/export/expense", headers=dev).text
    # announcements
    assert add(dev, "announcement", title="x", body="y").status_code == 403
    assert add(hr, "announcement", title="Office closed", body="Friday").status_code == 201

    # projects and the board
    body = {"key": "cin", "name": "Ciinzo app", "organisation": "Ciinzo", "member_ids": [ids["os_dev"]], "lead_id": ids["os_pm"]}
    assert client.post(f"{P}/os/projects", headers=dev, json=body).status_code == 403
    project = client.post(f"{P}/os/projects", headers=pm, json=body).json()["id"]
    url = f"{P}/os/projects/{project}"
    assert client.get(url, headers=other).status_code == 404
    card = client.post(url + "/cards", headers=pm, json={"title": "Login", "assignee_id": ids["os_dev"], "reviewer_id": ids["os_pm"]}).json()
    assert card["code"] == "CIN-101" and card["column"] == "backlog"
    step = lambda user, column: client.post(f"{url}/cards/{card['id']}/move", headers=user, json={"column": column})
    assert step(dev, "review").json()["column"] == "review"
    assert step(dev, "completed").status_code == 403
    # it is an ordinary task too
    task = next(t for t in client.get(f"{P}/work/tasks", headers=dev, params={"scope": "mine"}).json() if t["title"] == "Login")
    assert task["status"] == "in_progress"
    assert step(pm, "completed").status_code == 200
    assert client.get(url, headers=dev).json()["tasks_done"] == 1
    assert client.get(url, headers=dev).json()["budget"] is None

    today = date.today().isoformat()
    assert client.post(f"{P}/os/attendance/check-in", headers=dev, params={"today": today}).status_code == 200
    assert client.post(f"{P}/os/attendance/check-in", headers=dev, params={"today": today}).status_code == 400
    assert client.post(f"{P}/os/attendance/check-out", headers=dev).status_code == 200
    for path in ("/os/home", "/os/modules", "/os/approvals", "/os/calendar?month=2027-01", "/os/search?q=offi", "/os/reports"):
        assert client.get(P + path, headers=dev).status_code == 200, path
    assert client.get(f"{P}/os/audit", headers=dev).status_code == 403
    assert client.get(f"{P}/os/audit", headers=admin).json()
