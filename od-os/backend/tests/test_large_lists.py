"""Paging of long lists, the course finder, and the all-India importer."""
from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.database.session import engine
from app.main import app
from import_colleges import course_names, import_colleges, tidy, tidy_address

client = TestClient(app)
P = "/api/v1"


def _rows():
    base = {"State / UT": "Paging State", "District": "Paging City", "Institution Type": "Affiliated College"}
    rows = [{**base, "Institution Name": f"Paging College {n:03}", "Address": "Road, Town, Road, Town",
             "Courses & Programs Offered": "PAGING COURSE (UG, 2026-27) | PAGING COURSE (UG, 2025-26)"}
            for n in range(130)]
    rows.append({**base, "Institution Name": "PAGING NURSING SCHOOL", "Address": "", "Courses & Programs Offered": ""})
    rows.append({**base, "District": "Ganjam", "Institution Name": "Known Alias", "Address": ""})
    return rows


def _import():
    with engine.begin() as conn:
        return import_colleges(conn, _rows(), {"Known Alias"})


def test_cleaning_helpers():
    assert tidy("GOVT COLLEGE OF NURSING") == "Govt College of Nursing"
    assert tidy_address("Road, Town,  Road, Town, District") == "Road, Town, District"
    assert course_names("MBA (PG, 2026-27) | MBA (PG, 2025-26) | BCA (UG, 2026-27)") == ["MBA", "BCA"]


def test_import_adds_once_then_lists_come_in_pages():
    with TestClient(app):  # startup creates the tables
        first, second = _import(), _import()
        assert (first["colleges"], first["courses"], first["already_there"]) == (131, 130, 1)
        assert (second["colleges"], second["courses"], second["already_there"]) == (0, 0, 132)

        r = client.get(f"{P}/institutions", params={"q": "paging college"})
        assert (len(r.json()), r.headers["x-total-count"]) == (100, "130")
        rest = client.get(f"{P}/institutions", params={"q": "paging college", "skip": 100})
        assert len(rest.json()) == 30

        r = client.post(f"{P}/institutions/search", params={"limit": 20}, json={"query": "Paging College"})
        assert (len(r.json()), r.headers["x-total-count"]) == (20, "130")

        city = r.json()[0]["district_id"]
        r = client.get(f"{P}/courses", params={"district_id": city, "limit": 10})
        assert (len(r.json()), r.headers["x-total-count"]) == (10, "130")

        page = client.get(f"{P}/course-matrix", params={"course": "Paging Course", "limit": 50, "skip": 100}).json()
        assert (page["total"], len(page["colleges"])) == (130, 30)
        assert "Paging Course" in page["courses"]
        one = client.get(f"{P}/course-matrix", params={"course": "Paging Course", "q": "college 007"}).json()
        assert [c["name"] for c in one["colleges"]] == ["Paging College 007"]

        # college courses stay out of the Academy catalogue
        token = client.post(f"{P}/auth/login", json={"username": "OD_AI_HUB", "password": "test-only-password"}).json()
        academy = client.get(f"{P}/admin/academy/courses", headers={"Authorization": "Bearer " + token["access_token"]})
        assert academy.status_code == 200
        assert "Paging Course" not in academy.text
