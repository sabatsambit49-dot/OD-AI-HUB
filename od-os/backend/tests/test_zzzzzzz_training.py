"""Teaching answers, getting them back in a chat, and the list of questions nobody taught."""
from fastapi.testclient import TestClient

from app.ai import training
from app.main import app

client = TestClient(app)
P = "/api/v1"


def test_matching():
    assert training.score("What is the course fee?", "course fees") >= training.SURE
    assert training.score("plz tell the addmission date", "admission date") >= training.MAYBE
    assert training.score("admision date", "admission date") >= training.SURE
    assert training.score("what is the course fee", "what is the course duration") < training.SURE
    assert training.score("when is the workshop", "where is the workshop") < training.SURE
    assert training.score("fees for class 10", "fees for class 12") == 0
    assert training.score("free course", "course fee") < training.SURE


def test_teach_and_ask():
    r = client.post(f"{P}/auth/login", json={"username": "OD_AI_HUB", "password": "test-only-password"})
    admin = {"Authorization": "Bearer " + r.json()["access_token"]}

    def ask(text, rid, agent="trained", skill="ask"):
        r = client.post(f"{P}/os/ai/jobs", headers=admin, json={"request_id": rid, "agent": agent, "skill": skill, "input": text})
        assert r.status_code == 201, r.text
        return r.json()

    before = client.get(f"{P}/os/ai/status", headers=admin).json()["usage"]["my_day"]
    unknown = ask("What are the office timings?", "train-ask-1")
    assert unknown["status"] == "done" and "haven't been taught" in unknown["output"]
    ask("office timing", "train-ask-2")
    missed = client.get(f"{P}/os/training", headers=admin).json()["untaught"]
    assert [(m["question"], m["times"]) for m in missed if "office" in m["question"]] == [("What are the office timings?", 2)]

    made = client.post(f"{P}/os/training", headers=admin, json={"question": "Office timings", "other_ways": "when does the office open",
                       "answer": "10 am to 6 pm, Monday to Saturday."})
    assert made.status_code == 201, made.text
    assert not [m for m in client.get(f"{P}/os/training", headers=admin).json()["untaught"] if "office" in m["question"]]
    for n, text in enumerate(("what are the office timings", "When does the office open?")):
        assert ask(text, f"train-ask-{n + 3}")["output"] == "10 am to 6 pm, Monday to Saturday."
    # other chats use it too, without the model, and it costs no quota
    assert ask("office timings", "train-ask-5", "general", "chat")["status"] == "done"
    assert client.get(f"{P}/os/ai/status", headers=admin).json()["usage"]["my_day"] == before
    assert client.post(f"{P}/os/training/try", headers=admin, json={"question": "parking rules"}).json()["would_answer"] is False

    client.put(f"{P}/os/training/{made.json()['id']}", headers=admin, json={"question": "Office timings", "answer": "x", "active": False})
    assert "haven't been taught" in ask("office timings", "train-ask-6")["output"]
    out = client.post(f"{P}/os/training/import", headers=admin,
                      files={"file": ("t.csv", b"question,answer\nRefund policy,No refunds after 7 days\n,bad", "text/csv")}).json()
    assert out == {"imported": 1, "skipped_lines": [3]}
    assert client.get(f"{P}/os/training").status_code == 401


def test_documents_and_tasks(monkeypatch):
    from app.ai import documents, engine

    assert documents.basic("what is 17 + 25?") == "42" and documents.basic("15% of 200") == "30"
    assert documents.basic("9**9**9") is None and documents.basic("class 10") is None and documents.basic("1/0") is None
    text, pages = documents.extract("a.txt", b"Fee is Rs 500 on 12/01/2027. Mail a@b.co")
    assert "Amounts: Rs 500" in documents.figures(text, pages) and "a@b.co" in documents.figures(text, pages)
    long = "word word. " * 3000
    out, notes = documents.run("Do it", "", "x", long, lambda s, p: "ok")
    assert out.count("ok") == documents.MAX_PARTS and any("Only the first" in n for n in notes)

    def login(name, password):
        r = client.post(f"{P}/auth/login", json={"username": name, "password": password})
        return {"Authorization": "Bearer " + r.json()["access_token"]}

    admin = login("OD_AI_HUB", "test-only-password")
    client.post(f"{P}/work/teams", headers=admin, json={"name": "Train Team", "organisation": "OD AI HUB"})
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    team = next(t["id"] for t in setup["teams"] if t["name"] == "Train Team")
    role = next(r["id"] for r in setup["roles"] if r["name"] == "Developer")
    client.post(f"{P}/work/people", headers=admin, json={"username": "train_user", "email": "train_user@example.com",
                "password": "pw-for-tests-1", "team_id": team, "role_id": role})
    user = login("train_user", "pw-for-tests-1")

    def ask(who, rid, **body):
        return client.post(f"{P}/os/ai/jobs", headers=who, json={"request_id": rid, "agent": "trained", "skill": "ask", **body})

    # an untaught question from General AI reaches the trainer too, and the asker hears back
    client.post(f"{P}/os/ai/jobs", headers=user, json={"request_id": "gen-ask-001", "agent": "general", "skill": "chat",
                "input": "Which bus reaches the campus?"})
    assert "Which bus reaches the campus?" in [m["question"] for m in client.get(f"{P}/os/training", headers=admin).json()["untaught"]]
    client.post(f"{P}/os/training", headers=admin, json={"question": "which bus reaches the campus", "answer": "Bus 12"})
    assert any("answered your question" in n["text"] for n in client.get(f"{P}/work/notifications", headers=user).json()["items"])

    task = client.post(f"{P}/os/training", headers=admin, json={"kind": "task", "question": "List the deadlines",
                       "answer": "List every deadline in the document."}).json()
    assert "Attach" in ask(user, "doc-ask-001", input="list the deadlines").json()["output"]
    doc = client.post(f"{P}/os/ai/attach", headers=user, files={"file": ("n.txt", b"Submit by 12/01/2027.", "text/plain")}).json()
    assert ask(admin, "doc-ask-002", input="x", upload_id=doc["id"]).status_code == 400        # someone else's file
    job = ask(user, "doc-ask-003", input="list the deadlines", upload_id=doc["id"]).json()
    assert job["status"] == "waiting"
    seen = []
    monkeypatch.setattr(engine, "URL", "http://127.0.0.1:9")
    while engine.process_one(lambda system, prompt, *a, **k: seen.append((system, prompt)) or "12/01/2027: submit"):
        pass
    done = next(j for j in client.get(f"{P}/os/ai/jobs", headers=user).json() if j["id"] == job["id"])
    assert done["status"] == "done", done
    assert "Dates: 12/01/2027" in done["output"] and f"Taught task: {task['question']}" in done["sources"]
    assert any("List every deadline" in s and "Submit by" in p for s, p in seen)
