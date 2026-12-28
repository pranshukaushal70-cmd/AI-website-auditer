"""Authenticated API, CSRF, migration, and cross-tenant IDOR checks."""
from __future__ import annotations

import uuid

from conftest import local_test_client, make_settings

from brand_platform import db as db_module
from brand_platform.db import Database
from brand_platform.main import create_app


def signup(client, name):
    result = client.post("/api/auth/register", json={"email": f"{name}@example.test", "display_name": name,
                                                      "password": "a-long-test-password-123"})
    assert result.status_code in (200, 201), result.text
    return result.json()


def test_authentication_profile_password_and_revocation(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as client:
        assert client.get("/api/audits").status_code == 401
        assert client.post("/api/audits", json={"url": "https://example.com"}).status_code == 401
        user = signup(client, "alice")
        assert client.get("/api/auth/me").json()["user"]["id"] == user["user"]["id"]
        assert client.get("/api/audits").json()["total"] == 0
        cookie = client.cookies.get("brand_session")
        with app.state.db.connect() as conn:
            assert cookie and conn.execute("SELECT token_hash FROM sessions").fetchone()[0] != cookie
        assert client.patch("/api/auth/profile", json={"display_name": "Alice Updated"}).status_code == 403
        csrf = {"X-CSRF-Token": user["csrf_token"]}
        assert client.patch("/api/auth/profile", json={"display_name": "Alice Updated"}, headers=csrf).json()["display_name"] == "Alice Updated"
        assert client.post("/api/auth/password", json={"current_password": "wrong", "new_password": "new-long-password-123"}, headers=csrf).status_code == 403
        assert client.post("/api/auth/password", json={"current_password": "a-long-test-password-123", "new_password": "new-long-password-123"}, headers=csrf).status_code == 200
        assert client.get("/api/audits").status_code == 401
        assert client.post("/api/auth/login", json={"email": "alice@example.test", "password": "a-long-test-password-123"}).status_code == 401
        login = client.post("/api/auth/login", json={"email": "alice@example.test", "password": "new-long-password-123"})
        assert login.status_code == 200
        assert client.post("/api/auth/logout").status_code == 403
        assert client.post("/api/auth/logout", headers={"X-CSRF-Token": login.json()["csrf_token"]}).status_code == 200
        assert client.get("/api/auth/me").status_code == 401
        again = client.post("/api/auth/login", json={"email": "alice@example.test", "password": "new-long-password-123"})
        assert again.status_code == 200
        with app.state.db.transaction() as conn:
            conn.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00Z' WHERE user_id = ?", (user["user"]["id"],))
        assert client.get("/api/auth/me").status_code == 401


def test_tenant_scoping_and_idor_on_every_audit_view(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        a = signup(alice, "alice")
        b = signup(bob, "bob")
        aid = uuid.uuid4().hex
        app.state.db.create_audit(aid, "https://example.com/", "example.com", 1, "test", owner_id=a["user"]["id"])
        assert alice.get(f"/api/audits/{aid}").status_code == 200
        assert bob.get("/api/audits").json()["total"] == 0
        assert alice.get("/api/audits").json()["total"] == 1
        for suffix in ("", "/findings", "/report", "/readiness", "/intelligence", "/recommendations", "/conversation",
                       "/report.json", "/report.pdf"):
            assert bob.get(f"/api/audits/{aid}{suffix}").status_code == 404, suffix
        assert bob.post(f"/api/audits/{aid}/cancel", headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        assert bob.post(f"/api/audits/{aid}/assistant", json={"question": "Explain this audit"},
                        headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        assert bob.post(f"/api/audits/{aid}/recommendations/enhance", headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        assert bob.get("/api/compare", params={"base": aid, "target": uuid.uuid4().hex}).status_code == 404


def test_conversation_history_is_persisted_under_the_owner(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        a, _ = signup(alice, "alice"), signup(bob, "bob")
        aid = uuid.uuid4().hex
        app.state.db.create_audit(aid, "https://example.com/", "example.com", 1, "test", owner_id=a["user"]["id"])
        app.state.db.store_result(aid, {"checks": [], "scope": {}, "execution": {}}, [], {"status": "completed"})
        answer = alice.post(f"/api/audits/{aid}/assistant", json={"question": "What should I fix first?"},
                            headers={"X-CSRF-Token": a["csrf_token"]})
        assert answer.status_code == 200
        items = alice.get(f"/api/audits/{aid}/conversation").json()["items"]
        assert [item["role"] for item in items] == ["user", "assistant"]
        assert items[1]["content"] == answer.json()["answer"]
        assert bob.get(f"/api/audits/{aid}/conversation").status_code == 404


def test_legacy_migration_preserves_unclaimed_data(tmp_path, monkeypatch):
    path = tmp_path / "legacy.sqlite3"
    migrations = db_module.MIGRATIONS
    monkeypatch.setattr(db_module, "MIGRATIONS", migrations[:3])
    old = Database(path)
    aid = uuid.uuid4().hex
    with old.transaction() as conn:
        conn.execute("INSERT INTO audits (id, url, host, status, max_pages, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                     (aid, "https://example.com/", "example.com", "completed", 1, "2026-12-01T00:00:00Z"))
    monkeypatch.setattr(db_module, "MIGRATIONS", migrations)
    migrated = Database(path)
    assert migrated.schema_version() == migrations[-1][0]
    assert migrated.get_audit(aid)["owner_id"] is None
    assert Database(path).get_audit(aid)["id"] == aid  # repeat startup is idempotent
