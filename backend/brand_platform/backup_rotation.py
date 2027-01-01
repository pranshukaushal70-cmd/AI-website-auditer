"""One-shot, verified SQLite snapshots with opt-in retention of managed copies."""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .backup import backup, verify

_NAME = re.compile(r"brand-audit-\d{8}T\d{12}Z-[0-9a-f]{12}\.sqlite3\Z")


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _managed(root: Path) -> list[Path]:
    return sorted(path for path in root.iterdir()
                  if _NAME.fullmatch(path.name) and path.is_file() and not path.is_symlink())


def snapshot(source: Path, directory: Path, keep: int | None = None) -> Path:
    """Create a complete snapshot before pruning only older, verified managed copies.

    ``keep=None`` never prunes. Supplying ``keep`` is an explicit retention choice
    for a dedicated backup directory; unrecognised files and corrupt copies stay.
    """
    if keep is not None and keep < 1:
        raise ValueError("keep must be at least one")
    source = source.resolve(strict=True)
    if not source.is_file():
        raise ValueError("source must be a SQLite file")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    root = directory.resolve(strict=True)
    if source.parent == root:
        raise ValueError("backup directory must be separate from the source database")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    result = root / f"brand-audit-{stamp}-{uuid.uuid4().hex[:12]}.sqlite3"
    partial = root / (result.name + ".partial")
    manifest = root / (result.name + ".sha256")
    try:
        backup(source, partial)
        verify(partial)
        checksum = _digest(partial)
        # Hard-linking publishes the completed file atomically and refuses an
        # existing name, unlike os.replace or Windows Path.rename.
        os.link(partial, result)
        partial.unlink()
        fd = os.open(manifest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(checksum + "  " + result.name + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # These names contain a freshly generated UUID; do not touch other files.
        partial.unlink(missing_ok=True)
        result.unlink(missing_ok=True)
        manifest.unlink(missing_ok=True)
        raise
    if keep is not None:
        prune(root, keep=keep)
    return result


def prune(directory: Path, keep: int) -> list[Path]:
    """Remove excess managed snapshots only when their SHA-256 manifests match."""
    if keep < 1:
        raise ValueError("keep must be at least one")
    root = directory.resolve(strict=True)
    candidates = _managed(root)
    removed = []
    for path in candidates[: max(0, len(candidates) - keep)]:
        manifest = root / (path.name + ".sha256")
        if not manifest.is_file() or manifest.is_symlink():
            continue
        if manifest.read_text(encoding="ascii").strip() != f"{_digest(path)}  {path.name}":
            continue
        manifest.unlink()
        path.unlink()
        removed.append(path)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--keep", type=int, default=None,
                        help="Opt in to retaining this many newest managed snapshots; default keeps all")
    args = parser.parse_args()
    print(snapshot(args.source, args.directory, keep=args.keep))


if __name__ == "__main__":
    main()
