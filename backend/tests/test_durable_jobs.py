import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import local_test_client, make_settings

from brand_platform.auth import AuthStore
from brand_platform.config import Settings
from brand_platform.db import Database
from brand_platform.durable_jobs import DurableJobClient, DurableWorker
from brand_platform.main import create_app
from brand_platform.monitoring import MonitoringScheduler


def _enqueue(db, audit_id, host, *, owner_id=None, queue_limit=10, user_limit=2):
    return db.enqueue_audit(audit_id, f"https://{host}/", host, 1, "test", False, owner_id, None,
                            queue_limit, user_limit)


def test_queued_job_survives_restart_and_cancellation(tmp_path):
    path = tmp_path / "platform.sqlite3"
    db = Database(path)
    assert _enqueue(db, "a" * 32, "example.com") is None
    assert _enqueue(db, "b" * 32, "example.com") == "host_busy"
    reopened = Database(path)
    assert reopened.get_audit("a" * 32)["status"] == "queued"
    job = reopened.claim_job("worker-one")
    assert job["id"] == "a" * 32
    assert reopened.heartbeat_job(job["id"], "worker-one")
    assert reopened.cancel_job(job["id"])
    assert reopened.job_cancel_requested(job["id"])
    assert reopened.complete_job(job["id"], "worker-one") == "cancelled"
    assert reopened.get_audit(job["id"])["status"] == "cancelled"


def test_stale_lease_recovery_and_bounded_retry(tmp_path):
    db = Database(tmp_path / "platform.sqlite3")
    assert _enqueue(db, "a" * 32, "example.com") is None
    assert db.claim_job("dead-worker")["id"] == "a" * 32
    with db.transaction() as conn:
        conn.execute("UPDATE audit_jobs SET lease_until = ? WHERE audit_id = ?",
                     (int(time.time()) - 1, "a" * 32))
    assert db.recover_stale_jobs() == 1
    assert db.get_audit("a" * 32)["status"] == "queued"
    with db.transaction() as conn:
        conn.execute("UPDATE audit_jobs SET run_after = 0 WHERE audit_id = ?", ("a" * 32,))
    assert db.claim_job("new-worker")["id"] == "a" * 32
    db.update_audit("a" * 32, status="failed", error="fixture failure")
    assert db.complete_job("a" * 32, "new-worker") == "queued"
    with db.connect() as conn:
        row = conn.execute("SELECT attempts, run_after FROM audit_jobs WHERE audit_id = ?", ("a" * 32,)).fetchone()
    assert row[0] == 2 and row[1] > int(time.time())
    with db.transaction() as conn:
        conn.execute("UPDATE audit_jobs SET run_after = 0 WHERE audit_id = ?", ("a" * 32,))
    assert db.claim_job("last-worker")["id"] == "a" * 32
    db.update_audit("a" * 32, status="failed", error="last failure")
    assert db.complete_job("a" * 32, "last-worker") == "failed"
    assert db.job_counts() == {"failed": 1}


def test_atomic_duplicate_admission_across_database_instances(tmp_path):
    path = tmp_path / "platform.sqlite3"
    Database(path)

    def attempt(index):
        return _enqueue(Database(path), f"{index:032x}", "example.com")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, (1, 2)))
    assert sorted(str(result) for result in results) == ["None", "host_busy"]
    assert Database(path).count_active() == 1


def test_monitoring_enqueue_rolls_back_if_watch_disappears(tmp_path):
    db = Database(tmp_path / "platform.sqlite3")
    owner = AuthStore(db).register("owner@example.test", "Owner", "long-test-password-123")
    with pytest.raises(ValueError, match="removed"):
        db.enqueue_audit("a" * 32, "https://example.com/", "example.com", 1, "test", False,
                         owner["id"], None, 10, 2, watch_id="missing", next_due_at="2030-01-01T00:00:00Z")
    assert db.get_audit("a" * 32) is None
    assert db.job_counts() == {}


