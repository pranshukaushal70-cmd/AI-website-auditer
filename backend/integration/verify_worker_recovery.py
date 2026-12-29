from __future__ import annotations

import json
import multiprocessing
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / "backend"), str(root / "backend" / "tests")]

import psycopg  # noqa: E402
from conftest import FixtureSite  # noqa: E402
from psycopg import sql  # noqa: E402

from brand_platform.auth import AuthStore  # noqa: E402
from brand_platform.config import Settings  # noqa: E402
from brand_platform.db import Database  # noqa: E402
from brand_platform.durable_jobs import DurableJobClient, DurableWorker  # noqa: E402
from brand_platform.monitoring import MonitoringScheduler  # noqa: E402
from brand_platform.urlsafety import validate_audit_url  # noqa: E402

test_dir = root / "backend" / "var" / "phase65"


def worker_once(url: str, workdir: str, fixture_port: int | None = None) -> None:
    settings = Settings(data_dir=Path(workdir), database_url=url, job_mode="durable", local_fixture_port=fixture_port,
                        max_concurrent_jobs=1, default_max_pages=1, stage_timeout_seconds=30.0,
                        runtime_limit_seconds=100.0, offline_corroboration=True)
    db = Database(url)
    worker = DurableWorker(settings, db)
    try:
        worker.run_once()
    finally:
        worker.runner.shutdown()
        db.close()


def launch_and_join(ctx, url, workdir, fixture_port=None, timeout=140):
    proc = ctx.Process(target=worker_once, args=(url, str(workdir), fixture_port))
    proc.start()
    proc.join(timeout)
    if proc.is_alive():
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=True, capture_output=True)
        raise AssertionError(f"Dedicated worker timed out: {proc.pid}")
    assert proc.exitcode == 0, proc.exitcode


