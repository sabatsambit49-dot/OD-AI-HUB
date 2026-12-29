"""End-to-end tests for the standard CSV import, recycle bin and raw-data converter.

Run from backend/:   python -m pytest tests -q
"""
import csv
import io
import os
import sys

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
P = "/api/v1"
HEAD = ["State", "District", "Type", "Institution", "Address", "Course", "Description", "Branch",
        "Year", "Total Seats", "Enrolled Students", "Syllabus Title", "Syllabus Content"]
BIN_DIR = os.environ["RECYCLE_BIN_DIR"]


def _auth():
    r = client.post(f"{P}/auth/login", json={"username": "OD_AI_HUB", "password": "test-only-password"})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


H = _auth()


def _csv(rows, headers=HEAD):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(headers)
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def _upload(path, name, data, **extra):
    return client.post(f"{P}{path}", headers=H, files={"file": (name, data, "text/csv")}, **extra)


def _row(**kw):
    base = dict(zip(HEAD, [""] * len(HEAD)))
    base.update(kw)
    return [base[h] for h in HEAD]


def test_100_rows_50_fail_go_to_recycle_bin():
    good = [_row(**{"State": "Odisha", "District": "Berhampur", "Type": "College",
                    "Institution": f"Good College {i}"}) for i in range(50)]
    bad = [_row(**{"Institution": f"Bad College {i}"}) for i in range(25)]                 # cannot be created (no State/District/Type)
    bad += [_row(**{"State": "Odisha", "District": "Berhampur", "Type": "College",
                    "Institution": "Good College 1", "Course": "BCA", "Branch": "General", "Year": "1st",
                    "Total Seats": "many"}) for _ in range(25)]                             # bad number
    rows = good + bad
    assert len(rows) == 100

    dry = _upload("/bulk/validate", "colleges.csv", _csv(rows)).json()
    assert (dry["total_rows"], dry["failed"], dry["accuracy"]) == (100, 50, 50.0)
    assert not os.path.exists(os.path.join(BIN_DIR, "collegesbin.csv")), "dry run must not write a bin file"

    res = _upload("/bulk/import-csv", "colleges.csv", _csv(rows)).json()
    assert res["saved"] == 50 and res["failed"] == 50 and res["total_rows"] == 100
    assert res["bin_file"] == "collegesbin.csv" and res["bin_rows"] == 50
    assert {e["code"] for e in res["errors"]} == {"E_MISSING", "E_NUMBER"}

    # the bin holds exactly the 50 remaining rows, in the original columns + Error
    with open(os.path.join(BIN_DIR, "collegesbin.csv"), encoding="utf-8-sig", newline="") as fh:
        bin_rows = list(csv.DictReader(fh))
    assert len(bin_rows) == 50
    assert list(bin_rows[0].keys()) == HEAD + ["Error"]
    assert all(r["Error"] for r in bin_rows)
    assert len(client.get(f"{P}/institutions", params={"limit": 5000}).json()) == 50

    listing = client.get(f"{P}/bulk/recycle-bin", headers=H).json()["files"]
    assert [(f["name"], f["rows"]) for f in listing] == [("collegesbin.csv", 50)]


def test_reimport_from_bin_keeps_only_remaining_rows():
    # fix the 25 "missing parent" rows by creating their parents first, then re-import the bin
    fix = _csv([_row(State="Odisha", District="Berhampur", Type="College", Institution=f"Bad College {i}")
                for i in range(25)])
    assert _upload("/bulk/import-csv", "fix.csv", fix).json()["saved"] == 25

    res = client.post(f"{P}/bulk/recycle-bin/collegesbin.csv/import", headers=H).json()
    # 25 rows are still broken (bad number); the other 25 (institution now exists) pass
    assert res["total_rows"] == 50 and res["saved"] + res["duplicates"] == 25 and res["failed"] == 25
    with open(os.path.join(BIN_DIR, "collegesbin.csv"), encoding="utf-8-sig", newline="") as fh:
        assert len(list(csv.DictReader(fh))) == 25

    # nothing is left once everything passes: file is deleted
    open(os.path.join(BIN_DIR, "collegesbin.csv"), "w").close()  # simulate user emptying -> remove through API
    assert client.delete(f"{P}/bulk/recycle-bin/collegesbin.csv", headers=H).status_code == 200
    assert client.get(f"{P}/bulk/recycle-bin", headers=H).json()["files"] == []


def test_bin_path_traversal_is_rejected():
    for name in ("..%2Fsecret.csv", "..\\x.csv", "notcsv.txt"):
        assert client.get(f"{P}/bulk/recycle-bin/{name}/download", headers=H).status_code == 404


