"""Export operation data to Excel workbook (v1.9)."""

from __future__ import annotations

import tempfile
from datetime import date, datetime, time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from app.services import build_monitoring_state, compute_operation_plan
from core.sound_report import build_sound_ullage_report

_EXPORT_VERSION = "v1.9"
EXPORT_VERSION = _EXPORT_VERSION
_LEFT_GUTTER_WIDTH = 3.0
_LEFT_GUTTER_COLS = 1
_REPORT_COLS = 9
_SOUND_DATA_COLS = 8
_SUMMARY_COLS = 11
_GRADE_SUMMARY_COLS = 10
_SHORTAGE_COLS = 4

_FMT_2DP = "0.00"
_FMT_PCT = "0.00%"
_FMT_INT = "0"
_FMT_VCF = "0.000000"

_ROW_TITLE = 36
_ROW_SUBTITLE = 22
_ROW_DATA = 20
_ROW_SIG = 28

_FILL_RED = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
_FILL_AMBER = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
_FILL_GREEN = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
_FILL_ALERT_RED = PatternFill(start_color="C0392B", end_color="C0392B", fill_type="solid")

_FONT_RED_BOLD = Font(bold=True, color="9C0006")
_FONT_WHITE_BOLD = Font(name="Calibri", bold=True, color="FFFFFF", size=10)
_FONT_WHITE_TITLE = Font(name="Calibri", bold=True, color="FFFFFF", size=16)
_FONT_WHITE_SUBTITLE = Font(name="Calibri", italic=True, color="FFFFFF", size=10)
_FONT_NAVY_BOLD = Font(name="Calibri", bold=True, color="1F3864", size=10)
_FONT_DATA = Font(name="Calibri", size=10, color="000000")
_FONT_NOTE = Font(name="Calibri", italic=True, size=9, color="666666")
_FONT_LABEL_BOLD = Font(name="Calibri", bold=True, size=10)
_FONT_PLACEHOLDER = Font(name="Calibri", italic=True, size=10, color="888888")
_FONT_WHITE_BOLD_18 = Font(name="Calibri", bold=True, color="FFFFFF", size=18)

