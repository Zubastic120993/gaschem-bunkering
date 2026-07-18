"""Application-layer Excel export — gathers ORM/state, then calls core workbook builder."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.models import BunkeringOperation, VesselDefault
from app.services import build_monitoring_state, compute_operation_plan
from core.excel_export import EXPORT_VERSION, build_operation_workbook
from core.sound_report import build_sound_ullage_report

__all__ = ["EXPORT_VERSION", "export_operation_to_xlsx"]


def export_operation_to_xlsx(session: Session, operation: BunkeringOperation) -> Path:
    info = operation.bunker_info
    plan = compute_operation_plan(session, operation)
    state = build_monitoring_state(session, operation)
    vessel = session.query(VesselDefault).first()
    report_rows = build_sound_ullage_report(session, operation)
    return build_operation_workbook(
        operation_id=operation.id,
        info=info,
        plan=plan,
        summary=state["summary"],
        vessel=vessel,
        report_rows=report_rows,
    )