def test_one_standard_file_fills_every_section():
    rows = [
        _row(State="Kerala"),
        _row(State="Kerala", District="Kochi"),
        _row(Type="University"),
        _row(State="Kerala", District="Kochi", Type="University", Institution="Kochi Uni", Address="MG Road"),
        _row(State="Kerala", District="Kochi", Type="University", Institution="Kochi Uni", Course="B.Sc. Physics"),
        _row(Institution="Kochi Uni", Course="B.Sc. Physics", Branch="Hons"),
        _row(Institution="Kochi Uni", Course="B.Sc. Physics", Branch="Hons", Year="1st Year", **{"Total Seats": "100", "Enrolled Students": "90"}),
        _row(Institution="Kochi Uni", Course="B.Sc. Physics", Branch="Hons", Year="1st Year", **{"Syllabus Title": "Sem 1", "Syllabus Content": "Mechanics"}),
    ]
    res = _upload("/bulk/import-csv", "master.csv", _csv(rows)).json()
    assert res["failed"] == 0 and res["accuracy"] == 100.0
    for section in ("states", "districts", "types", "institutions", "courses", "branches", "years", "syllabus"):
        assert res["created"].get(section) == 1, (section, res["created"])
    years = client.get(f"{P}/academic-years").json()
    assert any(y["total_seats"] == 100 and y["student_strength"] == 90 for y in years)
    # importing it again creates nothing new
    again = _upload("/bulk/import-csv", "master.csv", _csv(rows)).json()
    assert again["failed"] == 0 and again["saved"] == 1 and again["duplicates"] == 7  # only the year row re-applies its numbers


def test_unrecognised_header_is_a_clear_file_error():
    r = _upload("/bulk/import-csv", "x.csv", b"foo,bar\n1,2\n")
    assert r.status_code == 400 and "Convert raw data" in r.json()["detail"] and "'foo'" in r.json()["detail"]


def test_raw_college_list_converts_to_standard():
    raw = b"Sl No,Name of College,Remarks\n1,Raw College A,x\n2,Raw College B,y\n3,,\n"
    r = client.post(f"{P}/bulk/convert", headers=H, files={"file": ("list.csv", raw, "text/csv")},
                    data={"category": "institutions",
                          "defaults": '{"state": "Odisha", "district": "Puri", "type": "College"}'})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"] == "list_standard.csv" and body["rows"] == 2
    rep = body["report"]
    assert rep["mapped_columns"] == {"Name of College": "Institution"} and rep["ignored_columns"] == ["Sl No", "Remarks"]
    assert rep["failed"] == 0 and rep["accuracy"] == 100.0
    parsed = list(csv.DictReader(io.StringIO(body["csv_text"])))
    assert [p["Institution"] for p in parsed] == ["Raw College A", "Raw College B"]
    assert parsed[0]["State"] == "Odisha" and parsed[0]["Type"] == "College"
    # converted file imports as-is
    res = _upload("/bulk/import-csv", "list_standard.csv", body["csv_text"].encode()).json()
    assert res["saved"] == 2 and res["failed"] == 0

    # without defaults the same raw list is reported as inaccurate (rows would fail)
    r2 = client.post(f"{P}/bulk/convert", headers=H, files={"file": ("list2.csv", b"College\nRaw College Z\n", "text/csv")},
                     data={"category": "institutions"}).json()
    assert r2["report"]["failed"] == 1 and r2["report"]["accuracy"] == 0.0


def test_standard_template_downloads():
    r = client.get(f"{P}/bulk/template")
    assert r.status_code == 200 and r.text.splitlines()[0] == ",".join(HEAD)


# ---------------------------------------------------------------------------------------
# Gemini-assisted conversion (Gemini itself is mocked: no key or network needed)
# ---------------------------------------------------------------------------------------
import json  # noqa: E402
from app.config import settings  # noqa: E402
from app.services import gemini_service  # noqa: E402


def _fake_gemini(monkeypatch, handler):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")

    def fake_post(payload):
        prompt = payload["contents"][0]["parts"][0]["text"]
        rows = json.loads(prompt.split("Raw rows (JSON):\n", 1)[1])
        return {"candidates": [{"content": {"parts": [{"text": json.dumps({"rows": handler(rows)})}]}}]}

    monkeypatch.setattr(gemini_service, "_post", fake_post)


def _convert(raw, ai=True, **data):
    return client.post(f"{P}/bulk/convert", headers=H, files={"file": ("messy.csv", raw, "text/csv")},
                       data={"category": "institutions", "use_ai": "true" if ai else "false", **data})


def test_ai_status_reports_key_presence(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    assert client.get(f"{P}/bulk/ai-status", headers=H).json()["available"] is False
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "k")
    body = client.get(f"{P}/bulk/ai-status", headers=H).json()
    assert body["available"] is True and "k" not in json.dumps(body).replace("max_rows", "")


def test_ai_conversion_splits_combined_cells(monkeypatch):
    def handler(rows):
        out = []
        for r in rows:
            name, city = [p.strip() for p in r["Details"].split(",")]
            out.append({"institution": name, "district": city, "state": "Odisha", "type": "University"})
        return out
    _fake_gemini(monkeypatch, handler)
    r = _convert(_csv([["1", "AI Uni One, Cuttack"], ["2", "AI Uni Two, Puri"]], headers=["Sl", "Details"]))
    assert r.status_code == 200, r.text
    body = r.json()
    rows = list(csv.DictReader(io.StringIO(body["csv_text"])))
    assert [(x["Institution"], x["District"]) for x in rows] == [("AI Uni One", "Cuttack"), ("AI Uni Two", "Puri")]
    assert body["report"]["failed"] == 0 and body["report"]["ai"]["used"] is True
    assert body["report"]["ai"]["rows_fallback"] == 0


