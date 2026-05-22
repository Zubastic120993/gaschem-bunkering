"""Export operation data to Excel workbook."""

from __future__ import annotations

import tempfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from app.services import build_monitoring_state, compute_operation_plan


def _write_tank_rows(ws, start_row: int, rows, totals) -> int:
    headers = [
        "Tank",
        "Grade",
        "Plan Bunker (m³)",
        "OBQ (m³)",
        "Current Vol (m³)",
        "Bunkered Vol (m³)",
        "Bunkered Mass (MT)",
        "% of Plan",
        "Avg Speed (m³/h)",
        "Last Speed (m³/h)",
        "ETA",
    ]
    for c, h in enumerate(headers, 1):
        ws.cell(start_row, c, h).font = Font(bold=True)
    r = start_row + 1
    for row in rows:
        ws.cell(r, 1, row.tank_id)
        ws.cell(r, 2, row.grade)
        ws.cell(r, 3, row.plan_bunker_m3)
        ws.cell(r, 4, row.obq_m3)
        ws.cell(r, 5, row.current_vol_m3)
        ws.cell(r, 6, row.bunkered_vol_m3)
        ws.cell(r, 7, row.bunkered_mass_mt)
        ws.cell(r, 8, row.pct_of_plan)
        ws.cell(r, 9, row.avg_speed_m3h)
        ws.cell(r, 10, row.last_speed_m3h)
        ws.cell(r, 11, row.eta)
        r += 1
    if totals:
        ws.cell(r, 1, "TOTAL").font = Font(bold=True)
        ws.cell(r, 3, totals.plan_bunker_m3)
        ws.cell(r, 4, totals.obq_m3)
        ws.cell(r, 5, totals.current_vol_m3)
        ws.cell(r, 6, totals.bunkered_vol_m3)
        ws.cell(r, 7, totals.bunkered_mass_mt)
        ws.cell(r, 8, totals.pct_of_plan)
        r += 1
    return r + 1


def _write_grade_tables(ws, start_row: int, section_title: str, grade_tables) -> int:
    row = start_row
    ws.cell(row, 1, section_title).font = Font(bold=True)
    row += 1
    for gt in grade_tables:
        ws.cell(row, 1, gt.grade).font = Font(bold=True, italic=True)
        row += 1
        row = _write_tank_rows(ws, row, gt.rows, gt.totals)
    return row + 1


def export_operation_to_xlsx(session, operation) -> Path:
    info = operation.bunker_info
    plan = compute_operation_plan(session, operation)
    state = build_monitoring_state(session, operation)
    dash = state["summary"]
    from app.models import VesselDefault

    vessel = session.query(VesselDefault).first()

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "BUNKERING - SUMMARY DASHBOARD"
    ws["A1"].font = Font(bold=True, size=14)

    row = 3
    row = _write_grade_tables(
        ws,
        row,
        "BY VOLUME — manually-entered Volume",
        dash.by_volume,
    )
    row = _write_grade_tables(
        ws,
        row,
        "BY SOUNDINGS — Volume from Sounding/Ullage + Trim",
        dash.by_soundings,
    )
    ws.cell(row, 1, "BY GRADE — ORDERED vs BUNKERED (both views)").font = Font(bold=True)
    grade_headers = [
        "Grade",
        "Ordered (MT)",
        "Bunkered by Vol (MT)",
        "Bunkered by Snd (MT)",
        "Diff Vol (MT)",
        "Diff Snd (MT)",
        "% Vol",
        "% Snd",
        "Density @15°C",
        "Vol @ Load (m³)",
    ]
    for c, h in enumerate(grade_headers, 1):
        ws.cell(row + 1, c, h).font = Font(bold=True)
    gr = row + 2
    for g in dash.by_grade:
        ws.cell(gr, 1, g.grade)
        ws.cell(gr, 2, g.ordered_mt)
        ws.cell(gr, 3, g.bunkered_by_vol_mt)
        ws.cell(gr, 4, g.bunkered_by_snd_mt)
        ws.cell(gr, 5, g.diff_vol_mt)
        ws.cell(gr, 6, g.diff_snd_mt)
        ws.cell(gr, 7, g.pct_vol)
        ws.cell(gr, 8, g.pct_snd)
        ws.cell(gr, 9, g.density)
        ws.cell(gr, 10, g.vol_at_load_m3)
        gr += 1

    ws2 = wb.create_sheet("Bunker Info")
    ws2["A1"] = "BUNKERING OPERATION"
    if vessel:
        ws2["A4"], ws2["B4"] = "Vessel", vessel.vessel_name
        ws2["A5"], ws2["B5"] = "IMO", vessel.imo_number
    ws2["A12"], ws2["B12"] = "Port", info.port
    ws2["A14"], ws2["B14"] = "HFO MT", info.hfo_ordered_mt
    ws2["A15"], ws2["B15"] = "MGO MT", info.mgo_ordered_mt

    ws3 = wb.create_sheet("Bunker Plan")
    for c, h in enumerate(
        ["Seq", "Tank", "Fill%", "Grade", "OBQ", "Vol@Max", "Planned", "Final%"], 1
    ):
        ws3.cell(1, c, h).font = Font(bold=True)
    for i, p in enumerate(plan, 2):
        ws3.cell(i, 1, p.sequence)
        ws3.cell(i, 2, p.tank_id)
        ws3.cell(i, 3, p.fill_pct)
        ws3.cell(i, 4, p.grade)
        ws3.cell(i, 5, p.obq_m3)
        ws3.cell(i, 6, p.vol_at_max_m3)
        ws3.cell(i, 7, p.planned_m3)
        ws3.cell(i, 8, p.final_fill_pct)

    tmp = Path(tempfile.mkdtemp()) / f"bunkering_{operation.id}.xlsx"
    wb.save(tmp)
    return tmp
