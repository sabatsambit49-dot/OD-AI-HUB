"""Institution search: unique-name filter lists, filters, ID search and sorting."""
import csv
import io

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
P = "/api/v1"
HEAD = ["State", "District", "Type", "Institution", "Address", "Course", "Description", "Branch",
        "Year", "Total Seats", "Enrolled Students", "Syllabus Title", "Syllabus Content"]


def _login():
    r = client.post(f"{P}/auth/login", json={"username": "OD_AI_HUB", "password": "admin123"})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


H = _login()


def _row(**kw):
    base = dict(zip(HEAD, [""] * len(HEAD)))
    base.update(kw)
    return [base[h] for h in HEAD]


def _import(rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(HEAD)
    w.writerows(rows)
    r = client.post(f"{P}/bulk/import-csv", headers=H, files={"file": ("f.csv", out.getvalue().encode(), "text/csv")})
    assert r.json()["failed"] == 0, r.text


def _search(**kw):
    return sorted(i["name"] for i in client.post(f"{P}/institutions/search", json=kw).json())


def test_filter_lists_show_each_name_once_and_link_to_sections():
    # the console may hold the same name twice (trailing space / different case)
    for name in ("Assam", "Assam ", "assam"):
        client.post(f"{P}/states", json={"name": name}, headers=H)
    client.post(f"{P}/institution-types", json={"name": "Polytechnic "}, headers=H)
    client.post(f"{P}/institution-types", json={"name": "Polytechnic"}, headers=H)
    client.post(f"{P}/institution-types", json={"name": "Unused Type"}, headers=H)
    _import([
        _row(State="Assam", District="Guwahati", Type="University", Institution="Facet Uni A"),
        _row(State="Assam", District="Jorhat", Type="College", Institution="Facet College B"),
        _row(State="Assam", District="Jorhat", Type="College", Institution="Facet College C"),
    ])

    f = client.get(f"{P}/institutions/filters").json()
    state_names = [s["name"].lower() for s in f["states"]]
    assert state_names.count("assam") == 1                                              # never repeated
    assert [t["name"].lower() for t in f["types"]].count("polytechnic") == 1
    assert "unused type" in [t["name"].lower() for t in f["types"]]                     # whole section is listed
    assam = [s for s in f["states"] if s["name"].lower() == "assam"][0]
    assert assam["count"] == 3
    # cities come from the institutions' own data, each once
    names = [d["name"].lower() for d in f["districts"]]
    assert len(names) == len(set(names))
    jorhat = [d for d in f["districts"] if d["name"] == "Jorhat"][0]
    assert jorhat["count"] == 2 and jorhat["state_keys"] == ["assam"]
    assert "courses" not in f and "branches" not in f


def test_name_filters_ignore_case_and_spaces():
    assert _search(state_name="  ASSAM ", query="Facet") == ["Facet College B", "Facet College C", "Facet Uni A"]
    assert _search(district_name="jorhat") == ["Facet College B", "Facet College C"]
    assert _search(type_name="college", query="Facet") == ["Facet College B", "Facet College C"]
    assert _search(state_name="assam", district_name="Guwahati", type_name="University") == ["Facet Uni A"]
    assert _search(state_name="nowhere") == []


def test_search_text_id_and_sort():
    assert _search(query="guwahati") == ["Facet Uni A"]
    assert _search(query="nothing-like-this") == []
    inst_id = client.post(f"{P}/institutions/search", json={"query": "Facet College C"}).json()[0]["id"]
    assert _search(query=f"#{inst_id}") == ["Facet College C"]                          # search by unique ID
    desc = [i["name"] for i in client.post(f"{P}/institutions/search", json={"query": "Facet", "sort": "name_desc"}).json()]
    assert desc == sorted(desc, reverse=True)
    newest = [i["id"] for i in client.post(f"{P}/institutions/search", json={"query": "Facet", "sort": "newest"}).json()]
    assert newest == sorted(newest, reverse=True)


def test_more_than_50_results():
    _import([_row(State="Odisha", District="Ganjam", Type="College", Institution=f"Many College {i:03d}") for i in range(89)])
    assert len(client.post(f"{P}/institutions/search", json={"query": "Many College"}).json()) == 89


def test_india_28_states_8_uts_districts_paged_and_dedup():
    # Sync official LGD States/UTs, Districts & Institution Types
    sync = client.post(f"{P}/institutions/sync-official?geography_only=true", headers=H)
    assert sync.status_code == 200, sync.text

    status_resp = client.get(f"{P}/institutions/sources-status").json()
    assert status_resp["states_count"] == 28
    assert status_resp["union_territories_count"] == 8
    assert status_resp["total_regions"] == 36
    assert status_resp["districts_count"] >= 780

    # Dependent District API: selecting Odisha returns all 30 official Odisha districts (+ any imported test district)
    filters = client.get(f"{P}/institutions/filters").json()
    odisha = [s for s in filters["states"] if s["name"] == "Odisha"][0]
    odisha_districts = client.get(f"{P}/districts", params={"state_id": odisha["id"]}).json()
    assert len(odisha_districts) >= 30
    assert {"Khordha", "Cuttack", "Ganjam"}.issubset({d["name"] for d in odisha_districts})

    # Tamil Nadu has all 38 official districts
    tn = [s for s in filters["states"] if s["name"] == "Tamil Nadu"][0]
    tn_districts = client.get(f"{P}/districts", params={"state_id": tn["id"]}).json()
    assert len(tn_districts) == 38
    assert {"Chennai", "Coimbatore", "Madurai"}.issubset({d["name"] for d in tn_districts})

    # Dependent District API for a Union Territory (Ladakh has Kargil & Leh Ladakh)
    ladakh = [s for s in filters["states"] if s["name"] == "Ladakh"][0]
    assert ladakh["is_union_territory"] is True
    ladakh_dists = client.get(f"{P}/districts", params={"state_id": ladakh["id"]}).json()
    assert sorted(d["name"] for d in ladakh_dists) == ["Kargil", "Leh Ladakh"]

    # Paged search + duplicate prevention
    ganjam = [d for d in odisha_districts if d["name"] == "Ganjam"][0]
    itype = client.get(f"{P}/institution-types").json()[0]
    dup1 = client.post(
        f"{P}/institutions",
        json={"name": "Unique IIT Test", "district_id": ganjam["id"], "institution_type_id": itype["id"]},
        headers=H,
    )
    assert dup1.status_code == 201
    dup2 = client.post(
        f"{P}/institutions",
        json={"name": "unique iit test ", "district_id": ganjam["id"], "institution_type_id": itype["id"]},
        headers=H,
    )
    assert dup2.status_code == 409

    paged = client.post(f"{P}/institutions/search-paged?skip=0&limit=10", json={"query": "Many College"}).json()
    assert paged["total"] == 89
    assert len(paged["items"]) == 10
