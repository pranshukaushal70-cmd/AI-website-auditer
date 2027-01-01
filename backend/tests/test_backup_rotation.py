import pytest

from brand_platform import backup_rotation
from brand_platform.backup import verify
from brand_platform.db import Database


def test_snapshot_retention_preserves_unrelated_and_corrupt_files(tmp_path):
    source = tmp_path / "live" / "platform.sqlite3"
    source.parent.mkdir()
    Database(source).create_audit("b" * 32, "https://example.com/", "example.com", 1, "test")
    root = tmp_path / "copies"
    root.mkdir()
    unrelated = root / "other-project.sqlite3"
    unrelated.write_bytes(b"preserve")
    first = backup_rotation.snapshot(source, root)
    second = backup_rotation.snapshot(source, root)
    third = backup_rotation.snapshot(source, root, keep=2)
    assert not first.exists()
    assert not (root / (first.name + ".sha256")).exists()
    assert second.exists() and third.exists()
    assert unrelated.read_bytes() == b"preserve"
    for path in (second, third):
        verify(path)
        assert Database(path).get_audit("b" * 32)["id"] == "b" * 32
    (root / (second.name + ".sha256")).write_text("bad checksum", encoding="ascii")
    backup_rotation.snapshot(source, root, keep=1)
    assert second.exists()  # A damaged manifest is retained for investigation.
    assert unrelated.exists()


def test_snapshot_failure_keeps_source_and_removes_only_new_partial(tmp_path, monkeypatch):
    source = tmp_path / "source.sqlite3"
    Database(source)
    root = tmp_path / "copies"
    root.mkdir()
    sentinel = root / "sentinel.sqlite3"
    sentinel.write_bytes(b"preserve")

    def fail(_source, destination):
        destination.write_bytes(b"incomplete")
        raise OSError("injected interruption")

    monkeypatch.setattr(backup_rotation, "backup", fail)
    with pytest.raises(OSError, match="injected interruption"):
        backup_rotation.snapshot(source, root, keep=1)
    assert [path.name for path in root.iterdir()] == [sentinel.name]
    assert sentinel.read_bytes() == b"preserve"
    verify(source)
