"""Encrypted backup failure boundaries; real age round trip is an isolated local drill."""

import pytest

from brand_platform import backup_encrypted
from brand_platform.backup import verify
from brand_platform.db import Database


def test_failed_encryption_preserves_source_and_existing_files(tmp_path, monkeypatch):
    source = tmp_path / "live" / "platform.sqlite3"
    source.parent.mkdir()
    Database(source).create_audit("d" * 32, "https://example.com/", "example.com", 1, "synthetic")
    destination = tmp_path / "copies" / "snapshot.age"
    destination.parent.mkdir()
    sentinel = destination.parent / "unrelated.age"
    sentinel.write_bytes(b"preserve")

    def fail(*_):
        raise RuntimeError("age command failed")

    monkeypatch.setattr(backup_encrypted, "_run_age", fail)
    with pytest.raises(RuntimeError, match="age command failed"):
        backup_encrypted.encrypted_snapshot(source, destination, "age1synthetic")
    verify(source)
    assert not destination.exists()
    assert sentinel.read_bytes() == b"preserve"
    assert sorted(path.name for path in destination.parent.iterdir()) == ["unrelated.age"]


def test_encrypted_backup_refuses_bad_recipient_and_existing_destination(tmp_path):
    source = tmp_path / "source.sqlite3"
    Database(source)
    destination = tmp_path / "existing.age"
    destination.write_bytes(b"preserve")
    with pytest.raises(ValueError, match="recipient"):
        backup_encrypted.encrypted_snapshot(source, tmp_path / "new.age", "bad key")
    with pytest.raises(FileExistsError):
        backup_encrypted.encrypted_snapshot(source, destination, "age1synthetic")
    assert destination.read_bytes() == b"preserve"
