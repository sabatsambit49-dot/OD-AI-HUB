"""Regression tests for the security and data-loss fixes."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database.session import SessionLocal
from app.models.course import Course

client = TestClient(app)
P = "/api/v1"


def _login(username, password):
    r = client.post(f"{P}/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def admin():
    return _login("OD_AI_HUB", "test-only-password")


@pytest.fixture(scope="module")
def editor(admin):
    client.post(f"{P}/auth/register", json={"username": "sec_ed", "email": "sec_ed@example.com", "password": "editor-pass-1"})
    uid = next(u["id"] for u in client.get(f"{P}/admin/users/pending", headers=admin).json() if u["username"] == "sec_ed")
    client.post(f"{P}/admin/users/{uid}/approve", json={"role": "editor"}, headers=admin)
    return _login("sec_ed", "editor-pass-1")


def test_self_service_password_reset_is_gone():
    assert client.post(f"{P}/auth/forgot-password", json={"email": "a@example.com"}).status_code == 404
    assert client.post(f"{P}/auth/reset-password", json={"reset_token": "x", "new_password": "y"}).status_code == 404


def test_short_password_rejected():
    r = client.post(f"{P}/auth/register", json={"username": "s", "email": "s@example.com", "password": "  "})
    assert r.status_code == 422


def test_link_preview_needs_login_and_a_public_address(editor):
    assert client.post(f"{P}/process-link", json={"url": "http://example.com"}).status_code == 401
    for url in ("http://127.0.0.1:8000/", "http://localhost/", "http://10.0.0.1/", "http://169.254.169.254/"):
        assert client.post(f"{P}/process-link", json={"url": url}, headers=editor).status_code == 400, url


def test_editor_cannot_bulk_delete(editor):
    r = client.post(f"{P}/bulk/delete-batch", json={"entity_type": "states", "delete_all": True}, headers=editor)
    assert r.status_code == 403


def test_delete_all_courses_respects_city_and_keeps_academy_courses(admin):
    def post(path, body):
        r = client.post(P + path, json=body, headers=admin)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    state = post("/states", {"name": "Sec State", "code": "SS"})
    kind = post("/institution-types", {"name": "Sec Type"})
    names = {}
    for city in ("Sec City A", "Sec City B"):
        district = post("/districts", {"name": city, "state_id": state})
        college = post("/institutions", {"name": city + " College", "state_id": state,
                                         "district_id": district, "institution_type_id": kind})
        names[city] = (district, post("/courses", {"name": city + " Course", "institution_id": college}))
    db = SessionLocal()
    academy = Course(name="Academy only", institution_id=None)
    db.add(academy)
    db.commit()
    academy_id = academy.id

    district_a, course_a = names["Sec City A"]
    listed = client.get(f"{P}/courses?district_id={district_a}").json()
    assert [c["id"] for c in listed] == [course_a]
    r = client.post(f"{P}/bulk/delete-batch", headers=admin,
                    json={"entity_type": "courses", "delete_all": True, "district_id": district_a})
    assert r.json()["deleted"] == 1
    client.post(f"{P}/bulk/delete-batch", headers=admin, json={"entity_type": "courses", "delete_all": True})
    db.expire_all()
    assert db.get(Course, academy_id) is not None
    db.close()


def test_bad_references_and_values_give_clear_errors(editor):
    r = client.post(f"{P}/courses", json={"name": "orphan", "institution_id": 999999}, headers=editor)
    assert r.status_code == 400 and "does not exist" in r.json()["detail"]
    body = {"branch_id": 1, "year_label": "x", "total_seats": -1, "student_strength": 0}
    assert client.post(f"{P}/academic-years", json=body, headers=editor).status_code == 422
    assert client.post(f"{P}/enquiries", json={"name": "Test", "phone": "abcdefgh"}).status_code == 422
    r = client.post(f"{P}/enquiries", json={"name": "Test", "phone": "+91 98765 43210", "email": ""})
    assert r.status_code == 201, r.text


def test_admin_can_set_a_password(admin, editor):
    uid = next(u["id"] for u in client.get(f"{P}/admin/users/all", headers=admin).json() if u["username"] == "sec_ed")
    assert client.post(f"{P}/admin/users/{uid}/password", json={"password": "short"}, headers=admin).status_code == 400
    assert client.post(f"{P}/admin/users/{uid}/password", json={"password": "a-new-password"}, headers=admin).status_code == 200
    assert client.get(f"{P}/auth/me", headers=editor).status_code == 401
    _login("sec_ed", "a-new-password")
