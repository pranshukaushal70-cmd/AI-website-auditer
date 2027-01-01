"""SQLite backup and restore commands that never overwrite an existing file."""
from __future__ import annotations

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def verify(path: Path) -> None:
    path = path.resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        if conn.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite foreign key check failed")


def backup(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if not source.is_file() or source == destination:
        raise ValueError("Invalid backup source or destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive create means even a race cannot replace an existing backup.
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                dst.commit()
        verify(destination)
    except Exception:
        # Only the file created by this invocation may be removed on failure.
        destination.unlink()
        raise


def restore(source: Path, destination: Path) -> None:
    verify(source.resolve(strict=True))
    backup(source, destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore", "verify"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action == "verify":
        verify(args.source)
    elif args.destination is None:
        parser.error("backup and restore require a destination")
    elif args.action == "backup":
        backup(args.source, args.destination)
    else:
        restore(args.source, args.destination)


if __name__ == "__main__":
    main()
