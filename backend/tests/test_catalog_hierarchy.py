"""Institution -> location -> course -> branch -> academic year -> syllabus stays connected."""
from fastapi.testclient import TestClient

from app.bootstrap import ADMIN_PASSWORD, ADMIN_USERNAME
from app.main import app

client = TestClient(app)
API = "/api/v1"


def _auth():
    r = client.post(f"{API}/auth/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _post(path, body, headers, expect=201):
    r = client.post(f"{API}{path}", json=body, headers=headers)
    assert r.status_code == expect, r.text
    return r.json()


def test_connected_hierarchy():
    h = _auth()
    state = _post("/states", {"name": "Hierarchy State"}, h)
    district = _post("/districts", {"name": "Hierarchy District", "state_id": state["id"]}, h)
    kind = _post("/institution-types", {"name": "Hierarchy College"}, h)
    base = {"district_id": district["id"], "institution_type_id": kind["id"]}
    first = _post("/institutions", {
        **base, "name": "Hierarchy One", "city": "Alpha",
        "mapped_courses": [{"course_name": "B.Hier", "branch_specialization": "Physics", "approved_intake": 30}],
    }, h)
    second = _post("/institutions", {**base, "name": "Hierarchy Two", "city": " alpha "}, h)

    cities = client.get(f"{API}/catalog/cities", params={"district_id": district["id"]}).json()
    assert [(c["name"], c["institution_count"]) for c in cities] == [("Alpha", 2)]

    _post("/catalog/institution-courses", {"institution_id": second["id"], "name": "b.hier"}, h)
    _post("/catalog/institution-courses", {"institution_id": second["id"], "name": "B.HIER"}, h, expect=409)
    master = client.get(f"{API}/catalog/courses", params={"search": "B.Hier"}).json()["items"]
    assert [c["institution_count"] for c in master] == [2]

    links = {
        l["institution_id"]: l
        for l in client.get(f"{API}/catalog/institution-courses", params={"course_id": master[0]["id"]}).json()["items"]
    }
    branches = lambda link: client.get(f"{API}/catalog/institution-courses/{link['id']}/branches").json()
    assert [b["name"] for b in branches(links[first["id"]])] == ["Physics"]
    assert branches(links[second["id"]]) == []
    _post(f"/catalog/institution-courses/{links[first['id']]['id']}/branches", {"name": " physics "}, h, expect=409)

    # A syllabus for the current session reuses the intake saved with the institution.
    current = next(s for s in client.get(f"{API}/catalog/sessions").json() if s["is_current"])
    r = client.post(f"{API}/syllabus/upload", headers=h, data={
        "title": "Unit 1", "content_text": "Outline",
        "branch_id": branches(links[first["id"]])[0]["id"], "session_id": current["id"],
    })
    assert r.status_code == 201, r.text
    intakes = client.get(f"{API}/academic-years/overview", params={"institution_id": first["id"]}).json()
    assert [(y["session_label"], y["total_seats"]) for y in intakes] == [(current["label"], 30)]

    # Editing the entry keeps it on the same intake; replacing its PDF serves the new file.
    entry = r.json()
    r = client.put(f"{API}/syllabus/{entry['id']}/file", headers=h, data={"title": "Unit 1 revised"},
                   files={"file": ("u1.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")})
    assert r.status_code == 200, r.text
    edited = r.json()
    assert (edited["title"], edited["academic_year_id"], edited["content_text"]) == (
        "Unit 1 revised", entry["academic_year_id"], "Outline")
    assert edited["file_url"]
    assert client.get(edited["file_url"]).status_code == 200
    assert client.delete(f"{API}/syllabus/{entry['id']}", headers=h).status_code == 204

    # Renaming the master course reaches both institutions.
    assert client.put(f"{API}/catalog/courses/{master[0]['id']}", json={"name": "B.Hier (Hons)"}, headers=h).status_code == 200
    for inst in (first, second):
        programs = client.get(f"{API}/programs", params={"institution_id": inst["id"]}).json()["items"]
        assert [p["course_name"] for p in programs] == ["B.Hier (Hons)"]

    # Parents in use cannot be deleted out from under institutions.
    for path in (f"/states/{state['id']}", f"/districts/{district['id']}", f"/institution-types/{kind['id']}"):
        assert client.delete(f"{API}{path}", headers=h).status_code == 409

    for inst in (first, second):
        assert client.delete(f"{API}/institutions/{inst['id']}", headers=h).status_code == 204
    after = client.get(f"{API}/catalog/courses", params={"search": "B.Hier"}).json()["items"]
    assert [c["institution_count"] for c in after] == [0]

    # Now unused, the parents delete cleanly (and the shared test database stays as it was).
    for path in (f"/institution-types/{kind['id']}", f"/districts/{district['id']}", f"/states/{state['id']}"):
        assert client.delete(f"{API}{path}", headers=h).status_code == 204
