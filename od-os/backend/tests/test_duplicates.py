"""Duplicate entry, safe merging and same-named colleges."""
from fastapi.testclient import TestClient

from app.main import app
from app.database.migrate import ensure_schema
from app.database.base import Base
from app.database.session import engine

client = TestClient(app)
P = "/api/v1"


def _admin():
    r = client.post(f"{P}/auth/login", json={"username": "OD_AI_HUB", "password": "test-only-password"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_duplicates_and_same_named_colleges():
    h = _admin()

    def post(path, expect=201, **body):
        r = client.post(P + path, json=body, headers=h)
        assert r.status_code == expect, (path, body, r.text)
        return r.json().get("id")

    state = post("/states", name="Dup State")
    post("/states", 409, name="  dup   STATE ")
    a = post("/districts", name="Dup Alpha", state_id=state)
    post("/districts", 409, name="dup alpha", state_id=state)
    b = post("/districts", name="Dup Beta", state_id=state)
    kind = post("/institution-types", name="Dup Type")
    base = {"name": "Same College", "institution_type_id": kind}
    north = post("/institutions", district_id=a, address="North", **base)
    post("/institutions", 409, district_id=a, address=" north ", **base)
    south = post("/institutions", district_id=a, address="South", **base)
    beta = post("/institutions", district_id=b, address="North", **base)

    course = post("/courses", name="B.Tech", institution_id=north)
    post("/courses", 409, name="b.tech", institution_id=north)
    beta_course = post("/courses", name="B.Tech", institution_id=beta)
    branch = post("/branches", name="CSE", course_id=course)
    post("/branches", 409, name="cse", course_id=course)
    year = dict(branch_id=branch, total_seats=60, student_strength=50)
    post("/academic-years", year_label="1st Year", **year)
    post("/academic-years", 409, year_label="1st year", **year)
    # renaming onto a sibling is refused; saving a record unchanged is not
    assert client.put(f"{P}/courses/{beta_course}", json={"institution_id": north}, headers=h).status_code == 409
    assert client.put(f"{P}/courses/{course}", json={"name": "B.Tech"}, headers=h).status_code == 200

    row = next(y for y in client.get(f"{P}/academic-years").json() if y["branch_id"] == branch)
    assert (row["branch_name"], row["course_name"], row["institution_name"], row["city_name"]) == \
        ("CSE", "B.Tech", "Same College", "Dup Alpha")

    matrix = [c for c in client.get(f"{P}/course-matrix").json()["colleges"] if c["name"] == "Same College"]
    assert sorted(c["city"] for c in matrix) == ["Dup Alpha", "Dup Beta"]

    def colleges():
        return {i["id"] for i in client.get(f"{P}/institutions", params={"limit": 5000}).json() if i["name"] == "Same College"}

    ensure_schema(engine, Base.metadata)  # what every restart runs
    client.post(f"{P}/bulk/deduplicate", headers=h)
    assert colleges() == {north, south, beta}


def test_csv_import_does_not_borrow_a_college_from_another_city():
    h = _admin()
    header = "State,District,Institution Type,Institution,Course\n"
    for row in ("Csv State,Csv Alpha,Csv Type,Csv College,BCA\n", "Csv State,Csv Beta,Csv Type,Csv College,MCA\n"):
        r = client.post(f"{P}/bulk/import-csv", headers=h, files={"file": ("a.csv", header + row, "text/csv")})
        assert r.status_code == 200, r.text
    found = [i for i in client.get(f"{P}/institutions", params={"limit": 5000}).json() if i["name"] == "Csv College"]
    assert sorted(i["district"]["name"] for i in found) == ["Csv Alpha", "Csv Beta"], (found, r.json())
