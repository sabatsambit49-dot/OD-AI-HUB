"""Regression and security tests covering all 34 audit fixes."""
import os
from datetime import datetime, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.database.session import SessionLocal, engine
from app.database.migrate import deduplicate_and_trim_all
from app.models.academy_category import AcademyCategory
from app.models.course import Course
from app.models.district import District
from app.models.institution import Institution
from app.models.institution_type import InstitutionType
from app.models.institution_program import InstitutionProgram
from app.models.state import State
from app.utils.auth_utils import create_reset_token

client = TestClient(app)
P = "/api/v1"


def _login(username="OD_AI_HUB", password="admin123"):
    r = client.post(f"{P}/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_forgot_password_never_leaks_token_or_enumeration():
    r1 = client.post(f"{P}/auth/forgot-password", json={"email": "odaihubadmin@gmail.com"})
    r2 = client.post(f"{P}/auth/forgot-password", json={"email": "nobody-exists@example.com"})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json() == r2.json()
    assert "reset_token" not in r1.json()


def test_logout_revokes_token_and_rejects_reset_jwt_as_access():
    token = _login()
    assert client.get(f"{P}/auth/me", headers=_headers(token)).status_code == 200

    # Logout revokes session
    assert client.post(f"{P}/auth/logout", headers=_headers(token)).status_code == 200
    assert client.get(f"{P}/auth/me", headers=_headers(token)).status_code == 401

    # Reset token cannot be used on authenticated API routes
    reset_tok = create_reset_token("odaihubadmin@gmail.com")
    assert client.get(f"{P}/auth/me", headers=_headers(reset_tok)).status_code == 401


def test_register_requires_strong_password_and_user_delete_cascades_sessions():
    # Weak password rejected
    weak = client.post(f"{P}/auth/register", json={
        "username": "weakuser",
        "email": "weak@example.com",
        "password": "123",
    })
    assert weak.status_code == 422

    # Valid registration -> approve -> login -> delete must succeed cleanly
    reg = client.post(f"{P}/auth/register", json={
        "username": "deletable_user",
        "email": "deletable@example.com",
        "password": "StrongPassword123!",
    })
    assert reg.status_code == 201

    admin_h = _headers(_login())
    users = client.get(f"{P}/admin/users/all", headers=admin_h).json()
    target = [u for u in users if u["username"] == "deletable_user"][0]

    assert client.post(f"{P}/admin/users/{target['id']}/approve", json={"role": "editor"}, headers=admin_h).status_code == 200
    user_tok = _login("deletable_user", "StrongPassword123!")

    # Editor must be blocked from batch delete & deduplicate
    assert client.post(
        f"{P}/bulk/delete-batch",
        json={"entity_type": "states", "ids": [99999]},
        headers=_headers(user_tok),
    ).status_code == 403
    assert client.post(f"{P}/bulk/deduplicate", headers=_headers(user_tok)).status_code == 403

    # Admin deleting user who logged in must succeed (BUG-009)
    del_res = client.delete(f"{P}/admin/users/{target['id']}", headers=admin_h)
    assert del_res.status_code == 200, del_res.text


def test_ssrf_protection_on_process_link():
    assert client.post(f"{P}/process-link", json={"url": "https://example.com"}).status_code == 401
    admin_h = _headers(_login())
    for bad in ("http://127.0.0.1:8000/health", "http://169.254.169.254/latest/meta-data/", "http://10.0.0.1/"):
        r = client.post(f"{P}/process-link", json={"url": bad}, headers=admin_h)
        assert r.status_code == 400, (bad, r.text)


def test_pillar_creation_and_no_double_html_encoding_and_blog_xss():
    admin_h = _headers(_login())
    # Create pillar with hero_image_url and '&' character (BUG-010 & BUG-013)
    p = client.post(f"{P}/admin/website/pillars", json={
        "slug": "ai-and-ml",
        "name": "AI & ML",
        "tagline": "Builder's Hub",
        "hero_image_url": "https://example.com/hero.png",
        "status": "published",
    }, headers=admin_h)
    assert p.status_code == 201, p.text
    body = p.json()
    assert body["name"] == "AI & ML"
    assert body["tagline"] == "Builder's Hub"
    assert body["hero_image_url"] == "https://example.com/hero.png"

    # Blog XSS sanitization (BUG-005)
    b = client.post(f"{P}/admin/website/blog-posts", json={
        "slug": "safe-post",
        "title": "Security & AI",
        "body": '<p>Hello</p><script>alert(1)</script><img src=x onerror="alert(2)">',
        "status": "published",
    }, headers=admin_h)
    assert b.status_code == 201, b.text
    saved_body = b.json()["body"]
    assert "<script" not in saved_body.lower()
    assert "onerror" not in saved_body.lower()
    assert "<p>Hello</p>" in saved_body


def test_batch_delete_courses_preserves_academy_courses():
    admin_h = _headers(_login())
    db = SessionLocal()
    try:
        cat = AcademyCategory(slug="test-cat", name="Test & Co", is_active=True)
        db.add(cat)
        db.flush()
        acad_course = Course(title="Academy Python", slug="academy-python", category_id=cat.id, status="published")
        db.add(acad_course)
        db.commit()
        acad_id = acad_course.id
    finally:
        db.close()

    res = client.post(f"{P}/bulk/delete-batch", json={"entity_type": "courses", "delete_all": True}, headers=admin_h)
    assert res.status_code == 200, res.text

    # Academy course must still exist (BUG-011)
    assert client.get(f"{P}/admin/academy/courses/{acad_id}", headers=admin_h).status_code == 200


def test_deduplication_preserves_distinct_institution_types():
    db = SessionLocal()
    try:
        st = State(name="DedupState")
        db.add(st); db.flush()
        dist = District(name="DedupCity", state_id=st.id)
        t1 = InstitutionType(name="DedupSchool")
        t2 = InstitutionType(name="DedupCollege")
        db.add_all([dist, t1, t2]); db.flush()
        i1 = Institution(name="National Academy", district_id=dist.id, institution_type_id=t1.id)
        i2 = Institution(name="National Academy", district_id=dist.id, institution_type_id=t2.id)
        db.add_all([i1, i2]); db.commit()
    finally:
        db.close()

    stats = deduplicate_and_trim_all(engine)
    assert stats["institutions"] == 0


def test_syllabus_fk_check_and_problem_statement_pdf_cleanup_and_event_reg():
    admin_h = _headers(_login())

    # Invalid academic_year_id returns 404, not 500 or orphaned file (BUG-016)
    before_files = set(os.listdir(os.environ["UPLOAD_DIR"])) if os.path.isdir(os.environ["UPLOAD_DIR"]) else set()
    r = client.post(
        f"{P}/syllabus/upload",
        headers=admin_h,
        data={"academic_year_id": 999999, "title": "Orphan Check"},
        files={"file": ("test.pdf", b"%PDF-1.4\nbody\n", "application/pdf")},
    )
    assert r.status_code == 404
    after_files = set(os.listdir(os.environ["UPLOAD_DIR"])) if os.path.isdir(os.environ["UPLOAD_DIR"]) else set()
    assert before_files == after_files

    # Problem statement PDF deleted when statement is deleted (BUG-016)
    ps = client.post(
        f"{P}/problem-statements",
        headers=admin_h,
        data={"title": "Cleanup Test"},
        files={"file": ("ps.pdf", b"%PDF-1.4\nps\n", "application/pdf")},
    )
    assert ps.status_code == 201
    pdf_path = os.path.join(os.environ["UPLOAD_DIR"], os.path.basename(ps.json()["file_url"]))
    assert os.path.isfile(pdf_path)
    assert client.delete(f"{P}/problem-statements/{ps.json()['id']}", headers=admin_h).status_code == 204
    assert not os.path.exists(pdf_path)

    # Event registration returns full EventRegistrationResponse (BUG-017)
    ev = client.post(f"{P}/admin/website/events", json={
        "slug": "future-hack",
        "title": "Future Hack",
        "type": "hackathon",
        "event_date": (datetime.utcnow() + timedelta(days=5)).isoformat(),
        "status": "published",
        "registration_open": True,
    }, headers=admin_h)
    assert ev.status_code == 201, ev.text
    reg = client.post(f"{P}/website/events/{ev.json()['id']}/register", json={
        "name": "=CMD()",
        "phone": "9876543210",
    })
    assert reg.status_code == 200, reg.text
    assert "id" in reg.json() and reg.json()["status"] == "registered"

    # CSV formula injection neutralized (BUG-008)
    csv_resp = client.get(f"{P}/admin/website/event-registrations/export/csv", headers=admin_h)
    assert csv_resp.status_code == 200
    assert "'=CMD()" in csv_resp.text


def test_academic_year_bounds_and_course_update_sync_and_csv_export():
    admin_h = _headers(_login())
    # Negative seats rejected (BUG-018)
    bad_ay = client.post(f"{P}/academic-years", json={
        "year_label": "1st",
        "total_seats": -5,
        "student_strength": 0,
        "branch_id": 1,
    }, headers=admin_h)
    assert bad_ay.status_code == 422

    # Course update syncs title & short_description (BUG-015)
    s = client.post(f"{P}/states", json={"name": "SyncState"}, headers=admin_h).json()
    d = client.post(f"{P}/districts", json={"name": "SyncCity", "state_id": s["id"]}, headers=admin_h).json()
    t = client.post(f"{P}/institution-types", json={"name": "SyncType"}, headers=admin_h).json()
    inst = client.post(f"{P}/institutions", json={"name": "SyncInst", "district_id": d["id"], "institution_type_id": t["id"]}, headers=admin_h).json()
    c = client.post(f"{P}/courses", json={"name": "OldName", "description": "OldDesc", "institution_id": inst["id"]}, headers=admin_h).json()
    upd = client.put(f"{P}/courses/{c['id']}", json={"name": "NewName", "description": "NewDesc"}, headers=admin_h)
    assert upd.status_code == 200

    db = SessionLocal()
    try:
        obj = db.query(Course).filter(Course.id == c["id"]).first()
        assert obj.name == "NewName" and obj.title == "NewName"
        assert obj.description == "NewDesc" and obj.short_description == "NewDesc"
    finally:
        db.close()

    # Graph CSV export handles commas & formula prefixes (BUG-008)
    g = client.post(f"{P}/graph-data/export", json={
        "years": ["=2026"],
        "datasets": [{"label": "Seats, Total", "data": [100]}],
    })
    assert g.status_code == 200
    assert '"Seats, Total"' in g.text and "'=2026" in g.text


def test_coaching_detail_includes_courses():
    admin_h = _headers(_login())
    create_center = client.post(
        f"{P}/coaching",
        json={"name": "Apex Coaching", "city": "Cuttack", "address": "Link Road"},
        headers=admin_h,
    )
    assert create_center.status_code == 201
    coaching_id = create_center.json()["id"]

    try:
        create_course = client.post(
            f"{P}/coaching/{coaching_id}/courses",
            json={"course_name": "JEE Foundation", "price": 25000.0, "description": "12 Months"},
            headers=admin_h,
        )
        assert create_course.status_code == 201, create_course.text

        detail = client.get(f"{P}/coaching/{coaching_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["id"] == coaching_id
        assert body["name"] == "Apex Coaching"
        assert len(body["courses"]) == 1
        assert body["courses"][0]["course_name"] == "JEE Foundation"
    finally:
        client.delete(f"{P}/coaching/{coaching_id}", headers=admin_h)


def test_course_matrix_real_db_crud_and_dedup():
    admin_h = _headers(_login())
    c1 = client.post(
        f"{P}/course-matrix/colleges",
        json={
            "name": "Berhampur University",
            "city": "Berhampur",
            "courses_offered": ["MCA", "M.Sc. Data Science", "MCA"],
        },
        headers=admin_h,
    )
    assert c1.status_code == 201, c1.text
    created_id = c1.json()["id"]

    try:
        # Duplicate college in same city rejected
        dup = client.post(
            f"{P}/course-matrix/colleges",
            json={
                "name": "  berhampur university ",
                "city": "Berhampur",
                "courses_offered": ["MBA"],
            },
            headers=admin_h,
        )
        assert dup.status_code == 409

        matrix = client.get(f"{P}/course-matrix").json()
        assert "M.Sc. Data Science" in matrix["courses"]
        assert "MCA" in matrix["courses"]
        match = [c for c in matrix["colleges"] if c["name"] == "Berhampur University"][0]
        assert match["city"] == "Berhampur"
        assert sorted(match["courses_offered"]) == ["M.Sc. Data Science", "MCA"]

        cities = client.get(f"{P}/course-matrix/cities").json()
        assert "Berhampur" in cities
    finally:
        client.delete(f"{P}/course-matrix/colleges/{created_id}", headers=admin_h)


def test_analytics_multi_institution_aggregate_and_matching_ids():
    admin_h = _headers(_login())
    s = client.post(f"{P}/states", json={"name": "AggState"}, headers=admin_h).json()
    d = client.post(f"{P}/districts", json={"name": "AggCity", "state_id": s["id"]}, headers=admin_h).json()
    t = client.post(f"{P}/institution-types", json={"name": "AggType"}, headers=admin_h).json()

    i1 = client.post(f"{P}/institutions", json={"name": "Agg College One", "district_id": d["id"], "institution_type_id": t["id"]}, headers=admin_h).json()
    i2 = client.post(f"{P}/institutions", json={"name": "Agg College Two", "district_id": d["id"], "institution_type_id": t["id"]}, headers=admin_h).json()

    c1 = client.post(f"{P}/courses", json={"name": "B.Tech", "institution_id": i1["id"]}, headers=admin_h).json()
    c2 = client.post(f"{P}/courses", json={"name": "B.Tech", "institution_id": i2["id"]}, headers=admin_h).json()
    b1 = client.post(f"{P}/branches", json={"name": "CSE", "course_id": c1["id"]}, headers=admin_h).json()
    b2 = client.post(f"{P}/branches", json={"name": "ECE", "course_id": c2["id"]}, headers=admin_h).json()
    client.post(f"{P}/academic-years", json={"year_label": "1st Year", "total_seats": 100, "student_strength": 80, "branch_id": b1["id"]}, headers=admin_h)
    client.post(f"{P}/academic-years", json={"year_label": "1st Year", "total_seats": 200, "student_strength": 160, "branch_id": b2["id"]}, headers=admin_h)

    matching = client.post(f"{P}/institutions/matching-ids", json={"state_name": "AggState", "district_name": "AggCity"}).json()
    assert matching["total"] == 2
    ids = [item["id"] for item in matching["items"]]
    assert set(ids) == {i1["id"], i2["id"]}

    agg = client.post(f"{P}/graph-data/institutions/aggregate", json={"institution_ids": ids}).json()
    assert agg["selected_count"] == 2
    assert agg["total_courses"] == 2
    assert agg["total_branches"] == 2
    assert agg["total_seats"] == 300
    assert agg["total_enrolled"] == 240
    assert agg["occupancy_rate"] == 80.0
    assert len(agg["course_distribution"]) == 1  # Merged B.Tech across both colleges
    assert agg["course_distribution"][0]["total_seats"] == 300
    assert len(agg["institution_breakdown"]) == 2


def test_analytics_institution_programs_year_priority_and_filters():
    token = _login()
    admin_h = _headers(token)
    st = client.post(f"{P}/states", json={"name": "ProgState"}, headers=admin_h).json()
    dt = client.post(f"{P}/districts", json={"name": "ProgCity", "state_id": st["id"]}, headers=admin_h).json()
    it = client.post(f"{P}/institution-types", json={"name": "ProgEng"}, headers=admin_h).json()

    i1 = client.post(f"{P}/institutions", json={"name": "Prog College Current", "district_id": dt["id"], "institution_type_id": it["id"]}, headers=admin_h).json()
    i2 = client.post(f"{P}/institutions", json={"name": "Prog College Prior", "district_id": dt["id"], "institution_type_id": it["id"]}, headers=admin_h).json()
    i3 = client.post(f"{P}/institutions", json={"name": "Prog College Empty", "district_id": dt["id"], "institution_type_id": it["id"]}, headers=admin_h).json()

    db = SessionLocal()
    try:
        db.add_all([
            # i1 has both 2025-26 and 2026-27 -> 2026-27 must win without double-counting
            InstitutionProgram(
                institution_id=i1["id"],
                course_name="COMPUTER SCIENCE & ENGINEERING",
                program_level="UG",
                stream="Engineering & Tech",
                academic_year="2025-26",
                approved_intake=60,
                enrolled_students=None,
                data_source="AICTE 2025-26 Approved Intake",
            ),
            InstitutionProgram(
                institution_id=i1["id"],
                course_name="COMPUTER SCIENCE & ENGINEERING",
                program_level="UG",
                stream="Engineering & Tech",
                academic_year="2026-27",
                approved_intake=120,
                enrolled_students=None,
                data_source="AICTE 2026-27 Live",
            ),
            InstitutionProgram(
                institution_id=i1["id"],
                course_name="MASTER OF BUSINESS ADMINISTRATION",
                program_level="PG",
                stream="Management",
                academic_year="2026-27",
                approved_intake=60,
                enrolled_students=None,
                data_source="AICTE 2026-27 Live",
            ),
            # i2 has 2025-26 only
            InstitutionProgram(
                institution_id=i2["id"],
                course_name="MECHANICAL ENGINEERING",
                program_level="Diploma",
                stream="Engineering & Tech",
                academic_year="2025-26",
                approved_intake=60,
                enrolled_students=None,
                data_source="AICTE 2025-26 Approved Intake",
            ),
        ])
        db.commit()
    finally:
        db.close()

    # has_programs & program_level filtering on /search-paged and /matching-ids
    paged_all = client.post(
        f"{P}/institutions/search-paged",
        json={"state_name": "ProgState", "district_name": "ProgCity", "has_programs": True},
    ).json()
    assert paged_all["total"] == 2
    assert {item["id"] for item in paged_all["items"]} == {i1["id"], i2["id"]}

    paged_pg = client.post(
        f"{P}/institutions/search-paged",
        json={"state_name": "ProgState", "district_name": "ProgCity", "program_level": "PG"},
    ).json()
    assert paged_pg["total"] == 1
    assert paged_pg["items"][0]["id"] == i1["id"]

    ids = [i1["id"], i2["id"], i3["id"]]
    agg = client.post(
        f"{P}/graph-data/institutions/aggregate",
        json={"institution_ids": ids, "sync_live": False},
    ).json()
    assert agg["selected_count"] == 3
    assert agg["total_seats"] == 240  # 120 + 60 (from i1 2026-27) + 60 (from i2 2025-26)
    assert agg["reported_enrolled_students"] is None
    cov = agg["coverage_summary"]
    assert cov["enrolled_reporting_status"] == "not_reported"
    assert cov["colleges_with_2026_27_data"] == 1
    assert cov["colleges_with_older_data_only"] == 1
    assert cov["colleges_without_course_data"] == 1
    assert [m["institution_name"] for m in cov["colleges_missing_data"]] == ["Prog College Empty"]
    assert cov["colleges_missing_data"][0]["institution_id"] == i3["id"]

    # Filtering aggregate by PG program_level
    agg_pg = client.post(
        f"{P}/graph-data/institutions/aggregate",
        json={"institution_ids": ids, "program_level": "PG", "sync_live": False},
    ).json()
    assert agg_pg["total_seats"] == 60
    assert agg_pg["total_catalog_count"] == 1
    assert agg_pg["program_catalog"][0]["course_name"] == "MASTER OF BUSINESS ADMINISTRATION"
    assert agg_pg["program_catalog"][0]["program_level"] == "PG"

    # Adding a local Management Console enrollment record surfaces reported_enrolled_students without wiping AICTE seats
    c_local = client.post(f"{P}/courses", json={"name": "MCA", "institution_id": i2["id"]}, headers=admin_h).json()
    b_local = client.post(f"{P}/branches", json={"name": "MCA Regular", "course_id": c_local["id"]}, headers=admin_h).json()
    client.post(f"{P}/academic-years", json={"year_label": "1st Year", "total_seats": 30, "student_strength": 24, "branch_id": b_local["id"]}, headers=admin_h)
    agg_with_enrolled = client.post(
        f"{P}/graph-data/institutions/aggregate",
        json={"institution_ids": [i1["id"], i2["id"]], "sync_live": False},
    ).json()
    assert agg_with_enrolled["reported_enrolled_students"] == 24
    assert agg_with_enrolled["coverage_summary"]["enrolled_reporting_status"] == "partial"


def test_ganjam_coaching_directory_filters_and_dedup():
    admin_h = _headers(_login())
    from app.services.ganjam_coaching_seed import seed_ganjam_coaching_centers

    db = SessionLocal()
    try:
        res1 = seed_ganjam_coaching_centers(db)
        assert res1["total_ganjam_centers"] >= 30
        res2 = seed_ganjam_coaching_centers(db)
        assert res2["centers_inserted"] == 0
    finally:
        db.close()

    # Non-Ganjam coaching center must be excluded when filtering district=Ganjam
    other = client.post(
        f"{P}/coaching",
        json={"name": "Cuttack Sample Coaching", "city": "Cuttack", "district": "Cuttack", "state": "Odisha"},
        headers=admin_h,
    )
    assert other.status_code == 201
    other_id = other.json()["id"]
    try:
        r_ganjam = client.get(f"{P}/coaching", params={"district": "Ganjam", "state": "Odisha"})
        assert r_ganjam.status_code == 200
        body = r_ganjam.json()
        assert all((c["district"] or "").lower() == "ganjam" for c in body["coachings"])
        assert all(c["name"] != "Cuttack Sample Coaching" for c in body["coachings"])

        # Filter by Individual Tutor
        r_indiv = client.get(f"{P}/coaching", params={"district": "Ganjam", "listing_type": "Individual Tutor"})
        assert r_indiv.status_code == 200
        indiv_names = [c["name"] for c in r_indiv.json()["coachings"]]
        assert any("Amar's Physics" in n for n in indiv_names)
        assert any("Anil's Commerce" in n for n in indiv_names)

        # Filter by exam_category & town/city
        r_bank = client.get(f"{P}/coaching", params={"district": "Ganjam", "exam_category": "Banking"})
        assert r_bank.status_code == 200
        assert any("VANIK" in c["name"] for c in r_bank.json()["coachings"])

        r_hinji = client.get(f"{P}/coaching", params={"district": "Ganjam", "city": "Hinjilicut"})
        assert r_hinji.status_code == 200
        assert {c["city"] for c in r_hinji.json()["coachings"]} == {"Hinjilicut"}

        # Duplicate center in same district/city returns 409
        dup = client.post(
            f"{P}/coaching",
            json={"name": "Bidwan Classes", "city": "Berhampur", "district": "Ganjam", "state": "Odisha"},
            headers=admin_h,
        )
        assert dup.status_code == 409
    finally:
        client.delete(f"{P}/coaching/{other_id}", headers=admin_h)


def test_problem_statement_cms_multi_pdf_access_and_cleanup():
    admin_h = _headers(_login())

    # Unauthenticated users cannot create/modify/delete
    unauth = client.post(f"{P}/problem-statements", data={"title": "Blocked Statement"})
    assert unauth.status_code in (401, 403)

    # Non-PDF rejection keeps upload dir clean
    before_files = set(os.listdir(os.environ["UPLOAD_DIR"])) if os.path.isdir(os.environ["UPLOAD_DIR"]) else set()
    bad_pdf = client.post(
        f"{P}/problem-statements",
        headers=admin_h,
        data={"title": "Bad Upload"},
        files={"files": ("evil.txt", b"not-a-pdf", "text/plain")},
    )
    assert bad_pdf.status_code == 400
    after_files = set(os.listdir(os.environ["UPLOAD_DIR"])) if os.path.isdir(os.environ["UPLOAD_DIR"]) else set()
    assert before_files == after_files

    # Create with full metadata + multiple PDFs
    res = client.post(
        f"{P}/problem-statements",
        headers=admin_h,
        data={
            "title": "Rural Water Quality Sensor Network",
            "category": "Smart Cities & IoT",
            "department": "Panchayati Raj & Drinking Water",
            "organization": "Odisha Water Mission",
            "difficulty": "Intermediate",
            "state_name": "Odisha",
            "district_name": "Ganjam",
            "city": "Berhampur",
            "published_date": "2026-12-28",
            "description": "Continuous IoT turbidity & pH monitoring across rural overhead tanks.",
            "additional_info": "Solar-powered telemetry preferred.",
        },
        files=[
            ("files", ("brief_v1.pdf", b"%PDF-1.4\nbrief1\n", "application/pdf")),
            ("files", ("specs_v2.pdf", b"%PDF-1.4\nspecs2\n", "application/pdf")),
        ],
    )
    assert res.status_code == 201, res.text
    stmt = res.json()
    sid = stmt["id"]
    assert stmt["department"] == "Panchayati Raj & Drinking Water"
    assert stmt["state_name"] == "Odisha"
    assert stmt["district_name"] == "Ganjam"
    assert stmt["city"] == "Berhampur"
    assert stmt["published_date"] == "2026-12-28"
    assert stmt["additional_info"] == "Solar-powered telemetry preferred."
    assert len(stmt["attachments"]) == 2
    filenames = [a["filename"] for a in stmt["attachments"]]
    assert filenames == ["brief_v1.pdf", "specs_v2.pdf"]

    att1_path = os.path.join(os.environ["UPLOAD_DIR"], os.path.basename(stmt["attachments"][0]["file_url"]))
    att2_path = os.path.join(os.environ["UPLOAD_DIR"], os.path.basename(stmt["attachments"][1]["file_url"]))
    assert os.path.isfile(att1_path) and os.path.isfile(att2_path)

    # Public users can list, filter, view, and download PDFs without admin auth
    pub_list = client.get(f"{P}/problem-statements", params={"state_name": "Odisha", "search": "specs_v2"}).json()
    assert any(x["id"] == sid for x in pub_list["problem_statements"])
    dl = client.get(f"{P}/problem-statements/{sid}/attachments/{stmt['attachments'][0]['id']}/download")
    assert dl.status_code == 200
    assert "brief_v1.pdf" in dl.headers.get("content-disposition", "")

    # Upload a 3rd PDF directly & delete 1st attachment cleanly
    up3 = client.post(
        f"{P}/problem-statements/{sid}/attachments",
        headers=admin_h,
        files=[("files", ("addendum.pdf", b"%PDF-1.4\nadd3\n", "application/pdf"))],
    )
    assert up3.status_code == 201
    assert len(up3.json()["attachments"]) == 3
    att3_path = os.path.join(os.environ["UPLOAD_DIR"], os.path.basename(up3.json()["attachments"][2]["file_url"]))

    del_att1 = client.delete(f"{P}/problem-statements/{sid}/attachments/{stmt['attachments'][0]['id']}", headers=admin_h)
    assert del_att1.status_code == 200
    assert len(del_att1.json()["attachments"]) == 2
    assert not os.path.exists(att1_path)
    assert os.path.isfile(att2_path) and os.path.isfile(att3_path)

    # Deleting the problem statement cleans up all remaining attachment files
    assert client.delete(f"{P}/problem-statements/{sid}", headers=admin_h).status_code == 204
    assert not os.path.exists(att2_path)
    assert not os.path.exists(att3_path)
    assert client.get(f"{P}/problem-statements/{sid}").status_code == 404


def test_management_console_crud_programs_csv_and_overview():
    admin_h = _headers(_login())

    # 1. Create parent hierarchy + verify full Institution metadata persistence
    st = client.post(f"{P}/states", json={"name": "ConsoleState", "code": "99", "is_ut": False}, headers=admin_h)
    assert st.status_code in (200, 201), st.text
    st_id = st.json()["id"]

    dt = client.post(f"{P}/districts", json={"name": "ConsoleCity", "state_id": st_id, "pin_code_prefix": "760"}, headers=admin_h)
    assert dt.status_code in (200, 201), dt.text
    dt_id = dt.json()["id"]

    # Duplicate district in same state must return 409
    dt_dup = client.post(f"{P}/districts", json={"name": "consolecity", "state_id": st_id}, headers=admin_h)
    assert dt_dup.status_code == 409

    tp = client.post(f"{P}/institution-types", json={"name": "Console University", "category": "University"}, headers=admin_h)
    assert tp.status_code in (200, 201), tp.text
    tp_id = tp.json()["id"]

    inst = client.post(
        f"{P}/institutions",
        json={
            "name": "Console Engineering Institute",
            "address": "Hill Patana",
            "city": "Berhampur",
            "pin_code": "760005",
            "phone": "0680-2201111",
            "email": "info@consoleinst.ac.in",
            "district_id": dt_id,
            "institution_type_id": tp_id,
            "aishe_code": "C-99991",
            "aicte_id": "1-999999999",
            "affiliating_university": "BPUT, Rourkela",
            "academic_year": "2026-27",
            "verification_status": "Verified",
            "data_source": "AICTE Official Portal",
        },
        headers=admin_h,
    )
    assert inst.status_code in (200, 201), inst.text
    inst_data = inst.json()
    inst_id = inst_data["id"]
    assert inst_data["city"] == "Berhampur"
    assert inst_data["pin_code"] == "760005"
    assert inst_data["affiliating_university"] == "BPUT, Rourkela"
    assert inst_data["verification_status"] == "Verified"

    # 2. Programs CRUD + duplicate 409 + filtering + pagination
    prog = client.post(
        f"{P}/programs",
        json={
            "institution_id": inst_id,
            "course_name": "B.Tech Computer Science",
            "program_level": "UG",
            "stream": "Engineering & Technology",
            "branch_specialization": "AI & ML",
            "duration": "4 Years",
            "affiliating_university": "BPUT, Rourkela",
            "academic_year": "2026-27",
            "approved_intake": 120,
            "enrolled_students": 110,
            "verification_status": "Verified",
            "data_source": "AICTE 2026-27",
        },
        headers=admin_h,
    )
    assert prog.status_code == 201, prog.text
    prog_id = prog.json()["id"]
    assert prog.json()["institution_name"] == "Console Engineering Institute"
    assert prog.json()["branch_specialization"] == "AI & ML"

    # Duplicate program for same institution/year/shift/course -> 409
    prog_dup = client.post(
        f"{P}/programs",
        json={
            "institution_id": inst_id,
            "course_name": "b.tech computer science",
            "program_level": "UG",
            "academic_year": "2026-27",
        },
        headers=admin_h,
    )
    assert prog_dup.status_code == 409

    # Update program
    upd = client.put(f"{P}/programs/{prog_id}", json={"approved_intake": 180}, headers=admin_h)
    assert upd.status_code == 200
    assert upd.json()["approved_intake"] == 180

    # List programs with search & academic_year filter
    lst = client.get(f"{P}/programs", params={"search": "B.Tech Computer", "academic_year": "2026-27", "state_id": st_id})
    assert lst.status_code == 200
    assert lst.json()["total"] == 1
    assert lst.json()["items"][0]["id"] == prog_id

    # Institution detail tree includes new metadata AND verified programs list
    tree = client.get(f"{P}/institutions/{inst_id}")
    assert tree.status_code == 200
    tbody = tree.json()
    assert tbody["city"] == "Berhampur"
    assert tbody["affiliating_university"] == "BPUT, Rourkela"
    assert any(p["id"] == prog_id and p["approved_intake"] == 180 for p in tbody["programs"])

    # 3. Manual Course -> Branch -> AcademicYear overview + 409 duplicate guard
    c1 = client.post(f"{P}/courses", json={"name": "MCA", "institution_id": inst_id, "stream": "Computing"}, headers=admin_h)
    assert c1.status_code in (200, 201)
    c_id = c1.json()["id"]
    assert client.post(f"{P}/courses", json={"name": "mca", "institution_id": inst_id}, headers=admin_h).status_code == 409

    b1 = client.post(f"{P}/branches", json={"name": "Data Engineering", "course_id": c_id}, headers=admin_h)
    assert b1.status_code in (200, 201)
    b_id = b1.json()["id"]
    assert client.post(f"{P}/branches", json={"name": "data engineering", "course_id": c_id}, headers=admin_h).status_code == 409

    y1 = client.post(f"{P}/academic-years", json={"year_label": "2026-27", "total_seats": 60, "student_strength": 48, "branch_id": b_id}, headers=admin_h)
    assert y1.status_code in (200, 201)
    assert client.post(f"{P}/academic-years", json={"year_label": "2026-27", "total_seats": 60, "student_strength": 48, "branch_id": b_id}, headers=admin_h).status_code == 409

    assert any(r["id"] == dt_id and r["state_name"] == "ConsoleState" for r in client.get(f"{P}/districts/overview", params={"state_id": st_id}).json())
    assert any(r["id"] == c_id and r["institution_name"] == "Console Engineering Institute" for r in client.get(f"{P}/courses/overview", params={"search": "MCA"}).json())
    assert any(r["id"] == b_id and r["course_name"] == "MCA" for r in client.get(f"{P}/branches/overview", params={"search": "Data Engineering"}).json())
    assert any(r["branch_name"] == "Data Engineering" for r in client.get(f"{P}/academic-years/overview", params={"search": "Data Engineering"}).json())

    # 4. Bulk templates, duplicate preview & update_existing CSV import
    for sec in ("institutions", "programs", "cities", "syllabus"):
        tpl = client.get(f"{P}/bulk/template/{sec}")
        assert tpl.status_code == 200
        assert "text/csv" in tpl.headers.get("content-type", "")

    assert client.get(f"{P}/bulk/duplicates-preview").status_code == 401
    prev = client.get(f"{P}/bulk/duplicates-preview", headers=admin_h)
    assert prev.status_code == 200
    assert "total_duplicates" in prev.json()

    csv_payload = (
        "state_name,district_name,institution_type,institution_name,city,pin_code,affiliating_university,course_name,program_level,stream,branch_name,academic_year,total_seats,enrolled_students,verification_status,data_source\n"
        "ConsoleState,ConsoleCity,Console University,Console Engineering Institute,Berhampur,760006,BPUT Rourkela,M.Tech Structural,PG,Engineering,Civil,2026-27,30,18,Verified,CSV Official Batch\n"
    ).encode("utf-8")
    imp = client.post(
        f"{P}/bulk/import-csv?update_existing=true",
        headers=admin_h,
        files={"file": ("console_update.csv", csv_payload, "text/csv")},
    )
    assert imp.status_code == 200, imp.text
    assert imp.json()["failed"] == 0

    # Verify M.Tech Structural was synced into InstitutionProgram
    prog_csv = client.get(f"{P}/programs", params={"institution_id": inst_id, "search": "M.Tech Structural"}).json()
    assert prog_csv["total"] == 1
    assert prog_csv["items"][0]["approved_intake"] == 30

    # Cleanup test hierarchy
    assert client.delete(f"{P}/institutions/{inst_id}", headers=admin_h).status_code in (200, 204)
    assert client.delete(f"{P}/districts/{dt_id}", headers=admin_h).status_code in (200, 204)
    assert client.delete(f"{P}/states/{st_id}", headers=admin_h).status_code in (200, 204)
    assert client.delete(f"{P}/institution-types/{tp_id}", headers=admin_h).status_code in (200, 204)


def test_institutions_admin_system_rbac_audit_filters_courses_export():
    admin_h = _headers(_login())

    # Register & approve an editor user to verify strict admin-only RBAC on Institutions
    reg = client.post(f"{P}/auth/register", json={
        "username": "inst_editor_test",
        "email": "inst_editor@example.com",
        "password": "StrongPassword123!",
    })
    assert reg.status_code == 201
    users = client.get(f"{P}/admin/users/all", headers=admin_h).json()
    editor_user = [u for u in users if u["username"] == "inst_editor_test"][0]
    assert client.post(f"{P}/admin/users/{editor_user['id']}/approve", json={"role": "editor"}, headers=admin_h).status_code == 200
    editor_h = _headers(_login("inst_editor_test", "StrongPassword123!"))

    st = client.post(f"{P}/states", json={"name": "InstSysState"}, headers=admin_h).json()
    dt = client.post(f"{P}/districts", json={"name": "InstSysDistrict", "state_id": st["id"]}, headers=admin_h).json()
    tp = client.post(f"{P}/institution-types", json={"name": "InstSys College", "category": "College"}, headers=admin_h).json()

    try:
        # 1. RBAC: Unauthenticated and Editor users cannot create, view audit logs, or export filtered CSV
        payload = {
            "name": "Ganjam Technical Academy",
            "city": "Chatrapur",
            "pin_code": "761020",
            "district_id": dt["id"],
            "institution_type_id": tp["id"],
            "aishe_code": "C-88112",
            "aicte_id": "1-88112233",
            "affiliating_university": "Berhampur University",
            "management_type": "Government",
            "academic_year": "2026-27",
            "verification_status": "Verified",
            "data_source": "Official University Portal",
            "mapped_courses": [
                {
                    "course_name": "B.Tech Artificial Intelligence",
                    "program_level": "UG",
                    "stream": "Engineering",
                    "branch_specialization": "Machine Learning",
                    "duration": "4 Years",
                    "academic_year": "2026-27",
                    "approved_intake": 60,
                    "enrolled_students": 55,
                    "sync_to_course_matrix": True,
                },
                {
                    "course_name": "MBA Rural Management",
                    "program_level": "PG",
                    "stream": "Management",
                    "branch_specialization": "Agri Business",
                    "duration": "2 Years",
                    "academic_year": "2026-27",
                    "approved_intake": 30,
                    "enrolled_students": 25,
                    "sync_to_course_matrix": True,
                },
            ],
        }
        assert client.post(f"{P}/institutions", json=payload).status_code == 401
        assert client.post(f"{P}/institutions", json=payload, headers=editor_h).status_code == 403
        assert client.get(f"{P}/institutions/audit-logs", headers=editor_h).status_code == 403
        assert client.post(f"{P}/bulk/export-institutions", json={}, headers=editor_h).status_code == 403

        # 2. Admin Create with Multiple Mapped Courses
        res = client.post(f"{P}/institutions", json=payload, headers=admin_h)
        assert res.status_code == 201, res.text
        inst = res.json()
        inst_id = inst["id"]

        # Duplicate AISHE/AICTE guard
        dup_aishe = dict(payload, name="Different College Name")
        assert client.post(f"{P}/institutions", json=dup_aishe, headers=admin_h).status_code == 409

        # Editor blocked from PUT, GET dependencies, DELETE
        assert client.put(f"{P}/institutions/{inst_id}", json={"city": "Hacked"}, headers=editor_h).status_code == 403
        assert client.get(f"{P}/institutions/{inst_id}/dependencies", headers=editor_h).status_code == 403
        assert client.delete(f"{P}/institutions/{inst_id}", headers=editor_h).status_code == 403

        # 3. Search filters: city, affiliating_university, course, management_type, verification_status
        by_city = client.post(f"{P}/institutions/search-paged", json={"city": "Chatrapur"}).json()
        assert any(i["id"] == inst_id for i in by_city["items"])
        by_uni = client.post(f"{P}/institutions/search-paged", json={"affiliating_university": "Berhampur University"}).json()
        assert any(i["id"] == inst_id for i in by_uni["items"])
        by_course = client.post(f"{P}/institutions/search-paged", json={"course": "Artificial Intelligence"}).json()
        assert any(i["id"] == inst_id for i in by_course["items"])

        # 4. Cross-Module Integration: Institution Detail, Course Matrix, & Analytics Hub all updated immediately!
        tree = client.get(f"{P}/institutions/{inst_id}").json()
        assert len(tree["programs"]) == 2
        assert len(tree["courses"]) == 2

        matrix = client.get(f"{P}/course-matrix").json()
        assert any(c["name"] == "Ganjam Technical Academy" and "B.Tech Artificial Intelligence" in c["courses_offered"] for c in matrix["colleges"])

        agg = client.post(f"{P}/graph-data/institutions/aggregate", json={"institution_ids": [inst_id], "sync_live": False}).json()
        assert agg["total_seats"] == 90
        assert agg["reported_enrolled_students"] == 80

        # 5. Dependencies & Filtered CSV Export
        deps = client.get(f"{P}/institutions/{inst_id}/dependencies", headers=admin_h).json()
        assert deps["programs"] == 2
        assert deps["courses"] == 2
        assert deps["branches"] == 2
        assert deps["academic_years"] == 2

        exp = client.post(f"{P}/bulk/export-institutions", json={"city": "Chatrapur"}, headers=admin_h)
        assert exp.status_code == 200
        assert "Ganjam Technical Academy" in exp.text
        assert "Berhampur University" in exp.text

        # 6. Update + Delete + Audit History Verification
        assert client.put(f"{P}/institutions/{inst_id}", json={"phone": "06811-220999"}, headers=admin_h).status_code == 200
        assert client.delete(f"{P}/institutions/{inst_id}", headers=admin_h).status_code == 204

        logs = client.get(f"{P}/institutions/audit-logs", params={"institution_id": inst_id}, headers=admin_h).json()
        actions = [l["action"] for l in logs["items"]]
        assert "CREATE" in actions
        assert "UPDATE" in actions
        assert "DELETE" in actions
        assert all(l["performed_by_username"] == "OD_AI_HUB" for l in logs["items"])

        global_logs = client.get(f"{P}/institutions/audit-logs", headers=admin_h).json()
        assert any(l["action"] == "EXPORT" for l in global_logs["items"])
    finally:
        client.delete(f"{P}/districts/{dt['id']}", headers=admin_h)
        client.delete(f"{P}/states/{st['id']}", headers=admin_h)
        client.delete(f"{P}/institution-types/{tp['id']}", headers=admin_h)
        client.delete(f"{P}/admin/users/{editor_user['id']}", headers=admin_h)


