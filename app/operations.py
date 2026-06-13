"""Bunkering operations list, activate, and database backup helpers."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.db import DATA_DIR, engine
from app.models import BunkeringOperation, BunkerInfo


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


def replace_database(upload_path: Path) -> None:
    """Replace live DB file (caller must restart app after)."""
    engine.dispose()
    dest = database_path()
    dest.write_bytes(upload_path.read_bytes())
