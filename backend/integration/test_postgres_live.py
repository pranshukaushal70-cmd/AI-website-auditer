"""Opt-in tests against a dedicated localhost PostgreSQL test server.

Set BRAND_PLATFORM_TEST_POSTGRES_URL to the isolated phase65 database URL. Each test
creates a uniquely named database; it never touches the local application database.
"""
from __future__ import annotations

import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from conftest import local_test_client  # noqa: E402

from brand_platform import migrate_to_postgres  # noqa: E402
from brand_platform.auth import AuthStore  # noqa: E402
from brand_platform.config import Settings  # noqa: E402
from brand_platform.db import Database  # noqa: E402
from brand_platform.main import create_app  # noqa: E402


@pytest.fixture()
def postgres_url():
    import psycopg
    from psycopg import sql

    base = os.environ.get("BRAND_PLATFORM_TEST_POSTGRES_URL", "")
    parsed = urlsplit(base)
    if not base:
        pytest.skip("Set BRAND_PLATFORM_TEST_POSTGRES_URL to the isolated Phase 6.5 test server")
    if parsed.hostname != "127.0.0.1" or parsed.port != 55432 or parsed.path != "/phase65":
        raise ValueError("Live integration tests require the dedicated 127.0.0.1:55432/phase65 server")
    name = "phase65_it_" + uuid.uuid4().hex[:12]
    with psycopg.connect(base.rsplit("/", 1)[0] + "/postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    # Keep the dedicated database for inspection and recovery evidence; never drop user data.
    return base.rsplit("/", 1)[0] + "/" + name


def test_real_postgres_api_auth_tenants_and_claims(postgres_url, tmp_path):
    db = Database(postgres_url)
    assert db.schema_version() == 11
    db.close()
    assert Database(postgres_url).schema_version() == 11  # repeat migration
    app = create_app(Settings(data_dir=tmp_path, database_url=postgres_url, job_mode="durable"))
    with local_test_client(app) as alice, local_test_client(app) as bob:
        def signup(client, name):
            email = f"{name}-{uuid.uuid4().hex}@example.test"
            response = client.post("/api/auth/register", json={"email": email, "display_name": name,
                                                              "password": "a-long-test-password-123"})
            assert response.status_code == 200, response.text
            return response.json(), email

        a, email_a = signup(alice, "alice")
        b, _ = signup(bob, "bob")
        database = app.state.db
        audit_id = uuid.uuid4().hex
        database.create_audit(audit_id, "https://example.com/", "example.com", 1, "phase65",
                              owner_id=a["user"]["id"])
        database.store_result(audit_id, {"checks": [], "scope": {}, "execution": {}}, [], {"status": "completed"})
        assert alice.get(f"/api/audits/{audit_id}/report").status_code == 200
        assert alice.get(f"/api/audits/{audit_id}/recommendations").status_code == 200
        answer = alice.post(f"/api/audits/{audit_id}/assistant", json={"question": "What was checked?"},
                            headers={"X-CSRF-Token": a["csrf_token"]})
        assert answer.status_code == 200, answer.text
        assert len(alice.get(f"/api/audits/{audit_id}/conversation").json()["items"]) == 2
        for suffix in ("", "/report", "/conversation", "/recommendations", "/report.json"):
            assert bob.get(f"/api/audits/{audit_id}{suffix}").status_code == 404
        assert bob.post(f"/api/audits/{audit_id}/assistant", json={"question": "Read it"},
                        headers={"X-CSRF-Token": b["csrf_token"]}).status_code == 404
        watch = database.add_watch(uuid.uuid4().hex, a["user"]["id"], "https://www.iana.org/", "www.iana.org",
                                   "daily", "2020-01-01T00:00:00Z")
        assert database.get_watch(b["user"]["id"], watch["id"]) is None

        ids = [uuid.uuid4().hex, uuid.uuid4().hex]

        def admit(index):
            return database.enqueue_audit(ids[index], "https://www.iana.org/", "www.iana.org", 1, "phase65", False,
                                          a["user"]["id"], None, 10, 2)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(admit, (0, 1)))
        assert results.count(None) == 1 and results.count("host_busy") == 1
        winning = ids[results.index(None)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims = list(pool.map(database.claim_job, ("worker-one", "worker-two")))
        assert sum(job is not None for job in claims) == 1
        worker_id = "worker-one" if claims[0] else "worker-two"
        assert database.heartbeat_job(winning, worker_id)
        assert database.cancel_job(winning)
        assert database.complete_job(winning, worker_id) == "cancelled"
        assert database.get_audit(winning)["status"] == "cancelled"
        assert database.allow_rate_limit("phase65", email_a, 1, 600)
        assert not Database(postgres_url).allow_rate_limit("phase65", email_a, 1, 600)
        assert alice.get("/api/auth/me").status_code == 200


def test_real_sqlite_copy_rollback_and_integrity(postgres_url, tmp_path):
    source = tmp_path / "source.sqlite3"
    original = Database(source)
    owner = AuthStore(original).register("owner@example.test", "Owner", "long-test-password-123")
    other = AuthStore(original).register("other@example.test", "Other", "long-test-password-123")
    AuthStore(original).create_session(owner["id"])
    audit_id = uuid.uuid4().hex
    original.create_audit(audit_id, "https://example.com/", "example.com", 1, "phase65", owner_id=owner["id"])
    original.store_result(audit_id, {"site": "https://example.com/", "checks": [], "scope": {}, "execution": {}},
                          [], {"status": "completed"})
    original.append_conversation(audit_id, owner["id"], "Question?", {"answer": "Answer", "citations": []})
    watch = original.add_watch(uuid.uuid4().hex, owner["id"], "https://www.iana.org/", "www.iana.org", "daily",
                               "2020-01-01T00:00:00Z")
    job_id = uuid.uuid4().hex
    assert original.enqueue_audit(job_id, "https://www.iana.org/", "www.iana.org", 1, "phase65", False,
                                  owner["id"], None, 10, 2, watch_id=watch["id"],
                                  next_due_at="2030-01-01T00:00:00Z") is None
    original.add_notification(owner["id"], "sample", "Sample", audit_id)
    original.close()

    with patch.object(migrate_to_postgres, "_fingerprint", side_effect=RuntimeError("injected copy failure")):
        with pytest.raises(RuntimeError, match="injected copy failure"):
            migrate_to_postgres.migrate(source, postgres_url)
    target = Database(postgres_url)
    with target.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM audits").fetchone()[0] == 0
    target.close()

    counts = migrate_to_postgres.migrate(source, postgres_url)
    assert counts["users"] == 2 and counts["audits"] == 2 and counts["reports"] == 1
    assert counts["audit_jobs"] == counts["monitoring_runs"] == 1
    copied = Database(postgres_url)
    assert copied.schema_version() == 11
    assert copied.get_audit(audit_id)["owner_id"] == owner["id"]
    assert copied.get_report(audit_id)["site"] == "https://example.com/"
    assert len(copied.get_conversation(audit_id, owner["id"])) == 2
    assert copied.get_conversation(audit_id, other["id"]) == []
    assert copied.list_monitoring_runs(other["id"]) == []
    assert len(copied.list_monitoring_runs(owner["id"])) == 1
    assert copied.get_audit(job_id)["status"] == "queued"
    with copied.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 1
    import psycopg

    with pytest.raises(psycopg.errors.ForeignKeyViolation), copied.transaction() as conn:
        conn.execute("INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, expires_at) "
                     "VALUES (?, ?, ?, ?, ?)", ("orphan", "no-such-user", "csrf", "2026-01-01", "2027-01-01"))
    with copied.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
    copied.close()
    with pytest.raises(ValueError, match="contains platform data"):
        migrate_to_postgres.migrate(source, postgres_url)


def test_real_postgres_stale_lease_retry_and_heartbeat(postgres_url):
    db = Database(postgres_url)
    audit_id = uuid.uuid4().hex
    assert db.enqueue_audit(audit_id, "https://example.com/", "example.com", 1, "phase65", False,
                            None, None, 10, 2) is None
    assert db.claim_job("interrupted-worker")["id"] == audit_id
    db.touch_service("worker", "interrupted-worker")
    assert db.service_alive("worker")
    with db.transaction() as conn:
        conn.execute("UPDATE audit_jobs SET lease_until = ? WHERE audit_id = ?", (int(time.time()) - 1, audit_id))
    assert db.recover_stale_jobs() == 1
    assert db.get_audit(audit_id)["status"] == "queued"
    with db.transaction() as conn:
        conn.execute("UPDATE audit_jobs SET run_after = 0 WHERE audit_id = ?", (audit_id,))
    assert db.claim_job("replacement-worker")["id"] == audit_id
    db.update_audit(audit_id, status="failed", error="injected failure")
    assert db.complete_job(audit_id, "replacement-worker") == "queued"
    with db.connect() as conn:
        row = conn.execute("SELECT attempts, run_after FROM audit_jobs WHERE audit_id = ?", (audit_id,)).fetchone()
    assert row[0] == 2 and row[1] > int(time.time())
    db.close()