def test_ai_failure_falls_back_to_rule_based_per_chunk(monkeypatch):
    _fake_gemini(monkeypatch, lambda rows: [{}, {}])       # wrong row count -> invalid answer
    r = _convert(b"College Name\nFallback College\n", ai=True, defaults='{"state":"Odisha","district":"Puri","type":"College"}')
    body = r.json()
    assert r.status_code == 200 and body["report"]["ai"]["rows_fallback"] == 1
    rows = list(csv.DictReader(io.StringIO(body["csv_text"])))
    assert rows[0]["Institution"] == "Fallback College" and rows[0]["State"] == "Odisha"
    assert body["report"]["ai"]["notes"]


def test_ai_without_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    r = _convert(b"College Name\nX\n")
    assert r.status_code == 400 and "GEMINI_API_KEY" in r.json()["detail"]


def test_ai_off_still_uses_rules(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    r = _convert(b"College Name\nPlain College\n", ai=False,
                 defaults='{"state":"Odisha","district":"Puri","type":"College"}')
    assert r.status_code == 200 and r.json()["report"]["ai"] is None


def test_ai_handles_a_large_file_in_parallel_and_keeps_order(monkeypatch):
    def handler(rows):
        return [{"institution": r["College Name"].upper(), "state": "Odisha", "district": "Puri", "type": "College"} for r in rows]
    _fake_gemini(monkeypatch, handler)
    monkeypatch.setattr(settings, "GEMINI_MAX_ROWS", 2000)
    names = [f"big college {i}" for i in range(900)]
    r = _convert(_csv([[n] for n in names], headers=["College Name"]))
    assert r.status_code == 200, r.text
    got = [x["Institution"] for x in csv.DictReader(io.StringIO(r.json()["csv_text"]))]
    assert got == [n.upper() for n in names]                       # order preserved across chunks
    assert r.json()["report"]["ai"]["rows_fallback"] == 0


def test_ai_row_limit_is_configurable(monkeypatch):
    _fake_gemini(monkeypatch, lambda rows: [{} for _ in rows])
    monkeypatch.setattr(settings, "GEMINI_MAX_ROWS", 5)
    r = _convert(_csv([[f"c{i}"] for i in range(6)], headers=["College Name"]))
    assert r.status_code == 400 and "up to 5 rows" in r.json()["detail"]


def test_syllabus_pdf_upload_list_and_delete():
    rows = [_row(State="Odisha", District="Puri", Type="College", Institution="Syl College", Course="BCA",
                 Branch="General", Year="1st Year")]
    assert _upload("/bulk/import-csv", "syl.csv", _csv(rows)).json()["failed"] == 0
    year_id = [y for y in client.get(f"{P}/academic-years").json() if y["year_label"] == "1st Year"][-1]["id"]

    def up(name, data, title="Sem 1"):
        return client.post(f"{P}/syllabus/upload", headers=H, data={"academic_year_id": year_id, "title": title},
                           files={"file": (name, data, "application/pdf")})

    assert up("fake.pdf", b"not a pdf at all").status_code == 400            # header check, not just extension
    assert up("x.txt", b"%PDF-1.4 hi").status_code == 400                     # wrong extension
    assert client.post(f"{P}/syllabus/upload", headers=H,
                       data={"academic_year_id": year_id, "title": "empty"}).status_code == 400   # no file, no text

    ok = up("sem1.pdf", b"%PDF-1.4\n%fake body\n")
    assert ok.status_code == 201, ok.text
    url = ok.json()["file_url"]
    path = os.path.join(os.environ["UPLOAD_DIR"], os.path.basename(url))
    assert os.path.isfile(path)

    listing = client.get(f"{P}/syllabus").json()
    mine = [s for s in listing if s["id"] == ok.json()["id"]][0]
    assert (mine["institution_name"], mine["course_name"], mine["branch_name"], mine["year_label"]) == \
           ("Syl College", "BCA", "General", "1st Year")
    assert len(client.get(f"{P}/syllabus", params={"institution_id": mine["institution_id"]}).json()) == 1

    assert client.delete(f"{P}/syllabus/{mine['id']}", headers=H).status_code == 204
    assert not os.path.exists(path), "the PDF file should be removed with its entry"


def test_institution_search_returns_more_than_50():
    rows = [_row(State="Odisha", District="Ganjam", Type="College", Institution=f"Search College {i:03d}") for i in range(89)]
    assert _upload("/bulk/import-csv", "many.csv", _csv(rows)).json()["saved"] == 89
    found = client.post(f"{P}/institutions/search", json={"query": "Search College"}).json()
    assert len(found) == 89
    assert [i["name"] for i in found] == sorted(i["name"] for i in found)
