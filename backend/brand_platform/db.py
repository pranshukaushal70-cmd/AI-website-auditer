"""Platform persistence with ordered, idempotent SQLite and PostgreSQL migrations.

Plain SQL keeps the schema portable: each migration is a list of statements translated
for PostgreSQL where needed (identity columns and parameter placeholders).
Only the composed report is stored; raw page HTML and sub-audit working files are not retained.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MIGRATIONS: list[tuple[int, str, list[str]]] = [
    (1, "initial schema", [
        """CREATE TABLE audits (
            id TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            host TEXT NOT NULL,
            status TEXT NOT NULL,
            max_pages INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            progress_json TEXT NOT NULL DEFAULT '{}',
            error TEXT,
            readiness_score REAL,
            readiness_band TEXT,
            total_findings INTEGER,
            critical_count INTEGER,
            high_count INTEGER,
            medium_count INTEGER,
            proactive_count INTEGER,
            pages_checked INTEGER,
            partial INTEGER,
            engine_version TEXT,
            report_version INTEGER
        )""",
        "CREATE INDEX idx_audits_created ON audits(created_at DESC)",
        "CREATE INDEX idx_audits_host_created ON audits(host, created_at DESC)",
        "CREATE INDEX idx_audits_status ON audits(status)",
        """CREATE TABLE findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
            finding_code TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            severity TEXT NOT NULL,
            confidence REAL NOT NULL,
            proactive INTEGER NOT NULL DEFAULT 0,
            affected_pages_json TEXT NOT NULL,
            evidence TEXT NOT NULL,
            suggested_action_json TEXT NOT NULL,
            priority_score REAL,
            priority_rank INTEGER,
            priority_factors_json TEXT
        )""",
        "CREATE INDEX idx_findings_audit ON findings(audit_id)",
        "CREATE INDEX idx_findings_fingerprint ON findings(fingerprint)",
        """CREATE TABLE reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            report_schema TEXT NOT NULL,
            created_at TEXT NOT NULL,
            report_json TEXT NOT NULL,
            UNIQUE(audit_id, version)
        )""",
    ]),
    # Per-audit consent for Wikipedia/Wikidata corroboration (security phase 4). Nullable on purpose: audits
    # created before this migration have no recorded choice and stay NULL ("not recorded"); nothing is backfilled.
    (2, "per-audit external corroboration consent", [
        "ALTER TABLE audits ADD COLUMN external_corroboration INTEGER",
    ]),
    # Audit retention (security phase 5). Additive only: an index for the age query and a log of purge runs that
    # stores counts and the cutoff, never any content of the deleted audits.
    (3, "audit retention", [
        "CREATE INDEX idx_audits_finished ON audits(finished_at)",
        """CREATE TABLE retention_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ran_at TEXT NOT NULL,
            trigger TEXT NOT NULL,
            retention_days INTEGER NOT NULL,
            cutoff TEXT NOT NULL,
            deleted_audits INTEGER NOT NULL,
            deleted_reports INTEGER NOT NULL,
            deleted_findings INTEGER NOT NULL,
            skipped_undated INTEGER NOT NULL
        )""",
    ]),
    (4, "users, sessions and audit ownership", [
        """CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL,
            password_hash TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
        """CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            csrf_token TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT)""",
        "CREATE INDEX idx_sessions_user_expiry ON sessions(user_id, expires_at)",
        "ALTER TABLE audits ADD COLUMN owner_id TEXT REFERENCES users(id)",
        "CREATE INDEX idx_audits_owner_created ON audits(owner_id, created_at DESC)",
        "CREATE INDEX idx_audits_owner_host_created ON audits(owner_id, host, created_at DESC)",
    ]),
    (5, "competitor sites and linked audits", [
        """CREATE TABLE competitors (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            url TEXT NOT NULL, host TEXT NOT NULL, label TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE(owner_id, host))""",
        "CREATE INDEX idx_competitors_owner_created ON competitors(owner_id, created_at DESC)",
        "ALTER TABLE audits ADD COLUMN competitor_id TEXT REFERENCES competitors(id) ON DELETE SET NULL",
        "CREATE INDEX idx_audits_competitor_created ON audits(competitor_id, created_at DESC)",
    ]),
    (6, "watchlist and in-app notifications", [
        """CREATE TABLE watchlist (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            url TEXT NOT NULL, host TEXT NOT NULL, frequency TEXT NOT NULL CHECK(frequency IN ('daily','weekly','monthly')),
            enabled INTEGER NOT NULL DEFAULT 1, next_due_at TEXT NOT NULL, last_audit_id TEXT,
            notified_audit_id TEXT, retry_count INTEGER NOT NULL DEFAULT 0, last_error TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(owner_id, host))""",
        "CREATE INDEX idx_watchlist_due ON watchlist(enabled, next_due_at)",
        """CREATE TABLE notifications (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            kind TEXT NOT NULL, message TEXT NOT NULL, audit_id TEXT, created_at TEXT NOT NULL, read_at TEXT)""",
        "CREATE INDEX idx_notifications_owner_created ON notifications(owner_id, created_at DESC)",
    ]),
    (7, "archive competitors without losing linked audit history", [
        "ALTER TABLE competitors ADD COLUMN archived_at TEXT",
    ]),
    (8, "owner-scoped audit conversation history", [
        """CREATE TABLE conversation_messages (id TEXT PRIMARY KEY,
            audit_id TEXT NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
            owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('user','assistant')),
            content TEXT NOT NULL, citations_json TEXT NOT NULL, created_at TEXT NOT NULL)""",
        "CREATE INDEX idx_conversation_audit_created ON conversation_messages(audit_id, created_at)",
        "CREATE INDEX idx_conversation_owner_created ON conversation_messages(owner_id, created_at DESC)",
    ]),
    (9, "persistent fixed-window abuse limits", [
        """CREATE TABLE rate_limits (key_hash TEXT PRIMARY KEY, window_start INTEGER NOT NULL,
            attempts INTEGER NOT NULL, updated_at TEXT NOT NULL)""",
        "CREATE INDEX idx_rate_limits_window ON rate_limits(window_start)",
    ]),
    (10, "durable audit jobs and service heartbeats", [
        """CREATE TABLE audit_jobs (audit_id TEXT PRIMARY KEY REFERENCES audits(id) ON DELETE CASCADE,
            state TEXT NOT NULL CHECK(state IN ('queued','running','completed','partial','failed','timed_out','cancelled')),
            attempts INTEGER NOT NULL DEFAULT 0, run_after INTEGER NOT NULL, lease_until INTEGER,
            worker_id TEXT, cancel_requested INTEGER NOT NULL DEFAULT 0, error TEXT,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
        "CREATE INDEX idx_audit_jobs_claim ON audit_jobs(state, run_after, created_at)",
        "CREATE INDEX idx_audit_jobs_lease ON audit_jobs(state, lease_until)",
        """CREATE TABLE service_heartbeats (service TEXT NOT NULL, instance_id TEXT NOT NULL,
            seen_at INTEGER NOT NULL, PRIMARY KEY(service, instance_id))""",
        "CREATE INDEX idx_service_heartbeats_seen ON service_heartbeats(service, seen_at)",
    ]),
    (11, "monitoring execution history", [
        """CREATE TABLE monitoring_runs (audit_id TEXT PRIMARY KEY,
            watch_id TEXT REFERENCES watchlist(id) ON DELETE SET NULL,
            owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            host TEXT NOT NULL, manual INTEGER NOT NULL, status TEXT NOT NULL,
            started_at TEXT NOT NULL, finished_at TEXT)""",
        "CREATE INDEX idx_monitoring_runs_owner_started ON monitoring_runs(owner_id, started_at DESC)",
    ]),
]

ACTIVE_STATUSES = ("queued", "running")
TERMINAL_STATUSES = ("completed", "partial", "failed", "timed_out", "cancelled", "interrupted")


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Database:
    """Thread-safe operations using SQLite connections or a bounded PostgreSQL pool."""

    def __init__(self, path: Path | str):
        self.postgres = isinstance(path, str) and path.startswith(("postgresql://", "postgres://"))
        self.path = None if self.postgres else Path(path)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.postgres:
            from .postgres import PostgresConnections
            self._pg = PostgresConnections(path)
        self._write_lock = threading.Lock()
        self._rate_limit_ops = 0
        self.migrate()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self.postgres:
            with self._pg.connect() as conn:
                yield conn
            return
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with (nullcontext() if self.postgres else self._write_lock), self.connect() as conn:
            try:
                if not self.postgres:
                    conn.execute("BEGIN IMMEDIATE")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def migrate(self) -> None:
        if self.postgres:
            self._migrate_postgres()
            return
        with self._write_lock, self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY, description TEXT NOT NULL, applied_at TEXT NOT NULL)""")
            applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
            for version, description, statements in MIGRATIONS:
                if version in applied:
                    continue
                try:
                    conn.execute("BEGIN IMMEDIATE")
                    for statement in statements:
                        conn.execute(statement)
                    conn.execute("INSERT INTO schema_migrations VALUES (?, ?, ?)", (version, description, utc_now()))
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise

    def _migrate_postgres(self) -> None:
        from .postgres import migration_sql

        with self.connect() as conn:
            try:
                # One migration writer across all app instances.
                conn.execute("SELECT pg_advisory_xact_lock(67012806)")
                conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY, description TEXT NOT NULL, applied_at TEXT NOT NULL)""")
                applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
                for version, description, statements in MIGRATIONS:
                    if version in applied:
                        continue
                    for statement in statements:
                        conn.execute(migration_sql(statement))
                    conn.execute("INSERT INTO schema_migrations VALUES (?, ?, ?)", (version, description, utc_now()))
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def schema_version(self) -> int:
        with self.connect() as conn:
            return conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]

    def close(self) -> None:
        if self.postgres:
            self._pg.close()

    def allow_rate_limit(self, purpose: str, key: str, limit: int, window_seconds: int) -> bool:
        """Atomic persistent fixed-window limit, shared by all processes using this database."""
        if limit < 1 or window_seconds < 1:
            raise ValueError("Rate limit and window must be positive")
        now = int(time.time())
        window = now // window_seconds * window_seconds
        key_hash = hashlib.sha256(f"{purpose}\0{key}".encode()).hexdigest()
        with self.transaction() as conn:
            self._rate_limit_ops += 1
            if self._rate_limit_ops % 100 == 1:
                conn.execute("DELETE FROM rate_limits WHERE window_start < ?", (now - 86400,))
            conn.execute("""INSERT INTO rate_limits (key_hash, window_start, attempts, updated_at)
                VALUES (?, ?, 1, ?) ON CONFLICT(key_hash) DO UPDATE SET
                attempts = CASE WHEN rate_limits.window_start = excluded.window_start
                    THEN rate_limits.attempts + 1 ELSE 1 END,
                window_start = excluded.window_start, updated_at = excluded.updated_at""",
                         (key_hash, window, utc_now()))
            attempts = conn.execute("SELECT attempts FROM rate_limits WHERE key_hash = ?", (key_hash,)).fetchone()[0]
            return attempts <= limit

    # --- audits -----------------------------------------------------------------------------

    def create_audit(self, audit_id: str, url: str, host: str, max_pages: int, engine_version: str,
                     external_corroboration: bool = False, owner_id: str | None = None,
                     competitor_id: str | None = None) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO audits (id, url, host, status, max_pages, created_at, engine_version, external_corroboration, owner_id, competitor_id) "
                "VALUES (?, ?, ?, 'queued', ?, ?, ?, ?, ?, ?)",
                (audit_id, url, host, max_pages, utc_now(), engine_version, int(bool(external_corroboration)), owner_id, competitor_id),
            )

    def enqueue_audit(self, audit_id: str, url: str, host: str, max_pages: int, engine_version: str,
                      external_corroboration: bool, owner_id: str | None, competitor_id: str | None,
                      queue_limit: int, user_limit: int, *, watch_id: str | None = None,
                      next_due_at: str | None = None, manual: bool = False) -> str | None:
        """Atomically enforce admission and persist audit plus job; return a rejection code or None."""
        with self.transaction() as conn:
            if self.postgres:
                conn.execute("SELECT pg_advisory_xact_lock(67012807)")
            if conn.execute(f"SELECT COUNT(*) FROM audits WHERE status IN {ACTIVE_STATUSES}").fetchone()[0] >= queue_limit:
                return "queue_full"
            if owner_id and conn.execute(f"SELECT COUNT(*) FROM audits WHERE owner_id = ? AND status IN {ACTIVE_STATUSES}",
                                         (owner_id,)).fetchone()[0] >= user_limit:
                return "user_queue_full"
            if conn.execute(f"SELECT id FROM audits WHERE host = ? AND status IN {ACTIVE_STATUSES} LIMIT 1",
                            (host,)).fetchone():
                return "host_busy"
            now = utc_now()
            conn.execute("INSERT INTO audits (id, url, host, status, max_pages, created_at, engine_version, "
                         "external_corroboration, owner_id, competitor_id) VALUES (?, ?, ?, 'queued', ?, ?, ?, ?, ?, ?)",
                         (audit_id, url, host, max_pages, now, engine_version, int(external_corroboration), owner_id,
                          competitor_id))
            conn.execute("INSERT INTO audit_jobs (audit_id, state, run_after, created_at, updated_at) "
                         "VALUES (?, 'queued', ?, ?, ?)", (audit_id, int(time.time()), now, now))
            if watch_id:
                if not owner_id or not next_due_at:
                    raise ValueError("Monitoring job requires owner and next due time")
                updated = conn.execute("UPDATE watchlist SET last_audit_id = ?, next_due_at = ?, retry_count = 0, "
                                       "last_error = NULL, updated_at = ? WHERE id = ? AND owner_id = ?",
                                       (audit_id, next_due_at, now, watch_id, owner_id)).rowcount
                if not updated:
                    raise ValueError("Monitoring watch was removed before job submission")
                conn.execute("INSERT INTO monitoring_runs (audit_id, watch_id, owner_id, host, manual, status, started_at) "
                             "VALUES (?, ?, ?, ?, ?, 'queued', ?)",
                             (audit_id, watch_id, owner_id, host, int(manual), now))
        return None

    def claim_job(self, worker_id: str, lease_seconds: int = 30) -> dict | None:
        now, stamp = int(time.time()), utc_now()
        with self.transaction() as conn:
            if self.postgres:
                row = conn.execute("SELECT audit_id FROM audit_jobs WHERE state = 'queued' AND run_after <= ? "
                                   "ORDER BY run_after, created_at LIMIT 1 FOR UPDATE SKIP LOCKED", (now,)).fetchone()
            else:
                row = conn.execute("SELECT audit_id FROM audit_jobs WHERE state = 'queued' AND run_after <= ? "
                                   "ORDER BY run_after, created_at LIMIT 1", (now,)).fetchone()
            if not row:
                return None
            audit_id = row[0]
            conn.execute("UPDATE audit_jobs SET state = 'running', attempts = attempts + 1, worker_id = ?, "
                         "lease_until = ?, updated_at = ? WHERE audit_id = ?",
                         (worker_id, now + lease_seconds, stamp, audit_id))
            return dict(conn.execute("SELECT a.* FROM audits a WHERE a.id = ?", (audit_id,)).fetchone())

    def heartbeat_job(self, audit_id: str, worker_id: str, lease_seconds: int = 30) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("UPDATE audit_jobs SET lease_until = ?, updated_at = ? "
                                     "WHERE audit_id = ? AND worker_id = ? AND state = 'running'",
                                     (int(time.time()) + lease_seconds, utc_now(), audit_id, worker_id)).rowcount)

    def job_cancel_requested(self, audit_id: str) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT cancel_requested FROM audit_jobs WHERE audit_id = ?", (audit_id,)).fetchone()
            return bool(row and row[0])

    def cancel_job(self, audit_id: str) -> bool:
        with self.transaction() as conn:
            lock = " FOR UPDATE" if self.postgres else ""
            row = conn.execute(f"SELECT state FROM audit_jobs WHERE audit_id = ?{lock}", (audit_id,)).fetchone()
            if not row or row[0] not in ("queued", "running"):
                return False
            if row[0] == "queued":
                conn.execute("UPDATE audit_jobs SET state = 'cancelled', cancel_requested = 1, updated_at = ? "
                             "WHERE audit_id = ?", (utc_now(), audit_id))
                conn.execute("UPDATE audits SET status = 'cancelled', finished_at = ? WHERE id = ?",
                             (utc_now(), audit_id))
            else:
                conn.execute("UPDATE audit_jobs SET cancel_requested = 1, updated_at = ? WHERE audit_id = ?",
                             (utc_now(), audit_id))
            return True

    def complete_job(self, audit_id: str, worker_id: str, max_attempts: int = 3) -> str:
        """Complete or retry a claimed job. A lost lease cannot publish a job outcome."""
        with self.transaction() as conn:
            lock = " FOR UPDATE OF j" if self.postgres else ""
            row = conn.execute("SELECT j.attempts, j.cancel_requested, a.status, a.error "
                               "FROM audit_jobs j JOIN audits a ON a.id = j.audit_id "
                               f"WHERE j.audit_id = ? AND j.worker_id = ? AND j.state = 'running'{lock}",
                               (audit_id, worker_id)).fetchone()
            if not row:
                return "lease_lost"
            attempts, cancelled, status, error = row[0], row[1], row[2], row[3]
            if cancelled:
                status = "cancelled"
                conn.execute("UPDATE audits SET status = 'cancelled', finished_at = ? WHERE id = ?",
                             (utc_now(), audit_id))
            elif status in ("failed", "timed_out") and attempts < max_attempts:
                backoff = min(300, 30 * (2 ** (attempts - 1)))
                conn.execute("UPDATE audit_jobs SET state = 'queued', worker_id = NULL, lease_until = NULL, "
                             "run_after = ?, error = ?, updated_at = ? WHERE audit_id = ?",
                             (int(time.time()) + backoff, (error or status)[:300], utc_now(), audit_id))
                conn.execute("UPDATE audits SET status = 'queued', finished_at = NULL WHERE id = ?", (audit_id,))
                return "queued"
            conn.execute("UPDATE audit_jobs SET state = ?, lease_until = NULL, error = ?, updated_at = ? "
                         "WHERE audit_id = ?", (status, (error or "")[:300], utc_now(), audit_id))
            return status

    def recover_stale_jobs(self, max_attempts: int = 3) -> int:
        """Requeue expired leases; a new worker may retry after a conservative delay."""
        now = int(time.time())
        with self.transaction() as conn:
            lock = " FOR UPDATE SKIP LOCKED" if self.postgres else ""
            rows = conn.execute("SELECT audit_id, attempts, cancel_requested FROM audit_jobs "
                                f"WHERE state = 'running' AND lease_until < ?{lock}", (now,)).fetchall()
            for row in rows:
                audit_id, attempts, cancelled = row[0], row[1], row[2]
                state = "cancelled" if cancelled else ("failed" if attempts >= max_attempts else "queued")
                reason = "Cancelled by user" if cancelled else "Worker heartbeat expired"
                conn.execute("UPDATE audit_jobs SET state = ?, worker_id = NULL, lease_until = NULL, "
                             "run_after = ?, error = ?, updated_at = ? WHERE audit_id = ?",
                             (state, now + 30 * max(1, attempts), reason, utc_now(), audit_id))
                conn.execute("UPDATE audits SET status = ?, finished_at = ?, error = ? WHERE id = ?",
                             (state, utc_now() if state != "queued" else None, reason, audit_id))
            return len(rows)

    def touch_service(self, service: str, instance_id: str) -> None:
        with self.transaction() as conn:
            conn.execute("INSERT INTO service_heartbeats (service, instance_id, seen_at) VALUES (?, ?, ?) "
                         "ON CONFLICT(service, instance_id) DO UPDATE SET seen_at = excluded.seen_at",
                         (service, instance_id, int(time.time())))

    def service_alive(self, service: str, within_seconds: int = 30) -> bool:
        with self.connect() as conn:
            return bool(conn.execute("SELECT 1 FROM service_heartbeats WHERE service = ? AND seen_at >= ? LIMIT 1",
                                     (service, int(time.time()) - within_seconds)).fetchone())

    def job_counts(self) -> dict[str, int]:
        with self.connect() as conn:
            return {row["state"]: row["count"] for row in conn.execute(
                "SELECT state, COUNT(*) AS count FROM audit_jobs GROUP BY state")}

    def update_audit(self, audit_id: str, **fields: Any) -> None:
        if not fields:
            return
        if "progress" in fields:
            fields["progress_json"] = json.dumps(fields.pop("progress"))
        allowed = {"status", "started_at", "finished_at", "progress_json", "error", "readiness_score", "readiness_band",
                   "total_findings", "critical_count", "high_count", "medium_count", "proactive_count", "pages_checked",
                   "partial", "report_version"}
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unknown audit fields: {sorted(unknown)}")
        assignments = ", ".join(f"{k} = ?" for k in fields)
        with self.transaction() as conn:
            conn.execute(f"UPDATE audits SET {assignments} WHERE id = ?", (*fields.values(), audit_id))

    def get_audit(self, audit_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM audits WHERE id = ?", (audit_id,)).fetchone()
        return _audit_row(row) if row else None

    def list_audits(self, status: str | None = None, query: str | None = None, host: str | None = None,
                    limit: int = 50, offset: int = 0, owner_id: str | None = None) -> tuple[list[dict], int]:
        clauses, params = [], []
        if owner_id is not None:
            clauses.append("owner_id = ?")
            params.append(owner_id)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if host:
            clauses.append("host = ?")
            params.append(host)
        if query:
            clauses.append("(url LIKE ? ESCAPE '\\' OR host LIKE ? ESCAPE '\\')")
            like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            params += [like, like]
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM audits {where}", params).fetchone()[0]
            order_key = "id" if self.postgres else "rowid"
            rows = conn.execute(f"SELECT * FROM audits {where} ORDER BY created_at DESC, {order_key} DESC LIMIT ? OFFSET ?",
                                (*params, limit, offset)).fetchall()
        return [_audit_row(r) for r in rows], total

    def count_active(self) -> int:
        with self.connect() as conn:
            return conn.execute(f"SELECT COUNT(*) FROM audits WHERE status IN {ACTIVE_STATUSES}").fetchone()[0]

    def active_audit_for_host(self, host: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(f"SELECT id FROM audits WHERE host = ? AND status IN {ACTIVE_STATUSES} LIMIT 1", (host,)).fetchone()
        return row[0] if row else None

    def mark_interrupted(self) -> int:
        """Jobs that were active when the process stopped cannot be resumed; say so explicitly."""
        with self.transaction() as conn:
            cur = conn.execute(
                f"UPDATE audits SET status = 'interrupted', finished_at = ?, error = 'Server stopped before the audit finished.' "
                f"WHERE status IN {ACTIVE_STATUSES} AND NOT EXISTS "
                "(SELECT 1 FROM audit_jobs j WHERE j.audit_id = audits.id AND j.state IN ('queued','running'))", (utc_now(),))
            return cur.rowcount

    # --- results ----------------------------------------------------------------------------

    def store_result(self, audit_id: str, report: dict, findings: list[dict], audit_fields: dict) -> int:
        """Persist the report version, its findings, and summary columns in one transaction."""
        with self.transaction() as conn:
            version = conn.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM reports WHERE audit_id = ?", (audit_id,)).fetchone()[0]
            conn.execute("INSERT INTO reports (audit_id, version, report_schema, created_at, report_json) VALUES (?, ?, ?, ?, ?)",
                         (audit_id, version, "engine-report/1.4", utc_now(), json.dumps(report)))
            conn.execute("DELETE FROM findings WHERE audit_id = ?", (audit_id,))
            conn.executemany(
                """INSERT INTO findings (audit_id, finding_code, fingerprint, title, category, severity, confidence, proactive,
                   affected_pages_json, evidence, suggested_action_json, priority_score, priority_rank, priority_factors_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [(audit_id, f["id"], f["fingerprint"], f["title"], f["category"], f["severity"], f["confidence"],
                  int(bool(f.get("proactive"))), json.dumps(f["affected_pages"]), f["evidence"], json.dumps(f["suggested_action"]),
                  f.get("priority", {}).get("score"), f.get("priority", {}).get("rank"),
                  json.dumps(f.get("priority")) if f.get("priority") else None) for f in findings],
            )
            fields = dict(audit_fields, report_version=version)
            assignments = ", ".join(f"{k} = ?" for k in fields)
            conn.execute(f"UPDATE audits SET {assignments} WHERE id = ?", (*fields.values(), audit_id))
            return version

    def get_findings(self, audit_id: str) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM findings WHERE audit_id = ? ORDER BY proactive ASC, COALESCE(priority_rank, 9999) ASC, id ASC",
                                (audit_id,)).fetchall()
        return [_finding_row(r) for r in rows]

    def get_report(self, audit_id: str, version: int | None = None) -> dict | None:
        with self.connect() as conn:
            if version is None:
                row = conn.execute("SELECT report_json FROM reports WHERE audit_id = ? ORDER BY version DESC LIMIT 1", (audit_id,)).fetchone()
            else:
                row = conn.execute("SELECT report_json FROM reports WHERE audit_id = ? AND version = ?", (audit_id, version)).fetchone()
        return json.loads(row[0]) if row else None

    # --- competitor sites --------------------------------------------------------------------

    def add_competitor(self, competitor_id: str, owner_id: str, url: str, host: str, label: str) -> dict:
        with self.transaction() as conn:
            existing = conn.execute("SELECT id, archived_at FROM competitors WHERE owner_id = ? AND host = ?",
                                    (owner_id, host)).fetchone()
            if existing and existing["archived_at"] is not None:
                competitor_id = existing["id"]
                conn.execute("UPDATE competitors SET url = ?, label = ?, archived_at = NULL WHERE id = ?",
                             (url, label, competitor_id))
            else:
                conn.execute("INSERT INTO competitors (id, owner_id, url, host, label, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                             (competitor_id, owner_id, url, host, label, utc_now()))
            return dict(conn.execute("SELECT * FROM competitors WHERE id = ?", (competitor_id,)).fetchone())

    def list_competitors(self, owner_id: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM competitors WHERE owner_id = ? AND archived_at IS NULL ORDER BY created_at DESC",
                                                  (owner_id,))]

    def get_competitor(self, owner_id: str, competitor_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM competitors WHERE owner_id = ? AND id = ? AND archived_at IS NULL",
                               (owner_id, competitor_id)).fetchone()
        return dict(row) if row else None

    def delete_competitor(self, owner_id: str, competitor_id: str) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("UPDATE competitors SET archived_at = ? WHERE owner_id = ? AND id = ? "
                                     "AND archived_at IS NULL", (utc_now(), owner_id, competitor_id)).rowcount)

    # --- audit conversations -----------------------------------------------------------------

    def append_conversation(self, audit_id: str, owner_id: str, question: str, answer: dict) -> None:
        with self.transaction() as conn:
            for role, content, citations in (("user", question, []),
                                             ("assistant", answer["answer"], {"ids": answer["citations"],
                                                                               "provider": answer.get("provider", "deterministic")})):
                stamp = datetime.now(UTC).isoformat(timespec="microseconds") if self.postgres else utc_now()
                conn.execute("INSERT INTO conversation_messages VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (uuid.uuid4().hex, audit_id, owner_id, role, content, json.dumps(citations), stamp))

    def get_conversation(self, audit_id: str, owner_id: str, limit: int = 100) -> list[dict]:
        with self.connect() as conn:
            order_key = "created_at DESC, id DESC" if self.postgres else "rowid DESC"
            rows = conn.execute("SELECT id, role, content, citations_json, created_at FROM conversation_messages "
                                f"WHERE audit_id = ? AND owner_id = ? ORDER BY {order_key} LIMIT ?", (audit_id, owner_id, limit)).fetchall()
        items = []
        for row in reversed(rows):
            metadata = json.loads(row["citations_json"])
            items.append(dict(id=row["id"], role=row["role"], content=row["content"],
                              citations=metadata.get("ids", []) if isinstance(metadata, dict) else metadata,
                              provider=metadata.get("provider") if isinstance(metadata, dict) else None,
                              created_at=row["created_at"]))
        return items

    # --- monitoring --------------------------------------------------------------------------

    def add_watch(self, watch_id: str, owner_id: str, url: str, host: str, frequency: str, next_due_at: str) -> dict:
        with self.transaction() as conn:
            conn.execute("INSERT INTO watchlist (id, owner_id, url, host, frequency, next_due_at, created_at, updated_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (watch_id, owner_id, url, host, frequency, next_due_at, utc_now(), utc_now()))
            return dict(conn.execute("SELECT * FROM watchlist WHERE id = ?", (watch_id,)).fetchone())

    def get_watch(self, owner_id: str, watch_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM watchlist WHERE owner_id = ? AND id = ?", (owner_id, watch_id)).fetchone()
        return dict(row) if row else None

    def list_watches(self, owner_id: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM watchlist WHERE owner_id = ? ORDER BY created_at DESC",
                                                  (owner_id,))]

    def update_watch(self, owner_id: str, watch_id: str, *, frequency: str, enabled: bool, next_due_at: str) -> dict | None:
        with self.transaction() as conn:
            conn.execute("UPDATE watchlist SET frequency = ?, enabled = ?, next_due_at = ?, updated_at = ? "
                         "WHERE owner_id = ? AND id = ?", (frequency, int(enabled), next_due_at, utc_now(), owner_id, watch_id))
            row = conn.execute("SELECT * FROM watchlist WHERE owner_id = ? AND id = ?", (owner_id, watch_id)).fetchone()
        return dict(row) if row else None

    def delete_watch(self, owner_id: str, watch_id: str) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("DELETE FROM watchlist WHERE owner_id = ? AND id = ?", (owner_id, watch_id)).rowcount)

    def due_watches(self, now: str, limit: int = 10) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM watchlist WHERE enabled = 1 AND next_due_at <= ? "
                                                  "ORDER BY next_due_at LIMIT ?", (now, limit))]

    def claim_watch(self, watch_id: str, now: str, lease_until: str) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("UPDATE watchlist SET next_due_at = ?, updated_at = ? WHERE id = ? "
                                     "AND enabled = 1 AND next_due_at <= ? AND (last_audit_id IS NULL OR "
                                     "NOT EXISTS (SELECT 1 FROM audits WHERE id = watchlist.last_audit_id "
                                     "AND status IN ('queued', 'running')))",
                                     (lease_until, now, watch_id, now)).rowcount)

    def claim_watch_manual(self, owner_id: str, watch_id: str, lease_until: str) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("UPDATE watchlist SET next_due_at = ?, updated_at = ? "
                                     "WHERE id = ? AND owner_id = ? AND (last_audit_id IS NULL OR "
                                     "NOT EXISTS (SELECT 1 FROM audits WHERE id = watchlist.last_audit_id "
                                     "AND status IN ('queued', 'running')))",
                                     (lease_until, utc_now(), watch_id, owner_id)).rowcount)

    def record_watch_start(self, watch_id: str, audit_id: str, next_due_at: str, manual: bool = False) -> None:
        with self.transaction() as conn:
            watch = conn.execute("SELECT owner_id, host FROM watchlist WHERE id = ?", (watch_id,)).fetchone()
            if watch:
                conn.execute("INSERT INTO monitoring_runs (audit_id, watch_id, owner_id, host, manual, status, started_at) "
                             "VALUES (?, ?, ?, ?, ?, 'queued', ?)",
                             (audit_id, watch_id, watch["owner_id"], watch["host"], int(manual), utc_now()))
            conn.execute("UPDATE watchlist SET last_audit_id = ?, next_due_at = ?, retry_count = 0, "
                         "last_error = NULL, updated_at = ? WHERE id = ?", (audit_id, next_due_at, utc_now(), watch_id))

    def record_watch_failure(self, watch_id: str, error: str, retry_count: int, next_due_at: str) -> None:
        with self.transaction() as conn:
            conn.execute("UPDATE watchlist SET retry_count = ?, last_error = ?, next_due_at = ?, updated_at = ? WHERE id = ?",
                         (retry_count, error[:300], next_due_at, utc_now(), watch_id))

    def pending_watch_results(self) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM watchlist WHERE last_audit_id IS NOT NULL "
                                                  "AND (notified_audit_id IS NULL OR notified_audit_id != last_audit_id)")]

    def notify_watch_result(self, watch_id: str, owner_id: str, audit_id: str, kind: str, message: str) -> None:
        with self.transaction() as conn:
            lock = " FOR UPDATE" if self.postgres else ""
            row = conn.execute("SELECT 1 FROM watchlist WHERE id = ? AND owner_id = ? AND last_audit_id = ? "
                               f"AND (notified_audit_id IS NULL OR notified_audit_id != ?){lock}",
                               (watch_id, owner_id, audit_id, audit_id)).fetchone()
            if row:
                conn.execute("INSERT INTO notifications VALUES (?, ?, ?, ?, ?, ?, NULL)",
                             (uuid.uuid4().hex, owner_id, kind, message[:1000], audit_id, utc_now()))
                conn.execute("UPDATE watchlist SET notified_audit_id = ? WHERE id = ?", (audit_id, watch_id))
                conn.execute("UPDATE monitoring_runs SET status = COALESCE((SELECT status FROM audits WHERE id = ?), 'unknown'), "
                             "finished_at = ? WHERE audit_id = ? AND owner_id = ?", (audit_id, utc_now(), audit_id, owner_id))

    def list_monitoring_runs(self, owner_id: str, limit: int = 50) -> list[dict]:
        with self.connect() as conn:
            return [dict(row) for row in conn.execute("SELECT m.audit_id, m.watch_id, m.host, m.manual, "
                                                      "COALESCE(a.status, m.status) AS status, m.started_at, "
                                                      "m.finished_at FROM monitoring_runs m "
                                                      "LEFT JOIN audits a ON a.id = m.audit_id "
                                                      "WHERE m.owner_id = ? ORDER BY m.started_at DESC LIMIT ?",
                                                      (owner_id, limit))]

    def list_notifications(self, owner_id: str, limit: int = 50) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM notifications WHERE owner_id = ? "
                                                  "ORDER BY created_at DESC LIMIT ?", (owner_id, limit))]

    def add_notification(self, owner_id: str, kind: str, message: str, audit_id: str | None = None) -> None:
        with self.transaction() as conn:
            conn.execute("INSERT INTO notifications VALUES (?, ?, ?, ?, ?, ?, NULL)",
                         (uuid.uuid4().hex, owner_id, kind, message[:1000], audit_id, utc_now()))

    def read_notification(self, owner_id: str, notification_id: str) -> bool:
        with self.transaction() as conn:
            return bool(conn.execute("UPDATE notifications SET read_at = ? WHERE owner_id = ? AND id = ?",
                                     (utc_now(), owner_id, notification_id)).rowcount)


    # --- retention ---------------------------------------------------------------------------

    def retention_candidates(self) -> list[dict]:
        """Every finished audit with the fields the retention policy needs. Active audits are never returned."""
        with self.connect() as conn:
            rows = conn.execute(f"SELECT id, host, status, created_at, finished_at FROM audits WHERE status IN {TERMINAL_STATUSES}").fetchall()
        return [dict(r) for r in rows]

    def purge_audits(self, audit_ids: list[str], *, ran_at: str, trigger: str, retention_days: int, cutoff: str,
                     skipped_undated: int) -> dict:
        """Delete the given audits and their reports and findings (ON DELETE CASCADE), and log the run, atomically.

        Each audit's status is re-checked inside the transaction, so an audit that is not in a finished state is
        never deleted even if it was listed. secure_delete makes SQLite overwrite the freed content, and the WAL is
        checkpointed and truncated afterwards; see docs/SECURITY.md for what this does and does not guarantee.
        """
        counts = {"deleted_audits": 0, "deleted_reports": 0, "deleted_findings": 0}
        if self.postgres:
            with self.transaction() as conn:
                for start in range(0, len(audit_ids), 500):
                    chunk = audit_ids[start:start + 500]
                    if not chunk:
                        continue
                    marks = ",".join("?" * len(chunk))
                    ids = [r[0] for r in conn.execute(
                        f"SELECT id FROM audits WHERE id IN ({marks}) AND status IN {TERMINAL_STATUSES} FOR UPDATE", chunk)]
                    if not ids:
                        continue
                    marks = ",".join("?" * len(ids))
                    counts["deleted_reports"] += conn.execute(f"SELECT COUNT(*) FROM reports WHERE audit_id IN ({marks})", ids).fetchone()[0]
                    counts["deleted_findings"] += conn.execute(f"SELECT COUNT(*) FROM findings WHERE audit_id IN ({marks})", ids).fetchone()[0]
                    counts["deleted_audits"] += conn.execute(f"DELETE FROM audits WHERE id IN ({marks})", ids).rowcount
                self._record_retention_run(conn, ran_at=ran_at, trigger=trigger, retention_days=retention_days,
                                           cutoff=cutoff, skipped_undated=skipped_undated, **counts)
            return dict(counts, wal_checkpoint_complete=None)
        with self._write_lock, self.connect() as conn:
            conn.execute("PRAGMA secure_delete = ON")
            try:
                conn.execute("BEGIN IMMEDIATE")
                for start in range(0, len(audit_ids), 500):
                    chunk = list(audit_ids[start:start + 500])
                    marks = ",".join("?" * len(chunk))
                    ids = [r[0] for r in conn.execute(
                        f"SELECT id FROM audits WHERE id IN ({marks}) AND status IN {TERMINAL_STATUSES}", chunk)]
                    if not ids:
                        continue
                    marks = ",".join("?" * len(ids))
                    counts["deleted_reports"] += conn.execute(f"SELECT COUNT(*) FROM reports WHERE audit_id IN ({marks})", ids).fetchone()[0]
                    counts["deleted_findings"] += conn.execute(f"SELECT COUNT(*) FROM findings WHERE audit_id IN ({marks})", ids).fetchone()[0]
                    counts["deleted_audits"] += conn.execute(f"DELETE FROM audits WHERE id IN ({marks})", ids).rowcount
                self._record_retention_run(conn, ran_at=ran_at, trigger=trigger, retention_days=retention_days,
                                           cutoff=cutoff, skipped_undated=skipped_undated, **counts)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            busy, _log_frames, _checkpointed = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        return dict(counts, wal_checkpoint_complete=not busy)

    @staticmethod
    def _record_retention_run(conn: sqlite3.Connection, **run) -> None:
        conn.execute("INSERT INTO retention_runs (ran_at, trigger, retention_days, cutoff, deleted_audits, deleted_reports, "
                     "deleted_findings, skipped_undated) VALUES (:ran_at, :trigger, :retention_days, :cutoff, :deleted_audits, "
                     ":deleted_reports, :deleted_findings, :skipped_undated)", run)

    def retention_runs(self) -> list[dict]:
        with self.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM retention_runs ORDER BY id")]


def _audit_row(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["progress"] = json.loads(data.pop("progress_json") or "{}")
    data["partial"] = None if data["partial"] is None else bool(data["partial"])
    consent = data.get("external_corroboration")
    data["external_corroboration"] = None if consent is None else bool(consent)  # None: predates consent recording
    return data


def _finding_row(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["affected_pages"] = json.loads(data.pop("affected_pages_json"))
    data["suggested_action"] = json.loads(data.pop("suggested_action_json"))
    factors = data.pop("priority_factors_json")
    data["priority"] = json.loads(factors) if factors else None
    data["proactive"] = bool(data["proactive"])
    data.pop("priority_score", None)
    data.pop("priority_rank", None)
    return data