def main():
    if os.name != "nt":
        raise RuntimeError("This drill uses Windows taskkill /T to stop only its dedicated worker process tree")
    base_url = os.environ.get("BRAND_PLATFORM_TEST_POSTGRES_URL", "").strip()
    parsed = urlsplit(base_url)
    if parsed.hostname != "127.0.0.1" or parsed.port != 55432 or parsed.path != "/phase65":
        raise ValueError("Use the dedicated 127.0.0.1:55432/phase65 PostgreSQL test server")
    name = "phase65_workers_" + uuid.uuid4().hex[:12]
    url = base_url.rsplit("/", 1)[0] + "/" + name
    with psycopg.connect(base_url.rsplit("/", 1)[0] + "/postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    (test_dir / f"{name}-url.txt").write_text(url, encoding="utf-8")
    db = Database(url)
    owner = AuthStore(db).register("worker-" + uuid.uuid4().hex + "@example.test", "Worker owner",
                                   "long-test-password-123")
    settings = Settings(data_dir=test_dir / "workers", database_url=url, job_mode="durable", default_max_pages=1,
                        stage_timeout_seconds=30.0, runtime_limit_seconds=100.0, offline_corroboration=True)
    client = DurableJobClient(settings, db)
    public_ids = []
    for raw in ("https://example.com/", "https://www.iana.org/"):
        target = validate_audit_url(raw)
        public_ids.append(client.submit(target.url, target.host, 1, owner_id=owner["id"]))
    ctx = multiprocessing.get_context("spawn")
    workers = [ctx.Process(target=worker_once, args=(url, str(settings.data_dir))) for _ in range(2)]
    for worker in workers:
        worker.start()
    overlap = False
    deadline = time.monotonic() + 130
    while time.monotonic() < deadline and any(worker.is_alive() for worker in workers):
        statuses = [db.get_audit(aid)["status"] for aid in public_ids]
        overlap |= statuses.count("running") == 2
        time.sleep(0.25)
    for worker in workers:
        worker.join(timeout=1)
        if worker.is_alive():
            subprocess.run(["taskkill", "/PID", str(worker.pid), "/T", "/F"], check=True, capture_output=True)
            raise AssertionError("Dedicated public-site worker timed out")
        assert worker.exitcode == 0, worker.exitcode
    public_statuses = [db.get_audit(aid)["status"] for aid in public_ids]
    assert all(status in ("completed", "partial") for status in public_statuses), public_statuses
    assert all(db.get_report(aid) is not None for aid in public_ids)
    with db.connect() as conn:
        public_attempts = [conn.execute("SELECT attempts FROM audit_jobs WHERE audit_id = ?", (aid,)).fetchone()[0]
                           for aid in public_ids]
    assert public_attempts == [1, 1]

    with FixtureSite(delay=10.0) as site:
        fixture_settings = Settings(data_dir=test_dir / "workers", database_url=url, job_mode="durable",
                                    local_fixture_port=site.port, default_max_pages=1,
                                    stage_timeout_seconds=30.0, runtime_limit_seconds=100.0,
                                    offline_corroboration=True)
        target = validate_audit_url(site.base + "/", local_fixture_port=site.port)
        interrupted_id = DurableJobClient(fixture_settings, db).submit(target.url, target.host, 1, owner_id=owner["id"])
        interrupted = ctx.Process(target=worker_once, args=(url, str(fixture_settings.data_dir), site.port))
        interrupted.start()
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and db.get_audit(interrupted_id)["status"] != "running":
            time.sleep(0.1)
        assert db.get_audit(interrupted_id)["status"] == "running"
        time.sleep(2)
        assert interrupted.is_alive()
        subprocess.run(["taskkill", "/PID", str(interrupted.pid), "/T", "/F"], check=True, capture_output=True)
        interrupted.join(timeout=5)
        assert not interrupted.is_alive()
        with db.connect() as conn:
            lease_until = conn.execute("SELECT lease_until FROM audit_jobs WHERE audit_id = ?",
                                       (interrupted_id,)).fetchone()[0]
        time.sleep(max(0, lease_until - time.time() + 1))
        assert db.recover_stale_jobs() == 1
        assert db.get_audit(interrupted_id)["status"] == "queued"
        with db.connect() as conn:
            retry_at = conn.execute("SELECT run_after FROM audit_jobs WHERE audit_id = ?",
                                    (interrupted_id,)).fetchone()[0]
        assert retry_at > time.time()
        # Backoff was asserted; advance only this dedicated test job to avoid an idle 30-second wait.
        with db.transaction() as conn:
            conn.execute("UPDATE audit_jobs SET run_after = 0 WHERE audit_id = ?", (interrupted_id,))
        site.delay = 0.0
        launch_and_join(ctx, url, fixture_settings.data_dir, site.port)
        assert db.get_audit(interrupted_id)["status"] in ("completed", "partial")
        with db.connect() as conn:
            attempts = conn.execute("SELECT attempts FROM audit_jobs WHERE audit_id = ?",
                                    (interrupted_id,)).fetchone()[0]
            report_count = conn.execute("SELECT COUNT(*) FROM reports WHERE audit_id = ?",
                                        (interrupted_id,)).fetchone()[0]
        assert attempts == 2 and report_count == 1

        watch = db.add_watch(uuid.uuid4().hex, owner["id"], target.url, target.host, "daily", "2020-01-01T00:00:00Z")
        scheduler = MonitoringScheduler(db, DurableJobClient(fixture_settings, db), fixture_settings)
        scheduler.tick()
        assert len(db.list_monitoring_runs(owner["id"])) == 1
        scheduler = MonitoringScheduler(db, DurableJobClient(fixture_settings, db), fixture_settings)
        scheduler.tick()
        assert len(db.list_monitoring_runs(owner["id"])) == 1
        launch_and_join(ctx, url, fixture_settings.data_dir, site.port)
        scheduler.collect_results()
        scheduler.collect_results()
        assert len(db.list_notifications(owner["id"])) == 1
        assert db.list_monitoring_runs(owner["id"])[0]["status"] in ("completed", "partial")
        assert db.get_watch(owner["id"], watch["id"])["notified_audit_id"] is not None
    db.close()
    print(json.dumps({"database": name, "public_statuses": public_statuses, "public_attempts": public_attempts,
                      "overlap": overlap, "forced_worker_killed": True, "recovery_attempts": attempts,
                      "recovery_report_versions": report_count, "monitor_notifications": 1}, sort_keys=True))


if __name__ == "__main__":
    main()
