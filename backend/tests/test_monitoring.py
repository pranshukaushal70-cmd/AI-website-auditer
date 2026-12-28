"""Bounded local scheduler, watchlist ownership, and durable notification behavior."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from conftest import local_test_client, make_settings, wait_for_terminal

from brand_platform.auth import AuthStore
from brand_platform.db import Database
from brand_platform.main import create_app
from brand_platform.monitoring import MonitoringScheduler, next_due


def signup(client, name):
    result = client.post("/api/auth/register", json={"email": f"{name}@example.test", "display_name": name,
                                                      "password": "a-long-test-password-123"})
    assert result.status_code == 200
    return result.json()


def test_calendar_frequency_and_duplicate_due_claim(tmp_path):
    assert next_due("monthly", datetime(2025, 1, 31, tzinfo=UTC)) == "2025-02-28T00:00:00Z"
    assert next_due("weekly", datetime(2025, 1, 31, tzinfo=UTC)) == "2025-02-07T00:00:00Z"
    settings = make_settings(tmp_path, auth_required=True)
    db = Database(settings.db_path)
    user = AuthStore(db).register("watcher@example.test", "Watcher", "a-long-test-password-123")
    watch = db.add_watch(uuid.uuid4().hex, user["id"], "https://example.com/", "example.com", "daily",
                         "2000-01-01T00:00:00Z")

    class Jobs:
        submitted = 0

        def submit(self, url, host, pages, external, owner):
            self.submitted += 1
            aid = uuid.uuid4().hex
            db.create_audit(aid, url, host, pages, "test", owner_id=owner)
            return aid

    jobs = Jobs()
    scheduler = MonitoringScheduler(db, jobs, settings)
    # Use test-only fixture URL admission to avoid public DNS in this scheduler unit test.
    scheduler.run_watch = lambda item: jobs.submit(item["url"], item["host"], 1, False, item["owner_id"]) or ""
    scheduler.tick()
    scheduler.tick()
    assert jobs.submitted == 1
    aid = db.get_watch(user["id"], watch["id"])["last_audit_id"]
    # The stub did not record a start; verify the atomic claim itself prevented duplicate work.
    assert aid is None


def test_watchlist_api_is_owned_and_notifies_after_real_fixture_run(tmp_path, fixture_site):
    app = create_app(make_settings(tmp_path, auth_required=True, local_fixture_port=fixture_site.port))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        a, b = signup(alice, "alice"), signup(bob, "bob")
        csrf_a, csrf_b = {"X-CSRF-Token": a["csrf_token"]}, {"X-CSRF-Token": b["csrf_token"]}
        assert alice.post("/api/watchlist", json={"url": fixture_site.base, "frequency": "weekly"}).status_code == 403
        added = alice.post("/api/watchlist", json={"url": fixture_site.base, "frequency": "weekly"}, headers=csrf_a)
        assert added.status_code == 201, added.text
        watch = added.json()
        assert bob.get("/api/watchlist").json()["items"] == []
        assert bob.patch(f"/api/watchlist/{watch['id']}", json={"frequency": "daily", "enabled": True}, headers=csrf_b).status_code == 404
        assert bob.post(f"/api/watchlist/{watch['id']}/run", headers=csrf_b).status_code == 404
        assert alice.patch(f"/api/watchlist/{watch['id']}", json={"frequency": "daily", "enabled": True}, headers=csrf_a).json()["frequency"] == "daily"
        started = alice.post(f"/api/watchlist/{watch['id']}/run", headers=csrf_a)
        assert started.status_code == 202, started.text
        assert alice.post(f"/api/watchlist/{watch['id']}/run", headers=csrf_a).status_code == 409
        completed = wait_for_terminal(alice, started.json()["id"])
        assert completed["status"] in ("completed", "partial")
        app.state.monitor.collect_results()
        app.state.monitor.collect_results()
        notices = alice.get("/api/notifications").json()["items"]
        assert len(notices) == 1 and notices[0]["audit_id"] == completed["id"]
        assert bob.get("/api/notifications").json()["items"] == []
        assert bob.post(f"/api/notifications/{notices[0]['id']}/read", headers=csrf_b).status_code == 404
        assert alice.post(f"/api/notifications/{notices[0]['id']}/read", headers=csrf_a).status_code == 200
        assert alice.delete(f"/api/watchlist/{watch['id']}", headers=csrf_a).status_code == 200
        assert alice.get(f"/api/audits/{completed['id']}").status_code == 200
