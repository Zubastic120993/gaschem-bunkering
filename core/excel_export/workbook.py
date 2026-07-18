"""Build the bunkering operation Excel workbook."""

from __future__ import annotations

import tempfile
from datetime import date
from pathlib import Path

from openpyxl import Workbook

from app.services import build_monitoring_state, compute_operation_plan
from core.excel_export.helpers import _bunkered_by_tank, _fmt_display_date
from core.excel_export.sheets import (
    _add_bunker_info_validation,
    _add_bunker_plan_validation,
    _apply_print_layout,
    _write_bunker_info_sheet,
    _write_bunker_plan_sheet,
    _write_bunker_survey_sheet,
    _write_changelog_sheet,
    _write_sound_ullage_sheet,
    _write_summary_sheet,
)
from core.excel_export.styles import (
    EXPORT_VERSION,
    _REPORT_COLS,
    _SUMMARY_COLS,
)
from core.sound_report import build_sound_ullage_report

def export_operation_to_xlsx(session, operation) -> Path:
    info = operation.bunker_info
    plan = compute_operation_plan(session, operation)
    state = build_monitoring_state(session, operation)
    dash = state["summary"]
    from app.models import VesselDefault

    vessel = session.query(VesselDefault).first()
    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else ""
    export_date = (
        info.date_start.strftime("%Y-%m-%d")
        if info and info.date_start
        else date.today().strftime("%Y-%m-%d")
    )

    vol_by_tank = _bunkered_by_tank(dash.by_volume)
    snd_by_tank = _bunkered_by_tank(dash.by_soundings)

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    summary_last_row = _write_summary_sheet(
        ws,
        dash,
        vol_by_tank=vol_by_tank,
        snd_by_tank=snd_by_tank,
        info=info,
        vessel=vessel,
    )
    _apply_print_layout(
        ws,
        vessel_name=vessel_name,
        sheet_title="Summary",
        export_date=export_date,
        last_row=summary_last_row,
        last_col=_SUMMARY_COLS,
    )

    plan_by_tank = {p.tank_id: p for p in plan}
    report_rows = build_sound_ullage_report(session, operation)

    ws2 = wb.create_sheet("Bunker Info")
    info_last_row, hfo_row, mgo_row = _write_bunker_info_sheet(ws2, info, vessel, report_rows)
    _apply_print_layout(
        ws2,
        vessel_name=vessel_name,
        sheet_title="Bunker Info",
        export_date=export_date,
        last_row=info_last_row,
        last_col=2,
        landscape=False,
        fit_one_page=True,
    )
    _add_bunker_info_validation(ws2, hfo_row, mgo_row)

    ws3 = wb.create_sheet("Bunker Plan")
    plan_last_row, plan_data_last = _write_bunker_plan_sheet(ws3, plan, info, vessel)
    _apply_print_layout(
        ws3,
        vessel_name=vessel_name,
        sheet_title="Bunker Plan",
        export_date=export_date,
        last_row=plan_last_row,
        last_col=11,
        landscape=True,
    )
    _add_bunker_plan_validation(ws3, 4, plan_data_last)

    ws4 = wb.create_sheet("Sound Ullage Report")
    sound_last_row = _write_sound_ullage_sheet(
        ws4, report_rows, info, vessel, plan_by_tank
    )
    _apply_print_layout(
        ws4,
        vessel_name=vessel_name,
        sheet_title="Sound Ullage Report",
        export_date=export_date,
        last_row=sound_last_row,
        last_col=_REPORT_COLS,
        landscape=True,
        header_left=f"SOUND/ULLAGE REPORT — {vessel_name}",
        footer_center="Page &P of &N",
    )

    ws5 = wb.create_sheet("Bunker Survey")
    survey_last_row = _write_bunker_survey_sheet(ws5, report_rows, info, vessel)
    display_date = _fmt_display_date(info)
    _apply_print_layout(
        ws5,
        vessel_name=vessel_name,
        sheet_title="Bunker Survey",
        export_date=export_date,
        last_row=survey_last_row,
        last_col=_REPORT_COLS,
        landscape=False,
        fit_one_page=True,
        header_left=f"BUNKER SURVEY REPORT — {vessel_name} — {display_date}",
        footer_center="Confidential | Page &P of &N",
    )

    ws6 = wb.create_sheet("Changelog")
    _write_changelog_sheet(ws6)

    tmp = Path(tempfile.mkdtemp()) / f"bunkering_{EXPORT_VERSION}_{operation.id}.xlsx"
    wb.save(tmp)
    return tmp

