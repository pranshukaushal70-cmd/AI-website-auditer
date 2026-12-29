"""Single-process, SQLite-backed watchlist scheduler. No work runs while the app is stopped."""
from __future__ import annotations

import calendar
import logging
import threading
from datetime import UTC, datetime, timedelta

from .compare import compare_runs
from .config import Settings
from .db import Database, utc_now
from .runner import AdmissionError, JobManager
from .urlsafety import UnsafeURLError, validate_audit_url

log = logging.getLogger("brand_platform.monitoring")
FREQUENCIES = ("daily", "weekly", "monthly")


def next_due(frequency: str, now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    if frequency == "daily":
        date = now + timedelta(days=1)
    elif frequency == "weekly":
        date = now + timedelta(days=7)
    elif frequency == "monthly":
        year, month = now.year + (now.month == 12), now.month % 12 + 1
        date = now.replace(year=year, month=month, day=min(now.day, calendar.monthrange(year, month)[1]))
    else:
        raise ValueError("Unknown monitoring frequency")
    return date.strftime("%Y-%m-%dT%H:%M:%SZ")


class MonitoringScheduler:
    def __init__(self, db: Database, jobs: JobManager, settings: Settings):
        self.db, self.jobs, self.settings = db, jobs, settings
        self._stop = threading.Event()
        self._claim_lock = threading.RLock()
        self._thread = threading.Thread(target=self._loop, name="monitoring", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def healthy(self) -> bool:
        return self._thread.is_alive() and not self._stop.is_set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("monitoring tick failed")
            self._stop.wait(30)

    def run_watch(self, watch: dict, *, manual: bool = False) -> str:
        with self._claim_lock:
            return self._run_watch(watch, manual=manual)

    def _run_watch(self, watch: dict, *, manual: bool = False) -> str:
        target = validate_audit_url(watch["url"], self.settings.allowed_ports, self.settings.local_fixture_port)
        if manual:
            lease = (datetime.now(UTC) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if not self.db.claim_watch_manual(watch["owner_id"], watch["id"], lease):
                raise AdmissionError("already_running", "A monitoring audit is already active for this site.", 409)
        try:
            if hasattr(self.jobs, "submit_watch"):
                audit_id = self.jobs.submit_watch(target.url, target.host, self.settings.default_max_pages,
                                                  watch["owner_id"], watch["id"],
                                                  next_due(watch["frequency"]), manual)
            else:
                audit_id = self.jobs.submit(target.url, target.host, self.settings.default_max_pages, False,
                                            watch["owner_id"])
        except Exception:
            if manual:
                self.db.record_watch_failure(watch["id"], "submission_failed", 0, utc_now())
            raise
        if not hasattr(self.jobs, "submit_watch"):
            self.db.record_watch_start(watch["id"], audit_id, next_due(watch["frequency"]), manual=manual)
        return audit_id

    def tick(self) -> None:
        self.collect_results()
        now = utc_now()
        lease = (datetime.now(UTC) + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for watch in self.db.due_watches(now):
            try:
                with self._claim_lock:
                    if not self.db.claim_watch(watch["id"], now, lease):
                        continue
                    self.run_watch(watch)
            except (UnsafeURLError, AdmissionError, ValueError) as exc:
                retries = watch["retry_count"] + 1
                if isinstance(exc, UnsafeURLError) or retries >= 3:
                    due = next_due(watch["frequency"])
                    self.db.add_notification(watch["owner_id"], "monitor_error",
                                             f"Monitoring could not start for {watch['host']}: {type(exc).__name__}.")
                    retries = 0
                else:
                    due = (datetime.now(UTC) + timedelta(minutes=5 * 2 ** (retries - 1))).strftime("%Y-%m-%dT%H:%M:%SZ")
                self.db.record_watch_failure(watch["id"], type(exc).__name__, retries, due)

    def collect_results(self) -> None:
        for watch in self.db.pending_watch_results():
            current = self.db.get_audit(watch["last_audit_id"])
            if not current or current["status"] in ("queued", "running"):
                continue
            report = self.db.get_report(current["id"])
            if report is None:
                kind, message = "monitor_error", f"Monitoring audit of {watch['host']} ended {current['status']} without a report."
            else:
                previous = next((a for a in self.db.list_audits(host=watch["host"], owner_id=watch["owner_id"],
                                                                limit=20)[0] if a["id"] != current["id"] and a["report_version"]
                                and a["created_at"] <= current["created_at"]), None)
                if previous:
                    diff = compare_runs(previous, self.db.get_findings(previous["id"]), self.db.get_report(previous["id"]),
                                        current, self.db.get_findings(current["id"]), report)
                    counts = diff["counts"]
                    kind = "monitor_change" if counts["new"] or counts["resolved"] else "monitor_complete"
                    message = (f"{watch['host']}: {counts['new']} new, {counts['resolved']} resolved and "
                               f"{counts['inconclusive']} inconclusive issues in the latest audit.")
                else:
                    kind, message = "monitor_complete", f"First monitoring audit of {watch['host']} completed."
                if current["status"] == "partial":
                    message += " Audit was partial; review unavailable evidence."
            self.db.notify_watch_result(watch["id"], watch["owner_id"], current["id"], kind, message)
