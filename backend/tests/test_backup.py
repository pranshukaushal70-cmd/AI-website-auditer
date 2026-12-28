import sqlite3

import pytest

from brand_platform.backup import backup, restore, verify
from brand_platform.db import Database


def test_wal_backup_restore_preserves_data_and_refuses_overwrite(tmp_path):
    live = tmp_path / "live.sqlite3"
    db = Database(live)
    db.create_audit("a" * 32, "https://example.com/", "example.com", 1, "test")
    snapshot = tmp_path / "snapshot.sqlite3"
    backup(live, snapshot)
    verify(snapshot)
    restored = tmp_path / "restored.sqlite3"
    restore(snapshot, restored)
    assert Database(restored).get_audit("a" * 32) == db.get_audit("a" * 32)
    with pytest.raises(FileExistsError):
        restore(snapshot, restored)
    assert Database(restored).get_audit("a" * 32)["id"] == "a" * 32


def test_verify_rejects_broken_database(tmp_path):
    broken = tmp_path / "broken.sqlite3"
    broken.write_bytes(b"not sqlite")
    with pytest.raises(sqlite3.DatabaseError):
        verify(broken)
