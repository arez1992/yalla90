"""Verify a privately obtained SQLite Online Backup API file on an isolated copy."""
import argparse
from contextlib import closing
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

REQUIRED = {"users", "payments", "legal_publications", "legal_renewals", "settings"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def profile(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("SQLite integrity verification failed")
        if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign-key verification failed")
        tables = {name for name, in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        if not REQUIRED <= tables:
            raise ValueError("Required production tables are absent")
        if "premium_until" not in {row[1] for row in connection.execute("PRAGMA table_info(users)")}:
            raise ValueError("Membership field is absent")
        # Hash complete SQL dumps locally so content can be compared without printing records.
        signature = hashlib.sha256()
        for line in connection.iterdump():
            signature.update(line.encode("utf-8") + b"\n")
        return signature.digest()


def verify(source, expected_sha256, scratch):
    if digest(source) != expected_sha256:
        raise ValueError("Backup checksum mismatch")
    original = profile(source)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        restored = Path(temp) / "restored.db"
        descriptor = os.open(restored, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as origin, \
             closing(sqlite3.connect(restored)) as destination:
            origin.backup(destination)
        if profile(restored) != original or digest(source) != expected_sha256:
            raise ValueError("Restored database differs from the supplied backup")
    return expected_sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("scratch", type=Path, help="Private isolated directory")
    args = parser.parse_args()
    print("Verified checksum, isolated restore, integrity and record preservation:",
          verify(args.source, args.sha256, args.scratch))


if __name__ == "__main__":
    main()
