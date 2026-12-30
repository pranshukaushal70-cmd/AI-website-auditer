"""Read-only digest comparison of the active Phase 7 test DB and a distinct restore."""

from __future__ import annotations

import hashlib
import json
import os
import sys

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


def snapshot(url: str) -> dict[str, tuple[int, str]]:
    with psycopg.connect(url, row_factory=dict_row) as connection:
        names = [row["tablename"] for row in connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
        result = {}
        for name in names:
            rows = connection.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(name))).fetchall()
            canonical = sorted(json.dumps(row, sort_keys=True, default=str) for row in rows)
            digest = hashlib.sha256("\n".join(canonical).encode()).hexdigest()
            result[name] = len(rows), digest
        return result


def main() -> None:
    if len(sys.argv) != 2 or not sys.argv[1].startswith("phase7_restore_"):
        raise SystemExit("pass a distinct phase7_restore_ database name")
    source = os.environ["BRAND_PLATFORM_DATABASE_URL"]
    target = source.rsplit("/", 1)[0] + "/" + sys.argv[1]
    before, after = snapshot(source), snapshot(target)
    assert before.keys() == after.keys()
    assert all(before[name][0] == after[name][0] for name in before)
    # Live workers update heartbeat timestamps after the dump is taken. Their
    # row counts matter; byte-identical timestamps from a moving source do not.
    volatile = {"service_heartbeats"}
    assert all(before[name][1] == after[name][1] for name in before.keys() - volatile)
    required = {"users", "sessions", "audits", "reports", "audit_jobs", "conversation_messages",
                "watchlist", "monitoring_runs", "notifications", "findings", "competitors"}
    assert required <= before.keys()
    print(json.dumps({"tables": len(before), "counts": {name: count for name, (count, _) in before.items()},
                      "stable_table_digests_match": len(before.keys() - volatile),
                      "volatile_heartbeat_counts_match": True}))


if __name__ == "__main__":
    main()
