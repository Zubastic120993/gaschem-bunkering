"""SQLite backup validation for Data → Restore."""

from pathlib import Path

import pytest

from app.operations import validate_sqlite_backup


def test_reject_non_sqlite_file(tmp_path: Path):
    junk = tmp_path / "fake.db"
    junk.write_bytes(b"not a database" + b"\x00" * 100)
    with pytest.raises(ValueError, match="not a valid SQLite"):
        validate_sqlite_backup(junk)


def test_reject_empty_file(tmp_path: Path):
    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        validate_sqlite_backup(empty)


def test_accept_seed_db(_seed_db_path: Path):
    validate_sqlite_backup(_seed_db_path)


def test_reject_sqlite_without_required_tables(tmp_path: Path):
    import sqlite3

    path = tmp_path / "other.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE unrelated (id INTEGER)")
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="missing required tables"):
        validate_sqlite_backup(path)
