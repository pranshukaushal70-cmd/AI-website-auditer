"""Optional age-encrypted SQLite snapshots and isolated restore; no key material in source."""

from __future__ import annotations

import argparse
import os
import stat
import subprocess
import tempfile
from pathlib import Path

from .backup import backup, restore, verify

_AGE_HEADER = b"age-encryption.org/v1\n"


def _private_identity(path: Path) -> Path:
    identity = path.resolve(strict=True)
    if path.is_symlink() or not identity.is_file():
        raise ValueError("Identity must be a regular file")
    if os.name != "nt" and stat.S_IMODE(identity.stat().st_mode) & 0o077:
        raise ValueError("Identity must be readable only by its owner")
    return identity


def _run_age(arguments: list[str], timeout: int = 120) -> None:
    try:
        completed = subprocess.run(arguments, capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("age command unavailable or timed out") from exc
    if completed.returncode:
        # age stderr may contain a private path; never include it in an API or CLI exception.
        raise RuntimeError("age command failed")


def encrypted_snapshot(source: Path, destination: Path, recipient: str, age_executable: str = "age") -> Path:
    """Publish a complete encrypted snapshot without replacing an existing file."""
    if not recipient.startswith("age1") or len(recipient) > 4096 or any(c.isspace() for c in recipient):
        raise ValueError("Use a valid age public recipient")
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if destination.exists() or destination.is_symlink() or source == destination:
        raise FileExistsError("Encrypted destination already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    parent = destination.parent.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix=".brand-age-", dir=parent) as work:
        temp = Path(work).resolve(strict=True)
        if not temp.is_relative_to(parent):
            raise ValueError("Temporary directory escaped backup destination")
        plaintext, ciphertext = temp / "snapshot.sqlite3", temp / "snapshot.age"
        backup(source, plaintext)
        _run_age([age_executable, "--encrypt", "--recipient", recipient, "--output", str(ciphertext), str(plaintext)])
        if not ciphertext.is_file() or ciphertext.stat().st_size <= len(_AGE_HEADER):
            raise ValueError("Encrypted backup is empty")
        with ciphertext.open("rb") as stream:
            if stream.read(len(_AGE_HEADER)) != _AGE_HEADER:
                raise ValueError("Encrypted backup has an invalid header")
        os.link(ciphertext, destination)
    return destination


def restore_encrypted(source: Path, destination: Path, identity_file: Path, age_executable: str = "age") -> Path:
    """Decrypt, verify and restore into a new SQLite file only."""
    source = source.resolve(strict=True)
    identity = _private_identity(identity_file)
    destination = destination.resolve()
    if not source.is_file() or destination.exists() or destination.is_symlink():
        raise FileExistsError("Restore destination already exists or source is invalid")
    destination.parent.mkdir(parents=True, exist_ok=True)
    parent = destination.parent.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix=".brand-restore-", dir=parent) as work:
        temp = Path(work).resolve(strict=True)
        if not temp.is_relative_to(parent):
            raise ValueError("Temporary directory escaped restore destination")
        plaintext = temp / "restored.sqlite3"
        _run_age([age_executable, "--decrypt", "--identity", str(identity), "--output", str(plaintext), str(source)])
        verify(plaintext)
        restore(plaintext, destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--recipient", help="Public age recipient for encryption")
    parser.add_argument("--identity-file", type=Path, help="Private age identity for restore")
    parser.add_argument("--age-executable", default="age")
    args = parser.parse_args()
    if args.action == "backup":
        if not args.recipient:
            parser.error("backup requires --recipient")
        encrypted_snapshot(args.source, args.destination, args.recipient, args.age_executable)
    else:
        if args.identity_file is None:
            parser.error("restore requires --identity-file")
        restore_encrypted(args.source, args.destination, args.identity_file, args.age_executable)


if __name__ == "__main__":
    main()
