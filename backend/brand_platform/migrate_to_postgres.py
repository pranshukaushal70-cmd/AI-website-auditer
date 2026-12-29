"""Copy a consistent SQLite snapshot into an empty PostgreSQL platform database.

Usage: BRAND_PLATFORM_DATABASE_URL=postgresql://... python -m brand_platform.migrate_to_postgres PATH
The source is opened read-only. A failed copy rolls back the destination transaction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from .db import Database

TABLES = (
    "users", "sessions", "competitors", "audits", "findings", "reports",
    "retention_runs", "watchlist", "notifications", "conversation_messages", "rate_limits",
    "audit_jobs", "service_heartbeats", "monitoring_runs",
)


def _ordered_rows(conn, table: str):
    # Table names come only from the constant above. Every table has one primary key.
    primary_key = {"sessions": "token_hash", "rate_limits": "key_hash", "audit_jobs": "audit_id",
                   "monitoring_runs": "audit_id",
                   "service_heartbeats": "service, instance_id"}.get(table, "id")
    return conn.execute(f"SELECT * FROM {table} ORDER BY {primary_key}")


def _fingerprint(rows) -> tuple[int, str]:
    digest = hashlib.sha256()
    count = 0
    for row in rows:
        digest.update(json.dumps(dict(row), sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":"), default=str).encode("utf-8"))
        digest.update(b"\n")
        count += 1
    return count, digest.hexdigest()


def migrate(source: Path, destination_url: str) -> dict[str, int]:
    source = source.resolve(strict=True)
    if not source.is_file():
        raise ValueError("SQLite source is not a file")
    if not destination_url.startswith(("postgresql://", "postgres://")):
        raise ValueError("Destination must be a PostgreSQL URL")
    destination = Database(destination_url)
    source_conn = None
    try:
        source_conn = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
        source_conn.row_factory = sqlite3.Row
        source_conn.execute("BEGIN")
        if source_conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        if source_conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite foreign key check failed")
        source_version = source_conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        if source_version != destination.schema_version():
            raise ValueError("Source and destination schema versions differ")
        counts = {}
        with destination.transaction() as target:
            if any(target.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in TABLES):
                raise ValueError("Destination contains platform data; refusing to overwrite")
            for table in TABLES:
                cursor = _ordered_rows(source_conn, table)
                counts[table] = 0
                while batch := cursor.fetchmany(500):
                    # sqlite3.Row iterates values; keys() returns the ordered column names.
                    columns = list(batch[0].keys())
                    fields = ", ".join(columns)
                    marks = ", ".join("?" for _ in columns)
                    target.executemany(f"INSERT INTO {table} ({fields}) VALUES ({marks})",
                                       [tuple(row[column] for column in columns) for row in batch])
                    counts[table] += len(batch)
                source_count, source_digest = _fingerprint(_ordered_rows(source_conn, table))
                target_count, target_digest = _fingerprint(_ordered_rows(target, table))
                if source_count != counts[table] or (source_count, source_digest) != (target_count, target_digest):
                    raise ValueError(f"Verification failed for {table}; destination rolled back")
            if target.execute("SELECT COUNT(*) FROM audits a LEFT JOIN users u ON a.owner_id = u.id "
                              "WHERE a.owner_id IS NOT NULL AND u.id IS NULL").fetchone()[0]:
                raise ValueError("Audit ownership verification failed")
            # A failed sequence update must still roll back imported rows.
            for table in ("findings", "reports", "retention_runs"):
                target.execute("SELECT setval(pg_get_serial_sequence(?, 'id'), "
                               f"COALESCE((SELECT MAX(id) FROM {table}), 1), "
                               f"EXISTS (SELECT 1 FROM {table}))", (table,))
        return counts
    finally:
        if source_conn is not None:
            source_conn.close()
        destination.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Existing SQLite platform database (read only)")
    args = parser.parse_args()
    url = os.environ.get("BRAND_PLATFORM_DATABASE_URL", "")
    print(json.dumps(migrate(args.source, url), sort_keys=True))


if __name__ == "__main__":
    main()
