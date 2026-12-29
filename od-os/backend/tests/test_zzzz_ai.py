"""OD Intelligence: queue, quotas, private history, review, memory and actions. The model is faked."""
import itertools

from app.database.session import SessionLocal
from fastapi.testclient import TestClient

from app.ai import engine
from app.main import app
from app.routers import od_ai

client = TestClient(app)
P = "/api/v1"
numbers = itertools.count()


def _login(name, password="pw-for-tests-1"):
    r = client.post(f"{P}/auth/login", json={"username": name, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_agents(monkeypatch, tmp_path):
    admin = _login("OD_AI_HUB", "test-only-password")
    client.post(f"{P}/work/teams", headers=admin, json={"name": "AI Tests", "organisation": "Ciinzo"})
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    team = next(t["id"] for t in setup["teams"] if t["name"] == "AI Tests")
    roles = {r["name"]: r["id"] for r in setup["roles"]}
    who = {}
    for name, role in [("ai_writer", "Social Media Executive"), ("ai_head", "Marketing Head"), ("ai_dev", "Developer")]:
        client.post(f"{P}/work/people", headers=admin, json={"username": name, "email": name + "@example.com",
                    "password": "pw-for-tests-1", "team_id": team, "role_id": roles[role]})
        who[name] = _login(name)
    writer, head, dev = who["ai_writer"], who["ai_head"], who["ai_dev"]
    brands = client.get(f"{P}/marketing/brands", headers=writer).json()
    brand, other = f"brand:{brands[0]['id']}", f"brand:{brands[1]['id']}"

    def ask(user, agent="marketing", skill="caption", scope=brand, text="AI course for students", rid=None):
        return client.post(f"{P}/os/ai/jobs", headers=user, json={"request_id": rid or f"req-{next(numbers):05}",
                           "agent": agent, "skill": skill, "scope": scope, "input": text})

    seen = []
    def fake(system, prompt, model=None):
        seen.append(system + "\n" + prompt)
        assert len(system) + len(prompt) <= engine.PROMPT_BUDGET
        return "- Write the outline | high\n- Record the video | low"

    def run():
        while engine.process_one(fake):
            pass

    assert ask(dev).status_code == 403                      # no marketing role
    first = ask(writer, rid="same-request-1").json()
    assert ask(writer, rid="same-request-1").json()["id"] == first["id"]
    second = ask(writer).json()
    assert second["ahead"] >= 1
    assert ask(writer).status_code == 429                   # two already waiting
    run()
    job = client.get(f"{P}/os/ai/jobs", headers=writer).json()[-1]
    assert job["status"] == "done"
    url = f"{P}/os/ai/jobs/{job['id']}"

    # private until sent for review; no self-approval; the correction becomes memory
    assert client.post(url + "/review", headers=head, json={"approve": True}).status_code == 404
    assert client.post(url + "/submit", headers=writer, json={}).status_code == 200
    assert client.post(url + "/review", headers=writer, json={"approve": True}).status_code == 403
    assert client.post(url + "/review", headers=head, json={"approve": True, "text": "ZEBRA approved caption for AI students"}).status_code == 200
    ask(writer); run()
    assert "ZEBRA" in seen[-1]
    ask(writer, scope=other); run()
    assert "ZEBRA" not in seen[-1]                          # same brand only

    # preferences reach the prompt
    client.put(f"{P}/os/ai/preference", headers=writer, json={"text": "Short and no emojis"})
    ask(writer); run()
    assert "no emojis" in seen[-1]

    # tasks only when confirmed, and only once
    plan = ask(dev, "project", "tasks", "", "Make an intro video").json(); run()
    mine = lambda: client.get(f"{P}/work/tasks", headers=dev, params={"scope": "mine"}).json()
    assert not any(t["title"] == "Record the video" for t in mine())
    add = lambda user: client.post(f"{P}/os/ai/jobs/{plan['id']}/tasks", headers=user, json={"tasks": [{"title": "Record the video"}]})
    assert add(writer).status_code == 404
    assert add(dev).status_code == 200
    assert add(dev).status_code == 400
    assert sum(t["title"] == "Record the video" for t in mine()) == 1

    made = client.post(f"{url}/content", headers=writer, json={"title": "From AI"})
    assert made.status_code == 200, made.text

    # follow-ups remember the chat; uploaded files are read; folders limit what is read
    from app.routers import od_records
    from app.ai import knowledge
    monkeypatch.setattr(od_records, "FILES_DIR", str(tmp_path))
    monkeypatch.setattr(knowledge, "FILES_DIR", str(tmp_path))
    up = client.post(f"{P}/os/files", headers=dev, files={"file": ("leave.txt", b"Leave policy: casual leave is QUOKKA days", "text/plain")}).json()
    assert client.post(f"{P}/os/records/document", headers=dev, json={"data": {"title": "Policies", "folder": "OD AI Hub", "file": up}}).status_code == 201
    one = ask(dev, "hr", "policy", "", "What is the casual leave policy?").json(); run()
    assert "QUOKKA" in seen[-1]
    two = client.post(f"{P}/os/ai/jobs", headers=dev, json={"request_id": "follow-up-1", "agent": "hr", "skill": "policy",
                      "input": "and sick days?", "thread_id": one["id"]}).json()
    assert two["thread_id"] == one["id"]; run()
    assert "Earlier in this chat" in seen[-1]
    assert client.post(f"{P}/os/ai/jobs", headers=writer, json={"request_id": "steal-thread-1", "agent": "hr", "skill": "policy",
                       "input": "x", "thread_id": one["id"]}).status_code == 400
    assert client.post(f"{P}/os/ai/jobs/{one['id']}/rating", headers=dev, json={"rating": 1}).json()["rating"] == 1
    assert ask(dev, "founder", "plan", "", "x").status_code == 403
    assert client.get(f"{P}/os/ai/dataset", headers=dev).status_code == 403
    assert "ZEBRA" in client.get(f"{P}/os/ai/dataset", headers=admin).text
    client.put(f"{P}/os/ai/preference", headers=writer, json={"text": ""})

    # engine down: fails politely and is not counted
    used = client.get(f"{P}/os/ai/status", headers=writer).json()["usage"]["my_day"]
    broken = ask(writer).json()
    def down(*_):
        raise ConnectionError
    engine.process_one(down)
    assert client.get(f"{P}/os/ai/jobs", headers=writer).json()[0]["status"] == "failed"
    assert client.get(f"{P}/os/ai/status", headers=writer).json()["usage"]["my_day"] == used

    monkeypatch.setitem(od_ai.LIMITS, "my_day", used)
    assert ask(writer).status_code == 429


def test_calculated_and_checked():
    from types import SimpleNamespace
    from app.ai import engine, quality

    assert quality.task_lines("**Task:** x\n1. Book room | High\n- Invite people\n- Print notes | low") == [
        "- Book room | high", "- Invite people | medium", "- Print notes | low"]
    calls = []

    def once_wrong(system, prompt, *args, **extra):
        calls.append(system)
        return "Run the workshop" if len(calls) == 1 else "- Book room | low\n- Invite | high\n- Teach | medium"

    job = SimpleNamespace(agent="project", skill="tasks")
    text, notes = engine.answer_for(job, "s", "Request: run a workshop", once_wrong)
    assert len(calls) == 2 and len(text.splitlines()) == 3 and not notes
    note = quality.warnings("marketing", "plan", "Two posts for a workshop, under 5 words", "Monday: a free 2 hour workshop post now")
    assert any("free" in n and "2 hour" in n for n in note) and any("Longer than asked" in n for n in note)
    assert not quality.warnings("marketing", "caption", "workshop on Friday", "1. Join us Friday\n2. See you\n3. Come along")

    db = SessionLocal()
    from app.models.user import User
    from app.services.od_access import Who
    who = Who(db, db.query(User).filter(User.username == "OD_AI_HUB").one())
    out = quality.assign(who, "", "write notes, book room")
    assert out.startswith("- write notes | ") and "Open tasks before this" in out
    assert "Overdue" in quality.activity(who, 1) and quality.focus(who)
    db.close()