def test_durable_client_queues_without_running_in_api_process(tmp_path):
    settings = Settings(data_dir=tmp_path, job_mode="durable")
    db = Database(settings.db_path)
    client = DurableJobClient(settings, db)
    audit_id = client.submit("https://example.com/", "example.com", 1)
    assert db.get_audit(audit_id)["status"] == "queued"
    assert not client.healthy()
    assert client.cancel(audit_id)
    assert db.get_audit(audit_id)["status"] == "cancelled"


def test_durable_worker_completes_queued_fixture_after_database_reopen(tmp_path, fixture_site):
    settings = make_settings(tmp_path, job_mode="durable", local_fixture_port=fixture_site.port)
    initial = Database(settings.db_path)
    audit_id = DurableJobClient(settings, initial).submit(fixture_site.base + "/", "127.0.0.1", 1)
    initial.close()
    restarted = Database(settings.db_path)
    worker = DurableWorker(settings, restarted)
    try:
        assert worker.run_once()
        audit = restarted.get_audit(audit_id)
        assert audit["status"] in ("completed", "partial")
        assert restarted.get_report(audit_id)["site"].startswith(fixture_site.base)
        assert not worker.run_once()
    finally:
        worker.runner.shutdown()


def test_monitoring_schedule_and_notification_survive_restart(tmp_path, fixture_site):
    settings = make_settings(tmp_path, job_mode="durable", local_fixture_port=fixture_site.port)
    db = Database(settings.db_path)
    owner = AuthStore(db).register("watcher@example.test", "Watcher", "long-test-password-123")
    other = AuthStore(db).register("other@example.test", "Other", "long-test-password-123")
    watch_id = "w" * 32
    db.add_watch(watch_id, owner["id"], fixture_site.base + "/", "127.0.0.1", "daily", "2020-01-01T00:00:00Z")
    MonitoringScheduler(db, DurableJobClient(settings, db), settings).tick()
    active = db.count_active()
    assert active == 1
    assert len(db.list_monitoring_runs(owner["id"])) == 1
    assert db.list_monitoring_runs(other["id"]) == []
    reopened = Database(settings.db_path)
    scheduler = MonitoringScheduler(reopened, DurableJobClient(settings, reopened), settings)
    scheduler.tick()
    assert reopened.count_active() == 1
    worker = DurableWorker(settings, reopened)
    try:
        assert worker.run_once()
        scheduler.collect_results()
        assert len(reopened.list_notifications(owner["id"])) == 1
        assert reopened.list_monitoring_runs(owner["id"])[0]["status"] in ("completed", "partial")
        assert len(Database(settings.db_path).list_notifications(owner["id"])) == 1
        scheduler.collect_results()
        assert len(reopened.list_notifications(owner["id"])) == 1
    finally:
        worker.runner.shutdown()


def test_monitoring_history_api_is_owner_scoped(tmp_path, fixture_site):
    settings = make_settings(tmp_path, auth_required=True, job_mode="durable", local_fixture_port=fixture_site.port)
    app = create_app(settings)
    with local_test_client(app) as alice, local_test_client(app) as bob:
        def signup(client, name):
            response = client.post("/api/auth/register", json={"email": f"{name}@example.test",
                                                                  "display_name": name, "password": "long-test-password-123"})
            assert response.status_code == 200
            return response.json()["csrf_token"]

        csrf = signup(alice, "alice")
        signup(bob, "bob")
        watch = alice.post("/api/watchlist", json={"url": fixture_site.base + "/", "frequency": "daily"},
                           headers={"X-CSRF-Token": csrf})
        assert watch.status_code == 201
        run = alice.post(f"/api/watchlist/{watch.json()['id']}/run", headers={"X-CSRF-Token": csrf})
        assert run.status_code == 202
        assert len(alice.get("/api/watchlist/history").json()["items"]) == 1
        assert bob.get("/api/watchlist/history").json()["items"] == []
