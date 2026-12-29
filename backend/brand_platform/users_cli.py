"""Operator-only account provisioning without sending passwords through shell arguments.

Run from backend: python -m brand_platform.users_cli create EMAIL DISPLAY_NAME
"""
from __future__ import annotations

import argparse
import getpass
import sqlite3

from .auth import AuthStore
from .config import Settings
from .db import Database
from .postgres import integrity_error as pg_integrity_error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create",))
    parser.add_argument("email")
    parser.add_argument("display_name")
    args = parser.parse_args()
    password = getpass.getpass("New password (at least 12 characters): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm or len(password) < 12 or len(password) > 128:
        parser.error("Passwords do not match or do not meet the 12–128 character requirement")
    database = Database(Settings().db_target)
    try:
        AuthStore(database).register(args.email, args.display_name, password)
    except (sqlite3.IntegrityError, pg_integrity_error(), ValueError):
        parser.error("Account could not be created; check the input and existing accounts")
    finally:
        database.close()
    print("Account created")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
