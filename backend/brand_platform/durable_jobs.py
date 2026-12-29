"""Database-backed audit queue and standalone worker/scheduler entry point.

Run with BRAND_PLATFORM_JOB_MODE=durable:
    python -m brand_platform.durable_jobs worker
    python -m brand_platform.durable_jobs scheduler
"""
from __future__ import annotations

import argparse
import logging
import signal
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from .config import Settings
from .db import Database
from .runner import AdmissionError, JobManager, engine_version

log = logging.getLogger("brand_platform.durable_jobs")


class DurableJobClient:
    def __init__(self, settings: Settings, db: Database):
        self.settings, self.db = settings, db

    def submit(self, url: str, host: str, max_pages: int, external_corroboration: bool = False,
               owner_id: str | None = None, competitor_id: str | None = None) -> str:
        return self._submit(url, host, max_pages, external_corroboration, owner_id, competitor_id)

    def submit_watch(self, url: str, host: str, max_pages: int, owner_id: str, watch_id: str,
                     next_due_at: str, manual: bool) -> str:
        return self._submit(url, host, max_pages, False, owner_id, None, watch_id=watch_id,
                            next_due_at=next_due_at, manual=manual)

    def _submit(self, url: str, host: str, max_pages: int, external_corroboration: bool,
                owner_id: str | None, competitor_id: str | None, *, watch_id: str | None = None,
                next_due_at: str | None = None, manual: bool = False) -> str:
        audit_id = uuid.uuid4().hex
        rejection = self.db.enqueue_audit(audit_id, url, host, max_pages, engine_version(), external_corroboration,
                                          owner_id, competitor_id, self.settings.max_queued_jobs,
                                          self.settings.max_user_jobs, watch_id=watch_id,
                                          next_due_at=next_due_at, manual=manual)
        if rejection:
            messages = {
                "queue_full": "Too many audits are queued or running. Try again shortly.",
                "user_queue_full": "Your audit queue is full. Try again after a running audit finishes.",
                "host_busy": f"An audit of {host} is already in progress.",
            }
            raise AdmissionError(rejection, messages[rejection], 409 if rejection == "host_busy" else 429)
        log.info("durable audit queued", extra={"audit_id": audit_id})
        return audit_id

    def cancel(self, audit_id: str) -> bool:
        return self.db.cancel_job(audit_id)

    def healthy(self) -> bool:
        return self.db.service_alive("worker")

    def shutdown(self) -> None:
        pass


class DurableWorker:
    def __init__(self, settings: Settings, db: Database, worker_id: str | None = None):
        self.settings, self.db = settings, db
        self.worker_id = worker_id or uuid.uuid4().hex
        self.runner = JobManager(settings, db, recover_on_start=False, durable_worker_id=self.worker_id)
        self.stop = threading.Event()

    def run_once(self) -> bool:
        self.db.recover_stale_jobs()
        self.db.touch_service("worker", self.worker_id)
        audit = self.db.claim_job(self.worker_id)
        if not audit:
            return False
        outcome = self.runner.run_claimed(audit)
        log.info("durable audit attempt finished", extra={"audit_id": audit["id"], "outcome": outcome})
        return True

    def run_forever(self) -> None:
        active = set()
        try:
            with ThreadPoolExecutor(max_workers=self.settings.max_concurrent_jobs, thread_name_prefix="durable-audit") as pool:
                while not self.stop.is_set():
                    finished = {future for future in active if future.done()}
                    for future in finished:
                        try:
                            future.result()
                        except Exception:
                            log.exception("durable worker task failed")
                    active -= finished
                    self.db.recover_stale_jobs()
                    self.db.touch_service("worker", self.worker_id)
                    while len(active) < self.settings.max_concurrent_jobs:
                        audit = self.db.claim_job(self.worker_id)
                        if not audit:
                            break
                        active.add(pool.submit(self.runner.run_claimed, audit))
                    self.stop.wait(2)
                for future in active:
                    try:
                        future.result()
                    except Exception:
                        log.exception("durable worker task failed during shutdown")
        finally:
            self.runner.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", choices=("worker", "scheduler"))
    args = parser.parse_args()
    settings = Settings()
    if settings.job_mode != "durable":
        parser.error("Set BRAND_PLATFORM_JOB_MODE=durable")
    db = Database(settings.db_target)
    stopped = threading.Event()
    worker = DurableWorker(settings, db) if args.service == "worker" else None

    def stop(_signum, _frame):
        stopped.set()
        if worker is not None:
            worker.stop.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        if args.service == "worker":
            worker.run_forever()
        else:
            from .monitoring import MonitoringScheduler
            from .retention import RetentionScheduler

            monitor = MonitoringScheduler(db, DurableJobClient(settings, db), settings)
            retention = RetentionScheduler(db, settings.retention_days) if settings.retention_days else None
            monitor.start()
            if retention:
                retention.start()
            try:
                while not stopped.wait(5):
                    db.touch_service("scheduler", "primary")
            finally:
                monitor.stop()
                if retention:
                    retention.stop()
    finally:
        db.close()


if __name__ == "__main__":
    main()
