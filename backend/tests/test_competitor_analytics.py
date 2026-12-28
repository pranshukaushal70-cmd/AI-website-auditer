"""Competitor comparisons and historical series use owned, versioned observations."""
from __future__ import annotations

import uuid

from conftest import local_test_client, make_settings, wait_for_terminal

from brand_platform import intelligence
from brand_platform.main import create_app


def report(url, failed=(), unavailable=()):
    ids = sorted(set().union(*intelligence.CATEGORY_CHECKS.values()))
    return {"site": url, "scope": {"pages_checked": 2, "audited_urls": [url]},
            "execution": {"partial": False, "missing_categories": [], "unavailable_categories": []},
            "readiness": {"method": "readiness-v2"},
            "checks": [{"id": key, "category": key.split(".")[0], "status": "unavailable" if key in unavailable else
                        "failed" if key in failed else "passed", "severity": "medium", "confidence": 0.9,
                        "source_urls": [url], "evidence": f"Observed {key} at {url}"} for key in ids]}


def finding(url, fingerprint):
    return {"id": "F-1", "fingerprint": fingerprint, "title": fingerprint, "category": "technical",
            "severity": "medium", "confidence": 0.9, "proactive": False, "affected_pages": [url],
            "evidence": f"Observed {fingerprint} at {url}", "suggested_action": {"summary": "Fix observed issue"}}


def seed(db, owner, url, *, competitor=None, version="v1", failed=(), findings=(), score=90):
    aid = uuid.uuid4().hex
    host = url.split("/")[2]
    db.create_audit(aid, url, host, 2, version, owner_id=owner, competitor_id=competitor)
    db.store_result(aid, report(url, failed), [finding(url, name) for name in findings],
                    {"status": "completed", "readiness_score": score, "pages_checked": 2})
    return aid


def signup(client, name):
    result = client.post("/api/auth/register", json={"email": f"{name}@example.test", "display_name": name,
                                                      "password": "a-long-test-password-123"})
    assert result.status_code == 200
    return result.json()


def test_competitor_comparison_is_owned_and_evidence_grounded(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        a, b = signup(alice, "alice"), signup(bob, "bob")
        database = app.state.db
        competitor = database.add_competitor(uuid.uuid4().hex, a["user"]["id"],
                                             "https://rival.example/", "rival.example", "Rival")
        left = seed(database, a["user"]["id"], "https://base.example/", failed={"technical.viewport_check"})
        right = seed(database, a["user"]["id"], "https://rival.example/", competitor=competitor["id"])
        result = alice.get("/api/competitors/compare", params={"base": left, "target": right})
        assert result.status_code == 200, result.text
        data = result.json()
        assert data["comparable"] and data["observed_gaps"][0]["check_id"] == "technical.viewport_check"
        assert data["categories"]["accessibility"]["delta"] < 0
        assert alice.get("/api/competitors/compare.csv", params={"base": left, "target": right}).status_code == 200
        pdf = alice.get("/api/competitors/compare.pdf", params={"base": left, "target": right})
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        assert bob.get("/api/competitors").json()["items"] == []
        assert bob.get("/api/competitors/compare", params={"base": left, "target": right}).status_code == 404
        assert bob.post(f"/api/competitors/{competitor['id']}/audit", headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        assert bob.delete(f"/api/competitors/{competitor['id']}", headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        assert alice.delete(f"/api/competitors/{competitor['id']}", headers={"X-CSRF-Token": a["csrf_token"]}).status_code == 200
        assert alice.get("/api/competitors").json()["items"] == []
        assert alice.get("/api/competitors/compare", params={"base": left, "target": right}).status_code == 200


def test_coverage_and_method_changes_suppress_comparison_deltas(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as client:
        auth = signup(client, "owner")
        owner = auth["user"]["id"]
        database = app.state.db
        competitor = database.add_competitor(uuid.uuid4().hex, owner, "https://rival.example/", "rival.example", "Rival")
        left = seed(database, owner, "https://base.example/", score=72)
        right = seed(database, owner, "https://rival.example/", competitor=competitor["id"], version="v2")
        data = client.get("/api/competitors/compare", params={"base": left, "target": right}).json()
        assert not data["comparable"] and all(value["delta"] is None for value in data["categories"].values())


def test_history_filters_owner_and_suppresses_incompatible_trends(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        a, _ = signup(alice, "alice"), signup(bob, "bob")
        owner = a["user"]["id"]
        db = app.state.db
        seed(db, owner, "https://base.example/", findings={"old"}, score=70)
        seed(db, owner, "https://base.example/", findings={"new"}, score=80)
        timeline = alice.get("/api/analytics/timeline", params={"host": "base.example"}).json()
        assert timeline["count"] == 2
        assert timeline["points"][1]["change"]["new"] == 1
        assert timeline["points"][1]["change"]["resolved"] == 1
        seed(db, owner, "https://base.example/", version="v2", score=95)
        changed = alice.get("/api/analytics/timeline", params={"host": "base.example"}).json()["points"][-1]
        assert changed["comparable_to_previous"] is False and changed["change"]["readiness_delta"] is None
        assert bob.get("/api/analytics/timeline", params={"host": "base.example"}).json()["count"] == 0
        assert alice.get("/api/analytics/timeline.csv", params={"host": "base.example"}).status_code == 200
        pdf = alice.get("/api/analytics/timeline.pdf", params={"host": "base.example"})
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        assert alice.get("/api/analytics/timeline", params={"host": "base.example", "start": "2026-12-31", "end": "2026-01-01"}).status_code == 422


def test_registered_competitor_runs_the_same_bounded_engine(tmp_path, fixture_site):
    app = create_app(make_settings(tmp_path, auth_required=True, local_fixture_port=fixture_site.port))
    with local_test_client(app) as client:
        auth = signup(client, "owner")
        csrf = {"X-CSRF-Token": auth["csrf_token"]}
        assert client.post("/api/competitors", json={"url": fixture_site.base}).status_code == 403
        added = client.post("/api/competitors", json={"url": fixture_site.base, "label": "Fixture rival"}, headers=csrf)
        assert added.status_code == 201, added.text
        competitor = added.json()
        assert client.post("/api/competitors", json={"url": fixture_site.base}, headers=csrf).status_code == 409
        started = client.post(f"/api/competitors/{competitor['id']}/audit", headers=csrf)
        assert started.status_code == 202, started.text
        completed = wait_for_terminal(client, started.json()["id"])
        assert completed["status"] in ("completed", "partial") and completed["competitor_id"] == competitor["id"]
        assert client.get(f"/api/audits/{completed['id']}/report").status_code == 200
        assert client.delete(f"/api/competitors/{competitor['id']}", headers=csrf).status_code == 200
        assert client.get(f"/api/audits/{completed['id']}").status_code == 200  # deleting a label keeps history
