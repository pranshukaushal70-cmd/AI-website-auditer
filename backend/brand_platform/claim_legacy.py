"""Operator-only CLI to claim pre-auth audits after reviewing the intended owner."""
from __future__ import annotations

import argparse

from .auth import normalize_email
from .config import Settings
from .db import Database


def main() -> int:
    parser = argparse.ArgumentParser(description="Assign unclaimed legacy audits to an existing registered user")
    parser.add_argument("--email", required=True, help="Email of the intended owner")
    parser.add_argument("--apply", action="store_true", help="Write the ownership change; default is preview only")
    args = parser.parse_args()
    database = Database(Settings().db_path)
    email = normalize_email(args.email)
    with database.connect() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        count = conn.execute("SELECT COUNT(*) FROM audits WHERE owner_id IS NULL").fetchone()[0]
    if not user:
        parser.error("No registered user has that email. Register first; no audit was changed.")
    print(f"Unclaimed audits: {count}; intended owner: {email}; action: {'apply' if args.apply else 'preview'}")
    if args.apply and count:
        with database.transaction() as conn:
            changed = conn.execute("UPDATE audits SET owner_id = ? WHERE owner_id IS NULL", (user[0],)).rowcount
        print(f"Assigned {changed} audits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