_FILL_NAVY = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")
_FILL_NAVY_MID = PatternFill(start_color="2E5090", end_color="2E5090", fill_type="solid")
_FILL_SECTION = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
_FILL_ALT_ROW = PatternFill(start_color="F5F7FA", end_color="F5F7FA", fill_type="solid")
_FILL_WHITE = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
_FILL_TEAL = PatternFill(start_color="1A5276", end_color="1A5276", fill_type="solid")
_FILL_SLATE = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
_FILL_INFO_BLUE = PatternFill(start_color="EBF5FB", end_color="EBF5FB", fill_type="solid")
_FILL_SIG_GREY = PatternFill(start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")
_FILL_REMARKS = PatternFill(start_color="FDFEFE", end_color="FDFEFE", fill_type="solid")
_FILL_TRIM_NOTE = PatternFill(start_color="FAFAFA", end_color="FAFAFA", fill_type="solid")

_FONT_WHITE_TITLE_14 = Font(name="Calibri", bold=True, color="FFFFFF", size=14)
_FONT_ETA = Font(name="Calibri", italic=True, size=10, color="888888")
_FONT_SECTION_9 = Font(name="Calibri", bold=True, color="1F3864", size=9)
_FONT_HEADER_COMPACT = Font(name="Calibri", bold=True, color="FFFFFF", size=9)

_FILL_INPUT = PatternFill(start_color="FFFBE6", end_color="FFFBE6", fill_type="solid")

_ALIGN_CENTER_PLAIN = Alignment(horizontal="center", vertical="center")
_ALIGN_CENTER_ACROSS = Alignment(horizontal="centerContinuous", vertical="center")
_ALIGN_LEFT_PLAIN = Alignment(horizontal="left", vertical="center", wrap_text=True)
_ALIGN_RIGHT_PLAIN = Alignment(horizontal="right", vertical="center")

_SUMMARY_WIDTHS = {
    "A": 8, "B": 14, "C": 14, "D": 8, "E": 14, "F": 14, "G": 14,
    "H": 10, "I": 14, "J": 12, "K": 12,
}
_INFO_WIDTHS = {"A": 22, "B": 28}
_PLAN_WIDTHS = {
    "A": 5, "B": 8, "C": 12, "D": 14, "E": 10, "F": 14,
    "G": 14, "H": 12, "I": 10, "J": 10, "K": 14,
}
_CHANGELOG_WIDTHS = {"A": 10, "B": 14, "C": 16, "D": 50}

_PLAN_NOTE = (
    "Note: All tanks planned at 95% fill. Final% reflects OBQ + planned volume vs "
    "tank max. Tolerance band set to 90–98.5% (Max Fill% = 98.5%)."
)
_SHORTAGE_VOL_NOTE = (
    "* Vol method difference reflects manual entry; sounding method is authoritative"
)

_ALIGN_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
_ALIGN_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
_ALIGN_RIGHT = Alignment(horizontal="right", vertical="center")

_SIDE_THIN = Side(style="thin", color="CCCCCC")
_SIDE_MEDIUM = Side(style="medium", color="1F3864")
_BORDER_THIN = Border(
    left=_SIDE_THIN, right=_SIDE_THIN, top=_SIDE_THIN, bottom=_SIDE_THIN
)
_BORDER_MEDIUM_BOTTOM = Border(bottom=_SIDE_MEDIUM)

_MIN_FILL_PCT = 0.90
_MAX_FILL_PCT = 0.985


def _round2(value: float | None) -> float | None:
    if value is None:
        return None
    return round(value, 2)


def _round3(value: float | None) -> float | None:
    if value is None:
        return None
    return round(value, 3)


def _round_pct(value: float | None) -> float | None:
    if value is None:
        return None
    return round(value, 4)


def _round6(value: float | None) -> float | None:
    if value is None:
        return None
    return round(value, 6)


def _set_cell(
    ws,
    row: int,
    col: int,
    value,
    *,
    number_format: str | None = None,
    fill: PatternFill | None = None,
    font: Font | None = None,
    alignment: Alignment | None = None,
    border: Border | None = None,
):
    cell = ws.cell(row, col, value)
    if number_format is not None:
        cell.number_format = number_format
    if fill is not None:
        cell.fill = fill
    if font is not None:
        cell.font = font
    if alignment is not None:
        cell.alignment = alignment
    if border is not None:
        cell.border = border
    return cell


def _merge_row(
    ws,
    row: int,
    col_start: int,
    col_end: int,
    value,
    *,
    fill: PatternFill | None = None,
    font: Font | None = None,
    alignment: Alignment | None = None,
    height: float | None = None,
    border: Border | None = None,
) -> None:
    if col_end > col_start:
        ws.merge_cells(
            start_row=row,
            start_column=col_start,
            end_row=row,
            end_column=col_end,
        )
    _set_cell(
        ws,
        row,
        col_start,
        value,
        fill=fill,
        font=font,
        alignment=alignment or _ALIGN_LEFT,
        border=border,
    )
    if height:
        ws.row_dimensions[row].height = height


def _style_data_row(ws, row: int, col_start: int, col_end: int, *, even: bool) -> None:
    fill = _FILL_ALT_ROW if even else _FILL_WHITE
    for c in range(col_start, col_end + 1):
        cell = ws.cell(row, c)
        cell.fill = fill
        cell.font = _FONT_DATA
        cell.border = _BORDER_THIN
        cell.alignment = _ALIGN_LEFT


def _style_col_header_row(
    ws,
    row: int,
    col_start: int,
    col_end: int,
    headers: list[str],
    *,
    header_font: Font | None = None,
) -> None:
    font = header_font or _FONT_WHITE_BOLD
    for i, h in enumerate(headers):
        _set_cell(
            ws,
            row,
            col_start + i,
            h,
            fill=_FILL_NAVY_MID,
            font=font,
            alignment=_ALIGN_CENTER,
            border=_BORDER_THIN,
        )
        ws.row_dimensions[row].height = _ROW_DATA


def _set_report_col_widths(ws, widths: dict[str, float] | None = None) -> None:
    default = {"A": 18, "B": 18, "C": 14, "D": 12, "E": 12, "F": 12, "G": 12, "H": 12, "I": 12}
    for col, w in (widths or default).items():
        ws.column_dimensions[col].width = w


def _prepend_left_gutter(ws) -> None:
    """Insert a narrow empty column A on every sheet for print margin."""
    ws.insert_cols(1)
    ws.column_dimensions["A"].width = _LEFT_GUTTER_WIDTH
    _shift_merged_columns_right(ws)


def _shift_merged_columns_right(ws, cols: int = _LEFT_GUTTER_COLS) -> None:
    """openpyxl insert_cols does not shift merged ranges — fix after gutter insert."""
    merged = list(ws.merged_cells.ranges)
    specs = []
    for mr in merged:
        val = ws.cell(mr.min_row, mr.min_col).value
        if val is None:
            val = ws.cell(mr.min_row, mr.min_col + cols).value
        specs.append(
            (mr.min_row, mr.max_row, mr.min_col + cols, mr.max_col + cols, val)
        )
    for mr in merged:
        ws.unmerge_cells(str(mr))
    for min_row, max_row, min_col, max_col, val in specs:
        ws.merge_cells(
            start_row=min_row,
            start_column=min_col,
            end_row=max_row,
            end_column=max_col,
        )
        if val is not None:
            ws.cell(min_row, min_col, val)


def _data_col(col: int) -> int:
    return col + _LEFT_GUTTER_COLS


def _cell_ref(col: int, row: int) -> str:
    return f"{get_column_letter(_data_col(col))}{row}"


def _fmt_display_date(info) -> str:
    if info and info.date_start:
        return info.date_start.strftime("%d-%b-%Y")
    return date.today().strftime("%d-%b-%Y")


def _trim_note(trim_start, trim_end) -> str:
    trim = trim_start if trim_start is not None else trim_end
    trim_txt = f"{trim:g} m" if trim is not None else "—"
    if trim is not None and abs(trim) <= 0.3:
        wedge = "Wedge correction: not applicable (trim within ±0.3 m threshold)."
    else:
        wedge = "Wedge correction: review required (trim outside ±0.3 m threshold)."
    return (
        "Note: START readings taken by Sounding (near-empty tanks). "
        "END readings taken by Ullage. "
        f"Trim {trim_txt} applied at both readings. {wedge}"
    )


def _obq_for_tank(plan_by_tank: dict, tank_id: str) -> float:
    plan = plan_by_tank.get(tank_id)
    if plan is None:
        return 0.0
    obq = getattr(plan, "obq_m3", None)
    if obq is None and isinstance(plan, dict):
        obq = plan.get("obq_m3")
    return float(obq or 0)


def _snd_cell_value(snd_cm: float | None):
    if snd_cm is None:
        return None
    rounded = round(snd_cm)
    return int(rounded) if abs(snd_cm - rounded) < 1e-6 else snd_cm


def _bunkered_mt(tank) -> float | None:
    end = tank.end.mass_mt
    start = tank.start.mass_mt
    if end is None:
        return None
    if start is None:
        return _round2(end)
    return _round2(max(0.0, end - start))


def _master_cell(ws, row: int, col: int):
    cell = ws.cell(row, col)
    if not isinstance(cell, MergedCell):
        return cell
    for merged in ws.merged_cells.ranges:
        if merged.min_row <= row <= merged.max_row and merged.min_col <= col <= merged.max_col:
            return ws.cell(merged.min_row, merged.min_col)
    return cell


def _apply_outer_border(
    ws,
    last_row: int,
    last_col: int,
    *,
    first_row: int = 1,
) -> None:
    _apply_rect_outer_border(ws, first_row, last_row, 1, last_col)


def _apply_rect_outer_border(
    ws,
    min_row: int,
    max_row: int,
    min_col: int,
    max_col: int,
) -> None:
    """Paint a continuous outer border, including merged-cell right/bottom edges."""
    outer = Side(style="thin", color="1F3864")

    def _edge(cell, *, left=False, right=False, top=False, bottom=False) -> None:
        b = cell.border
        cell.border = Border(
            left=outer if left else b.left,
            right=outer if right else b.right,
            top=outer if top else b.top,
            bottom=outer if bottom else b.bottom,
        )

    for c in range(min_col, max_col + 1):
        _edge(
            _master_cell(ws, min_row, c),
            top=True,
            left=c == min_col,
            right=c == max_col,
        )
        _edge(
            _master_cell(ws, max_row, c),
            bottom=True,
            left=c == min_col,
            right=c == max_col,
        )
    for r in range(min_row + 1, max_row):
        _edge(_master_cell(ws, r, min_col), left=True)
        _edge(_master_cell(ws, r, max_col), right=True)


def _remain_mt(ordered: float | None, bunkered: float | None) -> float | None:
    if ordered is None or bunkered is None:
        return None
    return round(max(0.0, ordered - bunkered), 2)


def _bunkered_by_tank(grade_tables) -> dict[str, float]:
    out: dict[str, float] = {}
    for gt in grade_tables:
        for row in gt.rows:
            if row.tank_id and row.bunkered_vol_m3 is not None:
                out[row.tank_id] = row.bunkered_vol_m3
    return out


def _pct_fill(pct: float | None) -> PatternFill | None:
    if pct is None:
        return None
    if pct > 1.0:
        return _FILL_RED
    if pct < 0.90:
        return _FILL_AMBER
    return _FILL_GREEN


def _vol_variance(vol_bunkered: float | None, snd_bunkered: float | None) -> float | None:
    if vol_bunkered is None or snd_bunkered is None:
        return None
    return round(vol_bunkered - snd_bunkered, 2)


def _variance_fill(diff: float | None, plan_m3: float | None) -> PatternFill | None:
    if diff is None or not plan_m3:
        return None
    if abs(diff) > plan_m3 * 0.05:
        return _FILL_AMBER
    return None


def _plan_status(final_pct: float | None) -> tuple[str, PatternFill | None]:
    if final_pct is None:
        return "", None
    if final_pct > _MAX_FILL_PCT:
        delta = (final_pct - _MAX_FILL_PCT) * 100
        return f"OVER (+{delta:.2f}%)", _FILL_RED
    if final_pct < _MIN_FILL_PCT:
        delta = (_MIN_FILL_PCT - final_pct) * 100
        return f"UNDER (-{delta:.2f}%)", _FILL_AMBER
    return "OK", _FILL_GREEN


def _fmt_time_with_date(info, time_str: str | None) -> str:
    if not time_str:
        return "—"
    if info and info.date_start:
        return f"{time_str}  {info.date_start.strftime('%d-%b-%Y')}"
    return time_str


def _operation_times(info, report_rows) -> tuple[str, str, str]:
    start_str = end_str = ""
    if report_rows:
        start_str = report_rows[0].start.time or ""
        end_str = report_rows[0].end.time or ""
    if not start_str and info.pumping_started:
        start_str = info.pumping_started.strftime("%H:%M")
    if not end_str and info.pumping_completed:
        end_str = info.pumping_completed.strftime("%H:%M")
    if not start_str and info.hoses_connected:
        start_str = info.hoses_connected.strftime("%H:%M")
    if not end_str and info.hoses_disconnected:
        end_str = info.hoses_disconnected.strftime("%H:%M")
    commence = _fmt_time_with_date(info, start_str) if start_str else "—"
    complete = _fmt_time_with_date(info, end_str) if end_str else "—"
    duration = "—"
    if start_str and end_str and info.date_start:
        try:
            sh, sm = [int(x) for x in start_str.split(":")[:2]]
            eh, em = [int(x) for x in end_str.split(":")[:2]]
            start_m = sh * 60 + sm
            end_m = eh * 60 + em
            if end_m < start_m:
                end_m += 24 * 60
            mins = end_m - start_m
            duration = f"{mins // 60}h {mins % 60}min"
        except (ValueError, IndexError):
            pass
    if duration != "—":
        duration = f"{duration} (calculated)"
    return commence, complete, duration


def _style_summary_total_row(ws, row: int, cols: int = _SUMMARY_COLS) -> None:
    for c in range(1, cols + 1):
        cell = ws.cell(row, c)
        cell.fill = _FILL_NAVY
        cell.font = _FONT_WHITE_BOLD
        cell.border = _BORDER_THIN
        cell.alignment = _ALIGN_CENTER_PLAIN


def _fill_total_row(
    ws,
    row: int,
    cols: int,
    *,
    label: str = "TOTAL",
    values: dict[int, tuple] | None = None,
) -> None:
    """Apply full-width navy styling and optional numeric values on a TOTAL row."""
    _style_summary_total_row(ws, row, cols)
    ws.cell(row, 1, label)
    for col, item in (values or {}).items():
        val, fmt = item if isinstance(item, tuple) else (item, None)
        _set_cell(
            ws,
            row,
            col,
            val,
            number_format=fmt,
            fill=_FILL_NAVY,
            font=_FONT_WHITE_BOLD,
            alignment=_ALIGN_CENTER_PLAIN,
        )
    for c in range(1, cols + 1):
        cell = ws.cell(row, c)
        cell.fill = _FILL_NAVY
        cell.font = _FONT_WHITE_BOLD
        cell.border = _BORDER_THIN


def _align_sound_data_row(ws, row: int) -> None:
    ws.cell(row, 1).alignment = _ALIGN_LEFT_PLAIN
    ws.cell(row, 2).alignment = _ALIGN_LEFT_PLAIN
    for c in range(3, _SOUND_DATA_COLS + 1):
        ws.cell(row, c).alignment = _ALIGN_CENTER_PLAIN


def _extend_row_fill(ws, row: int, col_start: int, col_end: int, fill) -> None:
    for c in range(col_start, col_end + 1):
        ws.cell(row, c).fill = fill
        ws.cell(row, c).border = _BORDER_THIN


def _apply_info_sheet_border(ws, last_row: int) -> None:
    """Outer border on A1:B{last_row} with merged-cell aware perimeter."""
    _apply_rect_outer_border(ws, 1, last_row, 1, 2)
    for r in range(1, last_row + 1):
        for c in range(1, 3):
            cell = ws.cell(r, c)
            if isinstance(cell, MergedCell):
                continue
            if cell.border is None or cell.border == Border():
                cell.border = _BORDER_THIN
    outer = Side(style="thin", color="1F3864")
    title_border = Border(left=outer, right=outer, top=outer, bottom=outer)
    for c in (1, 2):
        ws.cell(1, c).border = title_border


def _stroke_sheet_border(ws, last_row: int, last_col: int, *, first_row: int = 1) -> None:
    _apply_outer_border(ws, last_row, last_col, first_row=first_row)
    for r in range(first_row, last_row + 1):
        for c in range(1, last_col + 1):
            cell = ws.cell(r, c)
            if isinstance(cell, MergedCell):
                continue
            if cell.border is None or cell.border == Border():
                cell.border = _BORDER_THIN


def _write_tank_rows(
    ws,
    start_row: int,
    rows,
    totals,
    *,
    vol_by_tank: dict[str, float],
    snd_by_tank: dict[str, float],
) -> int:
    headers = [
        "Tank",
        "Plan Bunker (m³)",
        "OBQ (m³)",
        "Current Vol (m³)",
        "Bunkered Vol (m³)",
        "Bunkered Mass (MT)",
        "% of Plan",
        "Vol vs Snd Diff (m³)",
        "Avg Speed (m³/h)",
        "Last Speed (m³/h)",
        "ETA (time)",
    ]
    _style_col_header_row(ws, start_row, 1, len(headers), headers)
    ws.row_dimensions[start_row].height = 30
    r = start_row + 1
    for idx, row in enumerate(rows):
        even = idx % 2 == 1
        base_fill = _FILL_ALT_ROW if even else _FILL_WHITE
        _style_data_row(ws, r, 1, _SUMMARY_COLS, even=even)
        ws.cell(r, 1, row.tank_id).alignment = _ALIGN_LEFT_PLAIN
        for c in range(2, 11):
            ws.cell(r, c).alignment = _ALIGN_CENTER_PLAIN
        _set_cell(ws, r, 2, _round2(row.plan_bunker_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 3, _round2(row.obq_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 4, _round2(row.current_vol_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 5, _round2(row.bunkered_vol_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 6, _round2(row.bunkered_mass_mt), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        pct = _round_pct(row.pct_of_plan)
        _set_cell(
            ws,
            r,
            7,
            pct,
            number_format=_FMT_PCT,
            fill=_pct_fill(pct) or base_fill,
            alignment=_ALIGN_CENTER_PLAIN,
        )
        vol_val = vol_by_tank.get(row.tank_id, row.bunkered_vol_m3)
        snd_val = snd_by_tank.get(row.tank_id)
        diff = _vol_variance(vol_val, snd_val)
        _set_cell(
            ws,
            r,
            8,
            diff,
            number_format=_FMT_2DP,
            fill=_variance_fill(diff, row.plan_bunker_m3) or base_fill,
            alignment=_ALIGN_CENTER_PLAIN,
        )
        _set_cell(ws, r, 9, _round2(row.avg_speed_m3h), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 10, _round2(row.last_speed_m3h), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(
            ws,
            r,
            11,
            row.eta,
            font=_FONT_ETA,
            alignment=_ALIGN_RIGHT_PLAIN,
            fill=base_fill,
        )
        r += 1
    if totals:
        _fill_total_row(
            ws,
            r,
            _SUMMARY_COLS,
            values={
                2: (_round2(totals.plan_bunker_m3), _FMT_2DP),
                3: (_round2(totals.obq_m3), _FMT_2DP),
                4: (_round2(totals.current_vol_m3), _FMT_2DP),
                5: (_round2(totals.bunkered_vol_m3), _FMT_2DP),
                6: (_round2(totals.bunkered_mass_mt), _FMT_2DP),
                7: (_round_pct(totals.pct_of_plan), _FMT_PCT),
            },
        )
        r += 1
    return r


def _write_grade_tables(
    ws,
    start_row: int,
    section_title: str,
    grade_tables,
    *,
    vol_by_tank: dict[str, float],
    snd_by_tank: dict[str, float],
) -> int:
    block_start = start_row
    row = start_row
    _merge_row(
        ws,
        row,
        1,
        _SUMMARY_COLS,
        section_title,
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    row += 1
    for gt in grade_tables:
        _merge_row(
            ws,
            row,
            1,
            _SUMMARY_COLS,
            gt.grade,
            fill=_FILL_SECTION,
            font=_FONT_NAVY_BOLD,
            alignment=_ALIGN_CENTER,
            border=_BORDER_MEDIUM_BOTTOM,
        )
        ws.row_dimensions[row].height = _ROW_DATA
        row += 1
        row = _write_tank_rows(
            ws,
            row,
            gt.rows,
            gt.totals,
            vol_by_tank=vol_by_tank,
            snd_by_tank=snd_by_tank,
        )
    _apply_outer_border(ws, row - 1, _SUMMARY_COLS, first_row=block_start)
    return row


def _write_shortage_alert_block(ws, start_row: int, by_grade) -> int:
    row = start_row
    _merge_row(
        ws,
        row,
        1,
        _SHORTAGE_COLS,
        "SHORTAGE ALERT",
        fill=_FILL_ALERT_RED,
        font=Font(name="Calibri", bold=True, color="FFFFFF", size=12),
        alignment=_ALIGN_CENTER,
    )
    for c in range(1, _SHORTAGE_COLS + 1):
        ws.cell(row, c).fill = _FILL_ALERT_RED
        ws.cell(row, c).border = _BORDER_THIN
    row += 1

    for g in by_grade:
        ordered = g.ordered_mt
        recv_vol = g.bunkered_by_vol_mt
        recv_snd = g.bunkered_by_snd_mt
        if ordered is None:
            continue
        shortage_vol = _remain_mt(ordered, recv_vol)
        shortage_snd = _remain_mt(ordered, recv_snd)
        shortage_pct = (
            round(shortage_snd / ordered, 4) if shortage_snd is not None and ordered else None
        )
        alert = shortage_pct is not None and shortage_pct > 0.01
        prefix = f"{g.grade} — " if len(by_grade) > 1 else ""
        rows_data = [
            (f"{prefix}Ordered (MT)", ordered, "ordered"),
            (f"{prefix}Received — Vol Method (MT)", _round2(recv_vol), "received"),
            (f"{prefix}Received — Sounding Method (MT)", _round2(recv_snd), "received"),
            (f"{prefix}Shortage vs Vol (MT)", shortage_vol, "shortage"),
            (f"{prefix}Shortage vs Snd (MT)", shortage_snd, "shortage"),
            (f"{prefix}Shortage %", shortage_pct, "shortage"),
        ]
        for label, val, kind in rows_data:
            is_shortage = kind == "shortage" and alert
            if is_shortage:
                fill = _FILL_ALERT_RED
                font = _FONT_WHITE_BOLD
            elif kind == "received":
                fill = _FILL_ALT_ROW
                font = _FONT_DATA
            else:
                fill = _FILL_WHITE
                font = _FONT_DATA
            fmt = _FMT_PCT if label.endswith("Shortage %") else _FMT_2DP
            for c in range(1, _SHORTAGE_COLS + 1):
                ws.cell(row, c).border = _BORDER_THIN
                ws.cell(row, c).fill = fill
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
            ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=4)
            _set_cell(
                ws,
                row,
                1,
                label,
                font=font,
                fill=fill,
                alignment=_ALIGN_LEFT_PLAIN,
            )
            _set_cell(
                ws,
                row,
                3,
                val,
                number_format=fmt if val is not None else None,
                font=font,
                fill=fill,
                alignment=_ALIGN_RIGHT_PLAIN,
            )
            row += 1
        row += 1
    return row


def _write_shortage_vol_note(ws, row: int) -> int:
    _merge_row(
        ws,
        row,
        1,
        _SHORTAGE_COLS,
        _SHORTAGE_VOL_NOTE,
        fill=_FILL_WHITE,
        font=_FONT_NOTE,
        alignment=_ALIGN_LEFT_PLAIN,
    )
    for c in range(1, _SHORTAGE_COLS + 1):
        ws.cell(row, c).fill = _FILL_WHITE
    ws.row_dimensions[row].height = 28
    return row + 1


def _write_summary_sheet(
    ws,
    dash,
    *,
    vol_by_tank: dict[str, float],
    snd_by_tank: dict[str, float],
    info,
    vessel,
) -> int:
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws, _SUMMARY_WIDTHS)

    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else "—"
    imo = vessel.imo_number if vessel and vessel.imo_number else "—"
    port = info.port or "—" if info else "—"
    display_date = _fmt_display_date(info)

    _merge_row(
        ws,
        1,
        1,
        _SUMMARY_COLS,
        "BUNKERING - SUMMARY DASHBOARD",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_TITLE_14,
        alignment=_ALIGN_CENTER,
        height=_ROW_TITLE,
    )
    _merge_row(
        ws,
        2,
        1,
        _SUMMARY_COLS,
        f"Vessel: {vessel_name}  |  IMO: {imo}  |  Port: {port}  |  Date: {display_date}",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_SUBTITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
    )
    ws.freeze_panes = "A3"

    row = 3
    row = _write_grade_tables(
        ws,
        row,
        "BY VOLUME — manually-entered Volume",
        dash.by_volume,
        vol_by_tank=vol_by_tank,
        snd_by_tank=snd_by_tank,
    )
    row = _write_grade_tables(
        ws,
        row,
        "BY SOUNDINGS — Volume from Sounding/Ullage + Trim",
        dash.by_soundings,
        vol_by_tank=vol_by_tank,
        snd_by_tank=snd_by_tank,
    )

    _merge_row(
        ws,
        row,
        1,
        _GRADE_SUMMARY_COLS,
        "BY GRADE — ORDERED vs BUNKERED (both views)",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    row += 1
    grade_headers = [
        "Grade",
        "Ordered (MT)",
        "Density @15°C",
        "Vol @ Load (m³)",
        "Bunkered by Vol (MT)",
        "% Vol, bunkered",
        "Remain Vol (MT)",
        "Bunkered by Snd (MT)",
        "% Snd, bunkered",
        "Remain Snd (MT)",
    ]
    _style_col_header_row(ws, row, 1, len(grade_headers), grade_headers)
    ws.row_dimensions[row].height = 30
    row += 1
    for g in dash.by_grade:
        for c in range(1, len(grade_headers) + 1):
            cell = ws.cell(row, c)
            cell.fill = _FILL_INFO_BLUE
            cell.font = _FONT_DATA
            cell.border = _BORDER_THIN
            cell.alignment = _ALIGN_CENTER_PLAIN if c > 1 else _ALIGN_LEFT_PLAIN
        ws.cell(row, 1, g.grade).font = _FONT_LABEL_BOLD
        _set_cell(ws, row, 2, _round2(g.ordered_mt), number_format=_FMT_2DP)
        _set_cell(ws, row, 3, _round2(g.density), number_format=_FMT_2DP)
        _set_cell(ws, row, 4, _round2(g.vol_at_load_m3), number_format=_FMT_2DP)
        _set_cell(ws, row, 5, _round2(g.bunkered_by_vol_mt), number_format=_FMT_2DP)
        pct_vol = _round_pct(g.pct_vol)
        _set_cell(ws, row, 6, pct_vol, number_format=_FMT_PCT, fill=_pct_fill(pct_vol))
        _set_cell(
            ws,
            row,
            7,
            _remain_mt(g.ordered_mt, g.bunkered_by_vol_mt),
            number_format=_FMT_2DP,
        )
        _set_cell(ws, row, 8, _round2(g.bunkered_by_snd_mt), number_format=_FMT_2DP)
        pct_snd = _round_pct(g.pct_snd)
        _set_cell(ws, row, 9, pct_snd, number_format=_FMT_PCT, fill=_pct_fill(pct_snd))
        _set_cell(
            ws,
            row,
            10,
            _remain_mt(g.ordered_mt, g.bunkered_by_snd_mt),
            number_format=_FMT_2DP,
        )
        row += 1

    row = _write_shortage_alert_block(ws, row, dash.by_grade)
    row = _write_shortage_vol_note(ws, row)
    _apply_outer_border(ws, row - 1, _SUMMARY_COLS, first_row=1)
    return row


def _write_info_divider(ws, row: int, title: str) -> None:
    _merge_row(
        ws,
        row,
        1,
        2,
        title,
        fill=_FILL_SECTION,
        font=_FONT_SECTION_9,
        alignment=_ALIGN_CENTER,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    ws.row_dimensions[row].height = _ROW_DATA


def _write_info_field(
    ws,
    row: int,
    label: str,
    value,
    *,
    even: bool,
    number_format: str | None = None,
    input_cell: bool = False,
    alert: bool = False,
    value_font: Font | None = None,
) -> None:
    value_fill = _FILL_INPUT if input_cell else (_FILL_ALT_ROW if even else _FILL_WHITE)
    if alert:
        value_fill = _FILL_ALERT_RED
    _set_cell(
        ws,
        row,
        1,
        label,
        font=_FONT_LABEL_BOLD,
        fill=_FILL_INFO_BLUE,
        alignment=Alignment(horizontal="right", vertical="center"),
        border=_BORDER_THIN,
    )
    val_font = _FONT_WHITE_BOLD if alert else (value_font or _FONT_DATA)
    _set_cell(
        ws,
        row,
        2,
        value,
        font=val_font,
        fill=value_fill,
        alignment=_ALIGN_LEFT_PLAIN,
        border=_BORDER_THIN,
        number_format=number_format,
    )


def _write_info_title_bar(ws, title: str) -> None:
    """Title row A1:B1 — centerContinuous (not merged) so B1 keeps full borders."""
    outer = Side(style="thin", color="1F3864")
    title_border = Border(left=outer, right=outer, top=outer, bottom=outer)
    _set_cell(
        ws,
        1,
        1,
        title,
        fill=_FILL_NAVY,
        font=_FONT_WHITE_TITLE_14,
        alignment=_ALIGN_CENTER_ACROSS,
        border=title_border,
    )
    _set_cell(ws, 1, 2, None, fill=_FILL_NAVY, border=title_border)
    ws.row_dimensions[1].height = _ROW_TITLE


def _write_bunker_info_sheet(ws, info, vessel, report_rows) -> tuple[int, int, int]:
    """Returns (last_row, hfo_density_row, mgo_density_row)."""
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws, _INFO_WIDTHS)

    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else "—"
    imo = vessel.imo_number if vessel and vessel.imo_number else "—"
    port = info.port or "—" if info else "—"
    display_date = _fmt_display_date(info)
    commence, complete, duration = _operation_times(info, report_rows)

    _write_info_title_bar(ws, "BUNKERING OPERATION")
    _merge_row(
        ws,
        2,
        1,
        2,
        f"Vessel: {vessel_name}  |  Port: {port}  |  {display_date}",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_SUBTITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
    )
    ws.row_dimensions[3].height = 6

    row = 4
    _write_info_divider(ws, row, "VESSEL DETAILS")
    row += 1
    vessel_fields = [
        ("Vessel", vessel_name),
        ("IMO", imo),
        ("Port", port),
        ("BDN No", info.bdn_number or "—"),
        ("Supplier", info.supplier or "—"),
        ("Commencement", commence),
        ("Completion", complete),
        ("Duration", duration),
    ]
    for i, (lbl, val) in enumerate(vessel_fields):
        kwargs = {"even": i % 2 == 1}
        if lbl == "Duration":
            kwargs["value_font"] = _FONT_NOTE
        _write_info_field(ws, row, lbl, val, **kwargs)
        row += 1

    _write_info_divider(ws, row, "CARGO QUANTITIES")
    row += 1
    _write_info_field(
        ws, row, "HFO MT", _round2(info.hfo_ordered_mt), even=False, number_format=_FMT_2DP
    )
    row += 1
    _write_info_field(
        ws, row, "MGO MT", _round2(info.mgo_ordered_mt), even=True, number_format=_FMT_2DP
    )
    row += 1

    _write_info_divider(ws, row, "FUEL PROPERTIES")
    row += 1
    hfo_density_row = row
    _write_info_field(
        ws,
        row,
        "HFO Density @15°C",
        _round2(info.hfo_density),
        even=False,
        number_format=_FMT_2DP,
    )
    row += 1
    mgo_density_row = row
    mgo_mt = info.mgo_ordered_mt or 0
    if mgo_mt > 0 and info.mgo_density is None:
        _write_info_field(ws, row, "MGO Density @15°C", "⚠ REQUIRED", even=True, alert=True, input_cell=True)
    elif mgo_mt <= 0:
        _write_info_field(ws, row, "MGO Density @15°C", "N/A", even=True)
    else:
        _write_info_field(
            ws,
            row,
            "MGO Density @15°C",
            _round2(info.mgo_density),
            even=True,
            number_format=_FMT_2DP,
        )
    row += 1

    last_row = row - 1
    _apply_info_sheet_border(ws, last_row)
    return last_row, hfo_density_row, mgo_density_row


def _write_bunker_plan_sheet(ws, plan, info, vessel) -> int:
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws, _PLAN_WIDTHS)
    plan_cols = 11

    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else "—"
    grade_label = plan[0].grade if plan else "—"
    ordered = info.hfo_ordered_mt if info else 0
    if plan and "MGO" in (plan[0].grade or ""):
        ordered = info.mgo_ordered_mt if info else 0

    _merge_row(
        ws,
        1,
        1,
        plan_cols,
        "BUNKER PLAN",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_TITLE_14,
        alignment=_ALIGN_CENTER,
        height=_ROW_TITLE,
    )
    _merge_row(
        ws,
        2,
        1,
        plan_cols,
        f"Vessel: {vessel_name}  |  Grade: {grade_label}  |  Ordered: {_round2(ordered)} MT",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_SUBTITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
    )

    header_row = 3
    plan_headers = [
        "Seq",
        "Tank",
        "Target Fill%",
        "Grade",
        "OBQ (m³)",
        "Vol @ 100% (m³)",
        "Planned Vol (m³)",
        "Final Fill%",
        "Min Fill%",
        "Max Fill%",
        "Status",
    ]
    _style_col_header_row(ws, header_row, 1, plan_cols, plan_headers)
    ws.row_dimensions[header_row].height = 30

    if not plan:
        note_row = header_row + 1
        _merge_row(ws, note_row, 1, plan_cols, _PLAN_NOTE, font=_FONT_NOTE)
        _apply_outer_border(ws, note_row, plan_cols)
        return note_row, header_row

    data_start = header_row + 1
    totals = {"obq": 0.0, "vol_max": 0.0, "planned": 0.0}
    for i, p in enumerate(plan):
        r = data_start + i
        even = i % 2 == 1
        _style_data_row(ws, r, 1, plan_cols, even=even)
        for c in range(1, plan_cols + 1):
            ws.cell(r, c).alignment = _ALIGN_CENTER_PLAIN
        ws.cell(r, 1, p.sequence)
        ws.cell(r, 2, p.tank_id)
        _set_cell(ws, r, 3, p.fill_pct, number_format=_FMT_PCT, alignment=_ALIGN_CENTER_PLAIN)
        ws.cell(r, 4, p.grade)
        _set_cell(ws, r, 5, _round2(p.obq_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 6, _round2(p.vol_at_max_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 7, _round2(p.planned_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 8, _round_pct(p.final_fill_pct), number_format=_FMT_PCT, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 9, _MIN_FILL_PCT, number_format=_FMT_PCT, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, r, 10, _MAX_FILL_PCT, number_format=_FMT_PCT, alignment=_ALIGN_CENTER_PLAIN)
        status, status_fill = _plan_status(p.final_fill_pct)
        _set_cell(ws, r, 11, status, fill=status_fill, alignment=_ALIGN_CENTER_PLAIN)
        totals["obq"] += p.obq_m3 or 0
        totals["vol_max"] += p.vol_at_max_m3 or 0
        totals["planned"] += p.planned_m3 or 0

    total_row = data_start + len(plan)
    _fill_total_row(
        ws,
        total_row,
        plan_cols,
        values={
            5: (_round2(totals["obq"]), _FMT_2DP),
            6: (_round2(totals["vol_max"]), _FMT_2DP),
            7: (_round2(totals["planned"]), _FMT_2DP),
        },
    )

    note_row = total_row + 1
    _merge_row(
        ws,
        note_row,
        1,
        plan_cols,
        _PLAN_NOTE,
        fill=_FILL_ALT_ROW,
        font=_FONT_NOTE,
        alignment=_ALIGN_LEFT_PLAIN,
    )
    ws.row_dimensions[note_row].height = 36

    last_row = note_row
    _apply_outer_border(ws, last_row, plan_cols, first_row=1)
    return last_row, total_row - 1


def _write_sound_reading_section(
    ws,
    row: int,
    title: str,
    tanks,
    *,
    phase: str,
) -> int:
    snap_attr = "start" if phase == "start" else "end"
    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        title,
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_CENTER,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    ws.row_dimensions[row].height = _ROW_DATA
    row += 1
    headers = [
        "Tank",
        "Mode",
        "Snd/Ull (cm)",
        "Volume (m³)",
        "Temp (°C)",
        "Density (kg/m³)",
        "VCF (54B)",
        "Mass (MT)",
    ]
    _style_col_header_row(ws, row, 1, _SOUND_DATA_COLS, headers)
    row += 1
    for idx, tank in enumerate(tanks):
        snap = getattr(tank, snap_attr)
        _style_data_row(ws, row, 1, _SOUND_DATA_COLS, even=idx % 2 == 1)
        ws.cell(row, 1, tank.tank_id)
        ws.cell(row, 2, snap.mode or "")
        _set_cell(ws, row, 3, _snd_cell_value(snap.snd_cm), number_format=_FMT_INT)
        _set_cell(ws, row, 4, _round2(snap.volume_m3), number_format=_FMT_2DP)
        _set_cell(ws, row, 5, _round2(snap.temp_c), number_format=_FMT_2DP)
        _set_cell(ws, row, 6, _round2(snap.density), number_format=_FMT_2DP)
        _set_cell(ws, row, 7, _round6(snap.vcf), number_format=_FMT_VCF)
        _set_cell(ws, row, 8, _round2(snap.mass_mt), number_format=_FMT_2DP)
        _align_sound_data_row(ws, row)
        row += 1
    return row


def _write_received_quantities_block(ws, row: int, tanks, plan_by_tank: dict) -> int:
    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        "RECEIVED QUANTITIES",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_CENTER,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    for c in range(1, _REPORT_COLS + 1):
        ws.cell(row, c).fill = _FILL_NAVY
        ws.cell(row, c).font = _FONT_WHITE_BOLD
    row += 1
    headers = ["Tank", "OBQ (m³)", "Final Vol (m³)", "Bunkered (m³)", "Bunkered (MT)"]
    _style_col_header_row(ws, row, 1, 5, headers)
    for c in range(6, _REPORT_COLS + 1):
        ws.cell(row, c).fill = _FILL_NAVY_MID
        ws.cell(row, c).font = _FONT_WHITE_BOLD
        ws.cell(row, c).border = _BORDER_THIN
    row += 1

    totals = {"obq": 0.0, "final": 0.0, "bunk": 0.0, "mt": 0.0}
    has_data = False
    for idx, tank in enumerate(tanks):
        obq = _obq_for_tank(plan_by_tank, tank.tank_id)
        final_vol = tank.end.volume_m3 or 0.0
        bunk_m3 = max(0.0, final_vol - obq)
        bunk_mt = _bunkered_mt(tank)
        even = idx % 2 == 1
        row_fill = _FILL_ALT_ROW if even else _FILL_WHITE
        _style_data_row(ws, row, 1, 5, even=even)
        ws.cell(row, 1, tank.tank_id).alignment = _ALIGN_LEFT_PLAIN
        for c in range(2, 6):
            ws.cell(row, c).alignment = _ALIGN_CENTER_PLAIN
        _set_cell(ws, row, 2, _round2(obq), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, row, 3, _round2(final_vol), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, row, 4, _round2(bunk_m3), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, row, 5, _round2(bunk_mt), number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _extend_row_fill(ws, row, 6, _REPORT_COLS, row_fill)
        ws.cell(row, 5).border = Border(
            left=_SIDE_THIN,
            right=_SIDE_MEDIUM,
            top=_SIDE_THIN,
            bottom=_SIDE_THIN,
        )
        totals["obq"] += obq
        totals["final"] += final_vol
        totals["bunk"] += bunk_m3
        if bunk_mt is not None:
            totals["mt"] += bunk_mt
            has_data = True
        row += 1

    total_values = {
        2: (_round2(totals["obq"]), _FMT_2DP),
        3: (_round2(totals["final"]), _FMT_2DP),
        4: (_round2(totals["bunk"]), _FMT_2DP),
    }
    if has_data:
        total_values[5] = (_round2(totals["mt"]), _FMT_2DP)
    _fill_total_row(ws, row, _REPORT_COLS, values=total_values)
    return row + 1


def _write_signature_block_sound(ws, row: int) -> int:
    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        "SIGNATURES",
        fill=_FILL_SIG_GREY,
        font=_FONT_LABEL_BOLD,
        alignment=_ALIGN_CENTER,
    )
    row += 1
    sig_rows = [
        ("Chief Officer:", "Date:", "Time:", 1, 4, 7),
        ("Barge Rep:", "Date:", "Time:", 1, 4, 7),
    ]
    for label, date_lbl, time_lbl, lc, dc, tc in sig_rows:
        ws.row_dimensions[row].height = _ROW_SIG
        for c in range(1, _REPORT_COLS + 1):
            ws.cell(row, c).fill = _FILL_SIG_GREY
        _set_cell(ws, row, lc, label, font=_FONT_LABEL_BOLD, fill=_FILL_SIG_GREY, alignment=_ALIGN_LEFT_PLAIN)
        _set_cell(
            ws,
            row,
            lc + 1,
            "________________",
            font=_FONT_DATA,
            fill=_FILL_SIG_GREY,
            alignment=_ALIGN_LEFT_PLAIN,
            border=Border(bottom=_SIDE_THIN),
        )
        _set_cell(ws, row, dc, date_lbl, font=_FONT_LABEL_BOLD, fill=_FILL_SIG_GREY, alignment=_ALIGN_LEFT_PLAIN)
        _set_cell(
            ws,
            row,
            dc + 1,
            "________",
            font=_FONT_DATA,
            fill=_FILL_SIG_GREY,
            alignment=_ALIGN_LEFT_PLAIN,
            border=Border(bottom=_SIDE_THIN),
        )
        _set_cell(ws, row, tc, time_lbl, font=_FONT_LABEL_BOLD, fill=_FILL_SIG_GREY, alignment=_ALIGN_LEFT_PLAIN)
        _set_cell(
            ws,
            row,
            tc + 1,
            "________",
            font=_FONT_DATA,
            fill=_FILL_SIG_GREY,
            alignment=_ALIGN_LEFT_PLAIN,
            border=Border(bottom=_SIDE_THIN),
        )
        row += 1
    return row


def _write_sound_ullage_sheet(ws, report_rows, info, vessel, plan_by_tank: dict) -> int:
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws)

    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else "—"
    imo = vessel.imo_number if vessel and vessel.imo_number else "—"
    port = info.port or "—"
    display_date = _fmt_display_date(info)

    _merge_row(
        ws,
        1,
        1,
        _REPORT_COLS,
        "SOUND / ULLAGE REPORT",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_TITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_TITLE,
    )
    _merge_row(
        ws,
        2,
        1,
        _REPORT_COLS,
        f"Vessel: {vessel_name}  |  IMO: {imo}  |  Port: {port}  |  Date: {display_date}",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_SUBTITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
    )
    ws.freeze_panes = "A3"

    row = 3
    if not report_rows:
        ws.cell(row, 1, "No monitoring data.")
        _apply_outer_border(ws, row, _REPORT_COLS)
        return row

    by_grade: dict[str, list] = {}
    for item in report_rows:
        by_grade.setdefault(item.grade, []).append(item)

    for grade, tanks in by_grade.items():
        _merge_row(
            ws,
            row,
            1,
            _REPORT_COLS,
            _trim_note(tanks[0].start.trim, tanks[0].end.trim),
            fill=_FILL_TRIM_NOTE,
            font=_FONT_NOTE,
            alignment=Alignment(wrap_text=True, vertical="top"),
        )
        for c in range(1, _REPORT_COLS + 1):
            ws.cell(row, c).fill = _FILL_TRIM_NOTE
            ws.cell(row, c).border = _BORDER_THIN
        ws.row_dimensions[row].height = 36
        row += 1

        trim_suffix = ""
        if tanks[0].start.trim is not None:
            trim_suffix = f"  ·  Trim {tanks[0].start.trim:g} m"
        start_title = f"{grade}  |  START — {tanks[0].start.time or '—'}{trim_suffix}"
        row = _write_sound_reading_section(ws, row, start_title, tanks, phase="start")

        end_trim = ""
        if tanks[0].end.trim is not None:
            end_trim = f"  ·  Trim {tanks[0].end.trim:g} m"
        end_title = f"{grade}  |  END — {tanks[0].end.time or '—'}{end_trim}"
        row = _write_sound_reading_section(ws, row, end_title, tanks, phase="end")

        row = _write_received_quantities_block(ws, row, tanks, plan_by_tank)

    row = _write_signature_block_sound(ws, row)
    _apply_outer_border(ws, row - 1, _REPORT_COLS, first_row=1)
    return row


def _fmt_survey_datetime(info, snap_time: str) -> str:
    if info.date_start and snap_time:
        try:
            parts = snap_time.strip().split(":")
            hh, mm = int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
            dt = datetime.combine(info.date_start, time(hh, mm))
            return dt.strftime("%-m-%-d-%Y %H:%M")
        except (ValueError, IndexError):
            pass
    if info.date_start:
        return info.date_start.strftime("%-m-%-d-%Y")
    return snap_time or "—"


def _gsv_m3(volume_m3: float | None, vcf: float | None) -> float | None:
    if volume_m3 is None or vcf is None:
        return None
    return round(volume_m3 * vcf, 2)


def _sum_field(snaps, attr: str) -> float | None:
    vals = [getattr(s, attr) for s in snaps if getattr(s, attr) is not None]
    return round(sum(vals), 2) if vals else None


def _write_survey_tank_table(
    ws,
    row: int,
    title: str,
    timestamp: str,
    tanks,
    *,
    phase: str,
    compact_header: bool = False,
) -> int:
    snap_attr = "start" if phase == "start" else "end"
    _merge_row(
        ws,
        row,
        1,
        8,
        title,
        fill=_FILL_SLATE,
        font=_FONT_WHITE_BOLD,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    _set_cell(
        ws,
        row,
        9,
        timestamp,
        fill=_FILL_SLATE,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_RIGHT,
        border=_BORDER_MEDIUM_BOTTOM,
    )
    ws.row_dimensions[row].height = _ROW_DATA
    row += 1
    headers = [
        "Tank",
        "Snd/Ull (cm)",
        "Mode",
        "Temp (°C)",
        "GOV (m³)",
        "Density @15°C (kg/m³)",
        "VCF (54B)",
        "GSV (m³)",
        "MTons",
    ]
    header_font = _FONT_HEADER_COMPACT if compact_header else None
    _style_col_header_row(ws, row, 1, _REPORT_COLS, headers, header_font=header_font)
    row += 1

    snaps = [getattr(t, snap_attr) for t in tanks]
    for idx, tank in enumerate(tanks):
        snap = getattr(tank, snap_attr)
        gsv = _gsv_m3(snap.volume_m3, snap.vcf)
        _style_data_row(ws, row, 1, _REPORT_COLS, even=idx % 2 == 1)
        ws.cell(row, 1, tank.tank_id)
        _set_cell(ws, row, 2, _snd_cell_value(snap.snd_cm), number_format=_FMT_INT)
        ws.cell(row, 3, snap.mode or "")
        _set_cell(ws, row, 4, _round2(snap.temp_c), number_format=_FMT_2DP)
        _set_cell(ws, row, 5, _round2(snap.volume_m3), number_format=_FMT_2DP)
        _set_cell(ws, row, 6, _round2(snap.density), number_format=_FMT_2DP)
        _set_cell(ws, row, 7, _round6(snap.vcf), number_format=_FMT_VCF)
        _set_cell(ws, row, 8, gsv, number_format=_FMT_2DP)
        _set_cell(ws, row, 9, _round2(snap.mass_mt), number_format=_FMT_2DP)
        ws.cell(row, 1).alignment = _ALIGN_LEFT_PLAIN
        ws.cell(row, 3).alignment = _ALIGN_CENTER_PLAIN
        for c in (2, 4, 5, 6, 7, 8, 9):
            ws.cell(row, c).alignment = _ALIGN_CENTER_PLAIN
        row += 1

    gov_total = _sum_field(snaps, "volume_m3")
    gsv_vals = [_gsv_m3(s.volume_m3, s.vcf) for s in snaps]
    gsv_total = (
        round(sum(v for v in gsv_vals if v is not None), 2)
        if any(v is not None for v in gsv_vals)
        else None
    )
    mt_total = _sum_field(snaps, "mass_mt")
    _fill_total_row(
        ws,
        row,
        _REPORT_COLS,
        values={
            5: (gov_total, _FMT_2DP),
            8: (gsv_total, _FMT_2DP),
            9: (mt_total, _FMT_2DP),
        },
    )
    return row + 2


def _write_survey_summary_table(ws, row: int, tanks) -> tuple[int, float | None]:
    """Arrival / departure / received rows — shortage handled separately."""
    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        "Summary of bunkers consumed / received",
        fill=_FILL_SECTION,
        font=_FONT_NAVY_BOLD,
    )
    row += 1
    headers = ["Description", "", "GOV (m³)", "GSV (m³)", "MTons"]
    _style_col_header_row(ws, row, 1, 5, headers)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
    row += 1

    start_snaps = [t.start for t in tanks]
    end_snaps = [t.end for t in tanks]

    def totals(snaps):
        gov = _sum_field(snaps, "volume_m3")
        gsv_vals = [_gsv_m3(s.volume_m3, s.vcf) for s in snaps]
        gsv = (
            round(sum(v for v in gsv_vals if v is not None), 2)
            if any(v is not None for v in gsv_vals)
            else None
        )
        mt = _sum_field(snaps, "mass_mt")
        return gov, gsv, mt

    arr_gov, arr_gsv, arr_mt = totals(start_snaps)
    dep_gov, dep_gsv, dep_mt = totals(end_snaps)

    def diff(a, b):
        if a is None or b is None:
            return None
        return round(b - a, 2)

    received_mt = diff(arr_mt, dep_mt)
    summary_rows = [
        ("Upon arrival / prior to bunkering", arr_gov, arr_gsv, arr_mt),
        ("Prior departure / after bunkering", dep_gov, dep_gsv, dep_mt),
        ("Received (soundings)", diff(arr_gov, dep_gov), diff(arr_gsv, dep_gsv), received_mt),
    ]
    for idx, (label, gov, gsv, mt) in enumerate(summary_rows):
        even = idx % 2 == 1
        _style_data_row(ws, row, 1, 5, even=even)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
        _set_cell(ws, row, 1, label, alignment=_ALIGN_LEFT_PLAIN)
        _set_cell(ws, row, 3, gov, number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, row, 4, gsv, number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        _set_cell(ws, row, 5, mt, number_format=_FMT_2DP, alignment=_ALIGN_CENTER_PLAIN)
        row += 1
    return row + 1, received_mt


def _write_quantity_summary_box(
    ws,
    row: int,
    *,
    ordered_mt: float | None,
    received_mt: float | None,
) -> int:
    shortage_mt = None
    shortage_pct = None
    if ordered_mt is not None and received_mt is not None:
        shortage_mt = round(ordered_mt - received_mt, 2)
        shortage_pct = round(shortage_mt / ordered_mt, 4) if ordered_mt else None
    alert = shortage_pct is not None and shortage_pct > 0.01
    summary_cols = 4

    outer = Border(
        left=_SIDE_MEDIUM,
        right=_SIDE_MEDIUM,
        top=_SIDE_MEDIUM,
        bottom=_SIDE_MEDIUM,
    )
    _merge_row(
        ws,
        row,
        1,
        summary_cols,
        "QUANTITY SUMMARY",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_BOLD,
        alignment=_ALIGN_CENTER,
        border=outer,
    )
    row += 1
    rows_data = [
        ("Ordered (MT)", ordered_mt, False),
        ("Received (MT)", received_mt, False),
        ("Shortage (MT)", shortage_mt, True),
        ("Shortage % of Order", shortage_pct, True),
    ]
    for label, val, is_shortage in rows_data:
        fill = _FILL_ALERT_RED if is_shortage and alert else _FILL_WHITE
        font = _FONT_WHITE_BOLD if is_shortage and alert else _FONT_DATA
        fmt = _FMT_PCT if "Shortage %" in label or label.endswith("(%)") else _FMT_2DP
        for c in range(1, summary_cols + 1):
            ws.cell(row, c).border = outer
            ws.cell(row, c).fill = fill
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
        ws.merge_cells(start_row=row, start_column=3, end_row=row, end_column=4)
        _set_cell(ws, row, 1, label, font=_FONT_LABEL_BOLD if not is_shortage else font, fill=fill)
        _set_cell(
            ws,
            row,
            3,
            val,
            number_format=fmt if val is not None else None,
            fill=fill,
            font=font,
            alignment=_ALIGN_RIGHT,
        )
        row += 1
    return row + 1


def _write_remarks_block(ws, row: int) -> int:
    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        "REMARKS / PROTEST",
        fill=_FILL_SECTION,
        font=_FONT_NAVY_BOLD,
        alignment=_ALIGN_CENTER,
    )
    row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)
    _set_cell(ws, row, 1, "Remarks:", font=_FONT_LABEL_BOLD, fill=_FILL_REMARKS, border=_BORDER_THIN)
    ws.merge_cells(start_row=row, start_column=3, end_row=row + 1, end_column=_REPORT_COLS)
    _set_cell(
        ws,
        row,
        3,
        "(Enter any noted discrepancies or protests)",
        font=_FONT_PLACEHOLDER,
        fill=_FILL_REMARKS,
        alignment=Alignment(wrap_text=True, vertical="top"),
        border=_BORDER_THIN,
    )
    ws.row_dimensions[row].height = _ROW_SIG
    ws.row_dimensions[row + 1].height = _ROW_SIG
    for c in range(1, 3):
        ws.cell(row + 1, c).fill = _FILL_REMARKS
        ws.cell(row + 1, c).border = _BORDER_THIN
    return row + 3


def _write_survey_signature_block(ws, row: int, info, vessel) -> int:
    master = vessel.master_oow if vessel and vessel.master_oow else ""
    surveyor = (info.surveyor or "").strip()

    _merge_row(
        ws,
        row,
        1,
        _REPORT_COLS,
        "SIGNATURES",
        fill=_FILL_SIG_GREY,
        font=_FONT_LABEL_BOLD,
        alignment=_ALIGN_CENTER,
    )
    row += 1
    _merge_row(
        ws,
        row,
        1,
        4,
        "Master / Chief Officer",
        fill=_FILL_SIG_GREY,
        font=_FONT_LABEL_BOLD,
    )
    _merge_row(
        ws,
        row,
        6,
        _REPORT_COLS,
        "Independent Surveyor",
        fill=_FILL_SIG_GREY,
        font=_FONT_LABEL_BOLD,
    )
    row += 1

    surveyor_display = surveyor if surveyor else "⚠ REQUIRED"
    surveyor_required = not surveyor
    for left_label, left_val, right_label, right_val, right_req in [
        ("Name:", master, "Name:", surveyor_display, surveyor_required),
        ("Signature:", "________________", "Signature:", "________________", False),
        ("Date:", "________________", "Date:", "________________", False),
        ("Time:", "________________", "Time:", "________________", False),
    ]:
        ws.row_dimensions[row].height = _ROW_SIG
        for c in range(1, _REPORT_COLS + 1):
            ws.cell(row, c).fill = _FILL_SIG_GREY
        _set_cell(ws, row, 1, left_label, font=_FONT_LABEL_BOLD, fill=_FILL_SIG_GREY, alignment=_ALIGN_LEFT_PLAIN)
        _set_cell(
            ws,
            row,
            3,
            left_val,
            font=_FONT_DATA,
            fill=_FILL_SIG_GREY,
            alignment=_ALIGN_LEFT_PLAIN,
            border=Border(bottom=_SIDE_THIN) if "___" in left_val else None,
        )
        _set_cell(ws, row, 6, right_label, font=_FONT_LABEL_BOLD, fill=_FILL_SIG_GREY, alignment=_ALIGN_LEFT_PLAIN)
        if right_req:
            _set_cell(
                ws,
                row,
                8,
                right_val,
                font=_FONT_WHITE_BOLD,
                fill=_FILL_ALERT_RED,
                alignment=_ALIGN_LEFT_PLAIN,
            )
        else:
            _set_cell(
                ws,
                row,
                8,
                right_val,
                font=_FONT_DATA,
                fill=_FILL_SIG_GREY,
                alignment=_ALIGN_LEFT_PLAIN,
                border=Border(bottom=_SIDE_THIN) if "___" in right_val else None,
            )
        row += 1
    return row


def _ordered_mt_for_grade(info, grade: str) -> float | None:
    if "HFO" in grade:
        return info.hfo_ordered_mt if info.hfo_ordered_mt else None
    if "MGO" in grade or "MDO" in grade:
        return info.mgo_ordered_mt if info.mgo_ordered_mt else None
    return None


def _write_bunker_survey_sheet(ws, report_rows, info, vessel) -> int:
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws)

    vessel_name = vessel.vessel_name if vessel and vessel.vessel_name else "—"
    imo = vessel.imo_number if vessel and vessel.imo_number else "—"
    port = info.port or "—"
    supplier = info.supplier or "—"
    bdn = info.bdn_number or "—"
    surveyor = (info.surveyor or "").strip()
    grade_label = report_rows[0].grade if report_rows else "—"
    ordered_mt = _ordered_mt_for_grade(info, grade_label) if report_rows else None

    _merge_row(
        ws,
        1,
        1,
        _REPORT_COLS,
        "BUNKER SURVEY REPORT",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_BOLD_18,
        alignment=_ALIGN_CENTER,
        height=_ROW_TITLE,
    )

    _merge_row(
        ws,
        2,
        1,
        _REPORT_COLS,
        f"BDN: {bdn}  |  Supplier: {supplier}  |  Grade: {grade_label}",
        fill=_FILL_NAVY_MID,
        font=_FONT_WHITE_SUBTITLE,
        alignment=_ALIGN_CENTER,
        height=_ROW_SUBTITLE,
    )

    row = 3
    for r in range(3, 6):
        for c in range(1, _REPORT_COLS + 1):
            ws.cell(r, c).fill = _FILL_INFO_BLUE
            ws.cell(r, c).border = _BORDER_THIN

    left_pairs = [
        ("Vessel:", vessel_name),
        ("IMO:", imo),
        ("Ordered (MT):", _round2(ordered_mt) if ordered_mt is not None else "—"),
    ]
    right_pairs = [
        ("Surveyor:", surveyor if surveyor else "⚠ REQUIRED"),
        ("Port:", port),
        ("Supplier:", supplier),
    ]
    for i, (lbl, val) in enumerate(left_pairs):
        r = row + i
        _set_cell(ws, r, 1, lbl, font=_FONT_LABEL_BOLD, fill=_FILL_INFO_BLUE, alignment=_ALIGN_RIGHT_PLAIN)
        if lbl == "Ordered (MT):" and ordered_mt is not None:
            _set_cell(
                ws,
                r,
                2,
                val,
                font=_FONT_DATA,
                fill=_FILL_INFO_BLUE,
                number_format=_FMT_2DP,
                alignment=_ALIGN_LEFT_PLAIN,
            )
        else:
            _set_cell(ws, r, 2, val, font=_FONT_DATA, fill=_FILL_INFO_BLUE, alignment=_ALIGN_LEFT_PLAIN)
    for i, (lbl, val) in enumerate(right_pairs):
        r = row + i
        _set_cell(ws, r, 6, lbl, font=_FONT_LABEL_BOLD, fill=_FILL_INFO_BLUE, alignment=_ALIGN_RIGHT_PLAIN)
        if lbl == "Surveyor:" and not surveyor:
            _set_cell(ws, r, 7, val, font=_FONT_WHITE_BOLD, fill=_FILL_ALERT_RED, alignment=_ALIGN_LEFT_PLAIN)
        else:
            _set_cell(ws, r, 7, val, font=_FONT_DATA, fill=_FILL_INFO_BLUE, alignment=_ALIGN_LEFT_PLAIN)

    row = 6

    if not report_rows:
        ws.cell(row, 1, "No monitoring / sounding data.")
        _apply_outer_border(ws, row, _REPORT_COLS)
        return row

    by_grade: dict[str, list] = {}
    for item in report_rows:
        by_grade.setdefault(item.grade, []).append(item)

    last_received_mt: float | None = None
    last_ordered: float | None = ordered_mt

    for grade, tanks in by_grade.items():
        last_ordered = _ordered_mt_for_grade(info, grade) or last_ordered

        trim_start = tanks[0].start.trim
        trim_end = tanks[0].end.trim
        if trim_start is not None or trim_end is not None:
            parts = []
            if trim_start is not None:
                parts.append(f"Trim @ start {trim_start:g} m")
            if trim_end is not None:
                parts.append(f"Trim @ end {trim_end:g} m")
            _merge_row(
                ws,
                row,
                1,
                _REPORT_COLS,
                "  ·  ".join(parts),
                fill=_FILL_TRIM_NOTE,
                font=_FONT_NOTE,
            )
            for c in range(1, _REPORT_COLS + 1):
                ws.cell(row, c).fill = _FILL_TRIM_NOTE
                ws.cell(row, c).border = _BORDER_THIN
            row += 1

        start_ts = _fmt_survey_datetime(info, tanks[0].start.time)
        end_ts = _fmt_survey_datetime(info, tanks[0].end.time)
        row = _write_survey_tank_table(
            ws,
            row,
            "Bunkers on arrival / prior to bunkering",
            start_ts,
            tanks,
            phase="start",
        )
        row = _write_survey_tank_table(
            ws,
            row,
            "Bunkers prior departure / after bunkering",
            end_ts,
            tanks,
            phase="end",
            compact_header=True,
        )
        row, received_mt = _write_survey_summary_table(ws, row, tanks)
        last_received_mt = received_mt
        row += 1

    row = _write_quantity_summary_box(
        ws,
        row,
        ordered_mt=last_ordered,
        received_mt=last_received_mt,
    )
    row = _write_remarks_block(ws, row)
    row = _write_survey_signature_block(ws, row, info, vessel)
    _apply_outer_border(ws, row - 1, _REPORT_COLS, first_row=1)
    return row


def _apply_print_layout(
    ws,
    *,
    vessel_name: str,
    sheet_title: str,
    export_date: str,
    last_row: int,
    last_col: int,
    landscape: bool = True,
    header_left: str | None = None,
    footer_center: str | None = None,
    fit_one_page: bool = False,
) -> None:
    _prepend_left_gutter(ws)
    last_col += _LEFT_GUTTER_COLS
    ws.print_area = f"A1:{get_column_letter(last_col)}{last_row}"
    ws.print_options.gridLines = False
    left = header_left or vessel_name or ""
    ws.oddHeader.left.text = left
    ws.oddHeader.center.text = sheet_title
    ws.oddHeader.right.text = export_date
    ws.evenHeader.left.text = left
    ws.evenHeader.center.text = sheet_title
    ws.evenHeader.right.text = export_date
    footer = footer_center or "Page &P of &N"
    ws.oddFooter.center.text = footer
    ws.evenFooter.center.text = footer
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    if landscape:
        ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
    else:
        ws.page_setup.orientation = ws.ORIENTATION_PORTRAIT
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1 if fit_one_page else 0


def _add_bunker_info_validation(ws, hfo_row: int, mgo_row: int) -> None:
    dv = DataValidation(
        type="decimal",
        operator="between",
        formula1=800,
        formula2=1010,
        allow_blank=True,
    )
    dv.error = "Density @15°C must be between 800 and 1010 kg/m³."
    dv.errorTitle = "Invalid density"
    dv.errorStyle = "stop"
    ws.add_data_validation(dv)
    dv.add(_cell_ref(2, hfo_row))
    dv.add(_cell_ref(2, mgo_row))


def _add_bunker_plan_validation(ws, first_data_row: int, last_data_row: int) -> None:
    if last_data_row < first_data_row:
        return
    dv_obq = DataValidation(
        type="decimal",
        operator="greaterThanOrEqual",
        formula1=0,
        allow_blank=True,
    )
    dv_obq.error = "OBQ must be zero or greater."
    dv_obq.errorTitle = "Invalid OBQ"
    dv_obq.errorStyle = "stop"
    ws.add_data_validation(dv_obq)
    dv_obq.add(f"{get_column_letter(_data_col(5))}{first_data_row}:{get_column_letter(_data_col(5))}{last_data_row}")

    dv_fill = DataValidation(
        type="decimal",
        operator="between",
        formula1=0.5,
        formula2=1.0,
        allow_blank=True,
    )
    dv_fill.error = "Fill% must be between 50% and 100% (0.5–1.0)."
    dv_fill.errorTitle = "Invalid Fill%"
    dv_fill.errorStyle = "stop"
    ws.add_data_validation(dv_fill)
    dv_fill.add(f"{get_column_letter(_data_col(3))}{first_data_row}:{get_column_letter(_data_col(3))}{last_data_row}")


def _write_changelog_sheet(ws) -> None:
    ws.sheet_view.showGridLines = False
    _set_report_col_widths(ws, _CHANGELOG_WIDTHS)

    _merge_row(
        ws,
        1,
        1,
        4,
        "CHANGELOG",
        fill=_FILL_NAVY,
        font=_FONT_WHITE_TITLE_14,
        alignment=_ALIGN_CENTER,
        height=_ROW_TITLE,
    )
    headers = ["Version", "Date", "Modified By", "Description"]
    _style_col_header_row(ws, 2, 1, 4, headers)
    ws.row_dimensions[2].height = _ROW_DATA

    today = date.today().strftime("%Y-%m-%d")
    entries = [
        (
            EXPORT_VERSION,
            today,
            "",
            "Narrow left gutter column on every sheet for print margin (v1.9)",
        ),
        (
            "v1.8",
            today,
            "",
            "Minor: Bunker Info title border fix, TOTAL label capitalisation in Bunker Survey (v1.8)",
        ),
        (
            "v1.7",
            today,
            "",
            "True final: full-width TOTAL rows, alignment fixes, Bunker Info border (v1.7)",
        ),
        (
            "v1.6",
            today,
            "",
            "Final polish: alignment, full-width TOTAL rows, shortage layout, tolerance update (v1.6)",
        ),
        (
            "v1.5",
            today,
            "",
            "Layout fixes: remove redundant columns, widen blocks, full-width fills and borders (v1.5)",
        ),
        (
            "v1.4",
            today,
            "",
            "Summary/Info/Plan styling applied; layout fixes across all sheets (v1.4)",
        ),
        (
            "v1.3",
            today,
            "",
            "Report styling fixes: borders, number formats, layout, bunkered MT correction (v1.3)",
        ),
        (
            "v1.2",
            today,
            "",
            "Report sheet redesign, quantity summaries, and validation (v1.2)",
        ),
    ]
    for i, (ver, dt, who, desc) in enumerate(entries, 3):
        even = (i - 3) % 2 == 1
        _style_data_row(ws, i, 1, 4, even=even)
        ws.cell(i, 1, ver).alignment = _ALIGN_CENTER_PLAIN
        ws.cell(i, 2, dt).alignment = _ALIGN_CENTER_PLAIN
        ws.cell(i, 3, who).alignment = _ALIGN_LEFT_PLAIN
        ws.cell(i, 4, desc).alignment = _ALIGN_LEFT_PLAIN

    last_row = 2 + len(entries)
    _apply_outer_border(ws, last_row, 4, first_row=1)
    _prepend_left_gutter(ws)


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
