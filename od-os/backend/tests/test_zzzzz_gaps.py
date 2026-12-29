"""Accounts, temporary access, sharing and versions, the student portal, chat, reminders and statistics."""
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.main import app
from app.models.od_extra import EmailOutbox
from app.models.work import WorkMember, WorkNotification
from app.services import od_scheduler, totp

client = TestClient(app)
P = "/api/v1"
PW = "pw-for-tests-1"


def _login(name, password=PW, **extra):
    r = client.post(f"{P}/auth/login", json={"username": name, "password": password, **extra})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def _token(text):
    link = next(w for w in text.split() if "token=" in w)
    return parse_qs(urlparse(link).query)["token"][0]


def test_gaps(tmp_path, monkeypatch):
    from app.routers import od_records
    monkeypatch.setattr(od_records, "FILES_DIR", str(tmp_path))
    admin = _login("OD_AI_HUB", "test-only-password")
    client.post(f"{P}/work/teams", headers=admin, json={"name": "Gap Tests", "organisation": "OD AI HUB"})
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    team = next(t["id"] for t in setup["teams"] if t["name"] == "Gap Tests")
    roles = {r["name"]: r["id"] for r in setup["roles"]}

    # invitation, used once
    link = client.post(f"{P}/os/admin/invites", headers=admin, json={"email": "gap_hr@example.com", "team_id": team, "role_id": roles["HR Manager"]}).json()["link"]
    body = {"token": _token(link), "username": "gap_hr", "password": PW}
    assert client.post(f"{P}/auth/accept-invite", json=body).status_code == 201
    assert client.post(f"{P}/auth/accept-invite", json={**body, "username": "gap_hr2"}).status_code == 400
    hr = _login("gap_hr")
    client.put(f"{P}/os/admin/settings", headers=admin, json={"invite_only": True})
    assert client.post(f"{P}/auth/register", json={"username": "walkin", "email": "walkin@example.com", "password": PW}).status_code == 403
    client.put(f"{P}/os/admin/settings", headers=admin, json={"invite_only": False})

    # password recovery
    assert client.post(f"{P}/auth/forgot", json={"email": "nobody@example.com"}).status_code == 200
    client.post(f"{P}/auth/forgot", json={"email": "gap_hr@example.com"})
    db = SessionLocal()
    mail = db.query(EmailOutbox).filter(EmailOutbox.to == "gap_hr@example.com", EmailOutbox.subject.like("Reset%")).one()
    assert client.post(f"{P}/auth/reset", json={"token": _token(mail.body), "password": "new-password-22"}).status_code == 200
    assert client.get(f"{P}/auth/me", headers=hr).status_code == 401          # old sessions end
    hr = _login("gap_hr", "new-password-22")

    # two-step sign-in
    secret = client.post(f"{P}/os/account/two-step/start", headers=hr, json={"password": "new-password-22"}).json()["secret"]
    import time
    now = int(time.time() // 30)
    assert client.post(f"{P}/os/account/two-step/confirm", headers=hr, json={"password": "", "code": totp.code(secret, now - 1)}).status_code == 200
    assert client.post(f"{P}/auth/login", json={"username": "gap_hr", "password": "new-password-22"}).status_code == 400
    assert client.post(f"{P}/auth/login", json={"username": "gap_hr", "password": "new-password-22", "otp": "000000x"}).status_code == 400
    _login("gap_hr", "new-password-22", otp=totp.code(secret, now))
    assert client.post(f"{P}/auth/login", json={"username": "gap_hr", "password": "new-password-22", "otp": totp.code(secret, now)}).status_code == 400

    # people
    who, ids = {}, {}
    for name in ("gap_dev", "gap_other"):
        client.post(f"{P}/work/people", headers=admin, json={"username": name, "email": name + "@example.com",
                    "password": PW, "team_id": team, "role_id": roles["Developer"]})
        who[name] = _login(name)
        ids[name] = client.get(f"{P}/auth/me", headers=who[name]).json()["id"]
    dev, other = who["gap_dev"], who["gap_other"]
    assert client.get(f"{P}/os/admin/access", headers=dev).status_code == 403

    # one person's exception, then a temporary role that runs out
    announce = lambda: client.post(f"{P}/os/records/announcement", headers=dev, json={"data": {"title": "t", "body": "b"}}).status_code
    assert announce() == 403
    client.put(f"{P}/os/admin/people/{ids['gap_dev']}/exceptions", headers=admin, json={"permission": "announce.post", "allow": True})
    assert announce() == 201
    client.put(f"{P}/os/admin/people/{ids['gap_dev']}/exceptions", headers=admin, json={"permission": "announce.post", "allow": False})
    assert announce() == 403
    member = db.query(WorkMember).filter_by(user_id=ids["gap_other"], team_id=team).one()
    member.expires_at = datetime.utcnow() - timedelta(minutes=1)
    db.commit()
    assert client.get(f"{P}/os/modules", headers=other).json()["staff"] is False

    # selective sharing and versions
    def upload(user, text):
        return client.post(f"{P}/os/files", headers=user, files={"file": ("a.txt", text, "text/plain")}).json()
    doc = client.post(f"{P}/os/records/document", headers=dev, json={"data": {"title": "Secret plan", "file": upload(dev, b"one"), "access": "Only selected people"}}).json()
    url = f"{P}/os/records/item/{doc['id']}"
    assert client.get(url + "/file/file", headers=hr).status_code in (401, 404)
    hr_id = client.get(f"{P}/auth/me", headers=_login("OD_AI_HUB", "test-only-password")).json()["id"]
    edited = client.put(url, headers=dev, json={"data": {**doc["data"], "file": upload(dev, b"two"), "shared": [hr_id]}})
    assert edited.status_code == 200, edited.text
    assert len(edited.json()["data"]["_versions"]) == 1
    assert client.get(url + "/versions/0", headers=dev).content == b"one"

    # student portal: own class only, no self-grading
    client.post(f"{P}/work/people", headers=admin, json={"username": "gap_student", "email": "gap_student@example.com",
                "password": PW, "team_id": team, "role_id": roles["Developer"]})
    student = _login("gap_student")
    sid = client.get(f"{P}/auth/me", headers=student).json()["id"]
    db.query(WorkMember).filter_by(user_id=sid).delete()
    db.commit()
    def add(user, kind, **data):
        r = client.post(f"{P}/os/records/{kind}", headers=user, json={"data": data})
        return r
    course = add(admin, "course", title="Python").json()["id"]
    batch = add(admin, "batch", title="B1", course=course).json()["id"]
    hidden = add(admin, "batch", title="B2", course=course).json()["id"]
    add(admin, "enrolment", title="Student", person=sid, batch=batch)
    work = add(admin, "assignment", title="Loops", type="Assignment", batch=batch).json()["id"]
    other_work = add(admin, "assignment", title="Hidden", type="Assignment", batch=hidden).json()["id"]
    add(admin, "document", title="Notes", batch=batch, access="Only selected people")
    view = client.get(f"{P}/os/portal", headers=student).json()
    assert [a["title"] for a in view["assignments"]] == ["Loops"] and [d["title"] for d in view["materials"]] == ["Notes"]
    assert add(student, "submission", title="mine", assignment=other_work).status_code == 400
    sent = add(student, "submission", title="mine", assignment=work, answer="done", score=100)
    assert sent.status_code == 201 and "score" not in sent.json()["data"]
    assert client.get(f"{P}/os/records/submission", headers=dev).json() == []
    assert add(student, "ticket", title="Help", question="How?").status_code == 201
    assert client.get(f"{P}/os/chat/channels", headers=student).status_code == 403

    # chat with receipts and private channels
    general = client.get(f"{P}/os/chat/channels", headers=dev).json()[0]["id"]
    message = client.post(f"{P}/os/chat/channels/{general}/messages", headers=dev, json={"body": "hi @gap_hr"}).json()["id"]
    client.post(f"{P}/os/chat/channels/{general}/read", headers=admin, json={"last_id": message})
    assert client.get(f"{P}/os/chat/channels/{general}/messages", headers=dev).json()[-1]["read_by"] == ["OD_AI_HUB"]
    private = client.post(f"{P}/os/chat/channels", headers=dev, json={"name": "p", "private": True}).json()["id"]
    assert client.get(f"{P}/os/chat/channels/{private}/messages", headers=admin).status_code == 404

    # reminders are sent once; Monday brings a summary
    client.post(f"{P}/work/tasks", headers=dev, json={"title": "Remind me", "due_date": date.today().isoformat()})
    monday = datetime.combine(date.today() + timedelta(days=(7 - date.today().weekday()) % 7), datetime.min.time()).replace(hour=9)
    od_scheduler.run_due(db, monday)
    od_scheduler.run_due(db, monday)
    assert db.query(WorkNotification).filter(WorkNotification.user_id == ids["gap_dev"], WorkNotification.text.like("%Remind me")).count() == 1
    assert client.get(f"{P}/os/records/summary", headers=admin).json() and client.get(f"{P}/os/records/summary", headers=dev).json() == []
    db.close()

    assert client.get(f"{P}/os/social", headers=dev).status_code == 403
    assert client.post(f"{P}/os/social/import", headers=admin, files={"file": ("s.csv", b"title,date,views\nnope,2027-01-01,3", "text/csv")}).json()["skipped_lines"] == [2]
    assert client.get(f"{P}/os/github", headers=dev).status_code == 403
    assert client.get(f"{P}/os/github/pull?repo=a/b&number=1", headers=admin).status_code == 400
