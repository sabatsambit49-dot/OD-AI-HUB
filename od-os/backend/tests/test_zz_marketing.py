"""Marketing Studio approval flow, permissions and the resource centre."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
P = "/api/v1"


def _login(name, password):
    r = client.post(f"{P}/auth/login", json={"username": name, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_content_goes_through_review_and_outsiders_stay_out():
    admin = _login("OD_AI_HUB", "test-only-password")
    setup = client.get(f"{P}/work/setup", headers=admin).json()
    r = client.post(f"{P}/work/teams", headers=admin, json={"name": "Marketing Tests", "organisation": "OD AI HUB"})
    assert r.status_code in (200, 201), r.text
    team = next(t["id"] for t in client.get(f"{P}/work/setup", headers=admin).json()["teams"] if t["name"] == "Marketing Tests")
    roles = {r["name"]: r["id"] for r in setup["roles"]}

    people = {}
    for name, role in [("mk_writer", "Social Media Executive"), ("mk_head", "Marketing Head"), ("mk_tester", "Tester")]:
        r = client.post(f"{P}/work/people", headers=admin, json={"username": name, "email": name + "@example.com",
                        "password": "pw-for-tests-1", "team_id": team, "role_id": roles[role]})
        assert r.status_code in (200, 201), r.text
        people[name] = _login(name, "pw-for-tests-1")
    writer, head, outsider = people["mk_writer"], people["mk_head"], people["mk_tester"]

    assert client.get(f"{P}/auth/me", headers=writer).json()["can_market"] is True
    assert client.get(f"{P}/auth/me", headers=outsider).json()["can_market"] is False
    assert client.get(f"{P}/marketing/content", headers=outsider).status_code == 403
    assert client.get(f"{P}/resources", headers=outsider).status_code == 200     # staff, but not marketing

    brand = client.get(f"{P}/marketing/brands", headers=writer).json()[0]["id"]
    body = {"brand_id": brand, "title": "Launch reel", "platform": "Instagram", "content_type": "Reel"}
    assert client.post(f"{P}/marketing/content", headers=writer, json={**body, "creative_url": "javascript:alert(1)"}).status_code == 422
    item = client.post(f"{P}/marketing/content", headers=writer, json=body).json()
    url = f"{P}/marketing/content/{item['id']}"

    def move(who, status, **extra):
        return client.post(url + "/move", headers=who, json={"status": status, **extra})

    assert move(writer, "published").status_code == 400            # not approved yet
    assert move(writer, "review").status_code == 200
    assert client.put(url, headers=writer, json=body).status_code == 400    # locked while in review
    assert move(writer, "approved").status_code == 403             # not a reviewer
    assert move(head, "changes").status_code == 400                # needs a reason
    assert move(head, "changes", note="Shorter hook").json()["review_note"] == "Shorter hook"
    assert client.put(url, headers=writer, json={**body, "caption": "New hook"}).status_code == 200
    assert move(writer, "review").status_code == 200
    assert move(head, "approved").status_code == 200
    assert move(writer, "scheduled").status_code == 400            # needs a date
    assert move(writer, "scheduled", publish_at="2027-01-05T10:00").status_code == 200
    done = move(writer, "published", published_url="https://example.com/p/1").json()
    assert done["status"] == "published" and len(done["history"]) >= 7

    # a reviewer can't approve their own work
    own = client.post(f"{P}/marketing/content", headers=head, json={**body, "title": "Own post"}).json()["id"]
    client.post(f"{P}/marketing/content/{own}/move", headers=head, json={"status": "review"})
    assert client.post(f"{P}/marketing/content/{own}/move", headers=head, json={"status": "approved"}).status_code == 403

    month = client.get(f"{P}/marketing/content", headers=writer, params={"month": "2027-01"}).json()
    assert [c["title"] for c in month] == ["Launch reel"]
    assert any("approved" in n["text"] for n in client.get(f"{P}/work/notifications", headers=writer).json()["items"])
    assert client.delete(f"{P}/marketing/brands/{brand}", headers=head).status_code == 409
    assert client.post(f"{P}/resources/tools", headers=writer,
                       json={"name": "X", "url": "https://x.example", "category": "Design"}).status_code == 403
