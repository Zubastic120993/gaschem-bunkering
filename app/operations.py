"""Bunkering operations list, activate, and database backup helpers."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.db import DATA_DIR, engine
from app.models import BunkeringOperation, BunkerInfo

_SQLITE_MAGIC = b"SQLite format 3\x00"
_REQUIRED_TABLES = (
    "bunkering_operations",
    "bunker_info",
    "tank_capacities",
)


def operation_name_from_bunker_info(info: BunkerInfo) -> str | None:
    """Build operation title from Bunker Info date and port, e.g. '2026-05-21, Singapore'."""
    port = (info.port or "").strip()
    date_start: date | None = info.date_start
    if date_start and port:
        return f"{date_start.isoformat()}, {port}"
    if date_start:
        return date_start.isoformat()
    if port:
        return port
    return None


def apply_operation_name_from_bunker_info(op: BunkeringOperation, info: BunkerInfo) -> None:
    name = operation_name_from_bunker_info(info)
    if name:
        op.name = name


def database_path() -> Path:
    return DATA_DIR / "bunkering.db"


def ensure_bunker_info(session: Session, op: BunkeringOperation) -> BunkerInfo:
    """Guarantee a BunkerInfo row exists (legacy ops may be missing one)."""
    if op.bunker_info is not None:
        return op.bunker_info
    info = BunkerInfo(operation_id=op.id)
    session.add(info)
    session.commit()
    session.refresh(op)
    return op.bunker_info


def ensure_single_active_operation(session: Session) -> BunkeringOperation | None:
    """Keep at most one operation marked active (fixes legacy/import duplicates)."""
    actives = (
        session.query(BunkeringOperation)
        .filter_by(status="active")
        .order_by(BunkeringOperation.id.desc())
        .all()
    )
    if len(actives) <= 1:
        return actives[0] if actives else None
    keeper = actives[0]
    for op in actives[1:]:
        op.status = "archived"
    session.commit()
    return keeper


def resolve_nav_operation(
    session: Session, route_op_id: int | None = None
) -> BunkeringOperation | None:
    """Operation for nav/sidebar: route id if present, else active, else latest."""
    if route_op_id is not None:
        op = session.get(BunkeringOperation, int(route_op_id))
        if op:
            return op
    op = (
        session.query(BunkeringOperation)
        .filter_by(status="active")
        .order_by(BunkeringOperation.id.desc())
        .first()
    )
    if op:
        return op
    return session.query(BunkeringOperation).order_by(BunkeringOperation.id.desc()).first()


def set_active_operation(session: Session, op_id: int) -> BunkeringOperation | None:
    op = session.get(BunkeringOperation, op_id)
    if not op:
        return None
    for other in session.query(BunkeringOperation).all():
        other.status = "active" if other.id == op_id else "archived"
    session.commit()
    return op


def operation_list_item(op: BunkeringOperation) -> dict:
    info: BunkerInfo | None = op.bunker_info
    port = info.port if info else ""
    date_start = info.date_start if info else None
    hfo = (info.hfo_ordered_mt or 0) if info else 0
    mgo = (info.mgo_ordered_mt or 0) if info else 0
    return {
        "id": op.id,
        "name": op.name,
        "status": op.status,
        "created_at": op.created_at,
        "port": port,
        "date_start": date_start,
        "fuel_summary": f"HFO {hfo:.0f} MT · MGO {mgo:.0f} MT" if info else "",
    }


def backup_filename() -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    return f"bunkering_backup_{stamp}.db"


def safety_backup_dir() -> Path:
    path = DATA_DIR / "backups"
    path.mkdir(parents=True, exist_ok=True)
    return path


def make_pre_restore_backup(live_path: Path | None = None) -> Path | None:
    """Copy the live DB aside before restore. Returns backup path, or None if no live file."""
    dest = live_path or database_path()
    if not dest.is_file() or dest.stat().st_size == 0:
        return None
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safety = safety_backup_dir() / f"bunkering_pre_restore_{stamp}.db"
    safety.write_bytes(dest.read_bytes())
    return safety


def validate_sqlite_backup(path: Path) -> None:
    """Raise ValueError if path is not a usable bunkering SQLite database."""
    if not path.is_file():
        raise ValueError("Backup file not found")
    size = path.stat().st_size
    if size < 100:
        raise ValueError("Backup file looks empty or invalid")
    header = path.read_bytes()[:16]
    if header != _SQLITE_MAGIC:
        raise ValueError("File is not a valid SQLite database")

    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error as e:
        raise ValueError(f"Cannot open SQLite database: {e}") from e
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        if not row or str(row[0]).lower() != "ok":
            detail = row[0] if row else "unknown error"
            raise ValueError(f"SQLite integrity check failed: {detail}")
        names = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = [t for t in _REQUIRED_TABLES if t not in names]
        if missing:
            raise ValueError(
                "Backup is missing required tables: " + ", ".join(missing)
            )
    finally:
        conn.close()


def replace_database(upload_path: Path) -> Path | None:
    """Replace live DB after validation. Returns path of pre-restore safety copy (if any)."""
    validate_sqlite_backup(upload_path)
    safety = make_pre_restore_backup()
    engine.dispose()
    dest = database_path()
    dest.write_bytes(upload_path.read_bytes())
    return safety
