"""Groq service failure handling (HTTP replaced: no key or network) and draft safety."""
import datetime as dt
import io
import json
import urllib.error

import pytest

from app.config import settings
from app.services import groq_service
from app.services.ai_provider import AIError
from app.services.daily_plan import clock, planner
from tests.test_daily_plan import call, task_body, world  # noqa: F401  (world is a fixture)

SECRET = "gsk_unit_test_secret"
SCHEMA = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}


def reply(content='{"ok": 1}', finish="stop"):
    return lambda: io.BytesIO(json.dumps(
        {"choices": [{"message": {"content": content}, "finish_reason": finish}]}).encode())


def status(code, retry_after=None, error_code=None):
    def raise_it():
        body = json.dumps({"error": {"message": "private detail " + SECRET, "code": error_code}}).encode()
        headers = {"retry-after": str(retry_after)} if retry_after is not None else {}
        raise urllib.error.HTTPError(groq_service.API_URL, code, "x", headers, io.BytesIO(body))
    return raise_it


def timeout():
    raise TimeoutError()


@pytest.fixture
def groq(monkeypatch):
    """Queue up replies; returns the requests made and the pauses taken."""
    monkeypatch.setattr(settings, "GROQ_API_KEY", SECRET)
    monkeypatch.setattr(settings, "GROQ_MODEL", "openai/gpt-oss-120b")
    state = {"queue": [], "sent": [], "slept": []}

    def urlopen(request, timeout=None):
        state["sent"].append(request)
        return state["queue"].pop(0)()

    monkeypatch.setattr(groq_service.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(groq_service.time, "sleep", state["slept"].append)
    return state


def ask():
    return groq_service.generate_json("sys", "user", SCHEMA, "t")


def test_request_is_strict_and_key_only_in_header(groq):
    groq["queue"] = [reply()]
    assert ask() == {"ok": 1}
    request = groq["sent"][0]
    body = json.loads(request.data)
    assert request.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert request.get_header("Authorization") == f"Bearer {SECRET}" and SECRET not in request.data.decode()
    assert body["model"] == "openai/gpt-oss-120b" and body["response_format"]["json_schema"]["strict"] is True
    assert body["reasoning_effort"] == "low" and body["include_reasoning"] is False


def test_other_models_use_only_what_they_support(groq, monkeypatch):
    groq["queue"] = [reply(), reply('```json\n{"ok": 1}\n```')]
    monkeypatch.setattr(settings, "GROQ_MODEL", "qwen/qwen3.8-27b")
    ask()
    monkeypatch.setattr(settings, "GROQ_MODEL", "some/new-model")
    assert ask() == {"ok": 1}
    first, second = (json.loads(r.data) for r in groq["sent"])
    assert first["response_format"]["json_schema"]["strict"] is False and "reasoning_effort" not in first
    assert second["response_format"] == {"type": "json_object"} and "JSON Schema" in second["messages"][0]["content"]


@pytest.mark.parametrize("failure", [status(429, 2), status(503), status(400, error_code="json_validate_failed"),
                                     reply("not json"), reply(""), timeout])
def test_a_passing_problem_is_retried(groq, failure):
    groq["queue"] = [failure, reply()]
    assert ask() == {"ok": 1} and len(groq["sent"]) == 2


@pytest.mark.parametrize("failures,words,calls", [
    ([status(401)], "rejected the API key", 1),
    ([status(403)], "may use the model", 1),
    ([status(404)], "Check GROQ_MODEL", 1),
    ([status(413)], "tokens-per-minute", 1),
    ([status(400)], "HTTP 400", 1),
    ([status(429, 3600)], "Wait 61 minutes", 1),
    ([status(429, 1)] * 3, "rate limit", 3),
    ([status(500)] * 3, "HTTP 500", 3),
    ([timeout] * 2, "Could not reach Groq", 2),
    ([reply("{bad")] * 3, "not valid JSON", 3),
    ([reply("{", "length")], "cut off", 1),
])
def test_a_lasting_problem_is_explained_without_secrets(groq, caplog, failures, words, calls):
    groq["queue"] = list(failures)
    with pytest.raises(AIError) as raised:
        ask()
    assert words in str(raised.value) and len(groq["sent"]) == calls
    assert SECRET not in str(raised.value) + caplog.text and "private detail" not in str(raised.value) + caplog.text


def test_a_failed_or_empty_redraft_keeps_drafts_and_a_good_one_never_doubles(world, monkeypatch):
    w = world
    day = (clock.today() + dt.timedelta(days=60)).isoformat()
    monkeypatch.setattr(planner, "is_configured", lambda: True)
    answer = {"objective": "o", "deadline": "", "questions": [], "tasks": [
        {"person_id": w["dev"]["id"], "title": "Build page", "description": "", "done_when": "Page is live",
         "task_type": "", "estimate_h": 2, "due_at": "", "priority": "high", "source_quote": "Build the page"}]}
    current = {"answer": answer}
    monkeypatch.setattr(planner, "call_model", lambda payload: current["answer"])
    body = {"team_id": w["team"]["id"], "date": day, "text": "Build the page"}
    note = call("POST", "/draft", w["as_mgr"], json=body)["note_id"]

    def titles():
        plan = call("GET", f"/plan?team_id={w['team']['id']}&date={day}", w["as_mgr"])
        return [t["title"] for t in plan["tasks"]]

    for bad in ({}, {"questions": []}, {"tasks": None}):
        current["answer"] = bad
        call("POST", f"/notes/{note}/redraft", w["as_mgr"], expect=502, json={})
        assert titles() == ["Build page"]
    current["answer"] = {"tasks": [], "questions": ["Which page?"]}
    assert call("POST", f"/notes/{note}/redraft", w["as_mgr"], json={})["questions"] == ["Which page?"]
    assert titles() == ["Build page"]
    current["answer"] = answer
    for _ in range(2):
        call("POST", f"/notes/{note}/redraft", w["as_mgr"], json={})
    assert titles() == ["Build page"]
    planner._busy.add(note)
    try:
        call("POST", f"/notes/{note}/redraft", w["as_mgr"], expect=409, json={})
    finally:
        planner._busy.discard(note)


def test_a_large_context_is_trimmed_to_fit():
    context = {"past_manager_edits": [{"before": "x" * 500}] * 12,
               "roster": [{"open_tasks": [{"title": "y" * 200}] * 20}] * 5}
    text = planner._user_text(context, "note", None, 6000)
    assert len(text) <= 6000 and text.endswith("note")


def test_a_redraft_does_not_bring_back_renamed_or_deleted_drafts(world, monkeypatch):
    w = world
    day = (clock.today() + dt.timedelta(days=61)).isoformat()
    monkeypatch.setattr(planner, "is_configured", lambda: True)
    seen = []

    def item(title):
        return {"person_id": w["dev"]["id"], "title": title, "done_when": "Done", "estimate_h": 1,
                "priority": "low", "due_at": "", "source_quote": ""}

    def model(payload):
        seen.append(payload["user"])
        return {"objective": "", "deadline": "", "questions": [], "tasks": [item("Check records"), item("Send list")]}

    monkeypatch.setattr(planner, "call_model", model)
    body = {"team_id": w["team"]["id"], "date": day, "text": "Check the records and send the list"}
    note = call("POST", "/draft", w["as_mgr"], json=body)["note_id"]
    url = f"/plan?team_id={w['team']['id']}&date={day}"
    tasks = {t["title"]: t for t in call("GET", url, w["as_mgr"])["tasks"]}
    call("PATCH", f"/tasks/{tasks['Check records']['id']}", w["as_mgr"], json={"title": "My own wording"})
    call("DELETE", f"/tasks/{tasks['Send list']['id']}", w["as_mgr"], 204)
    out = call("POST", f"/notes/{note}/redraft", w["as_mgr"], json={})
    assert out["drafted"] == 0 and len(out["rejected"]) == 2
    assert [t["title"] for t in call("GET", url, w["as_mgr"])["tasks"]] == ["My own wording"]
    assert "manager_already_handled" in seen[-1] and "Send list" in seen[-1]
