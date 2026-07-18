"""Shared Excel cell/formatting helpers for export sheets."""

from __future__ import annotations

from datetime import date, datetime, time

from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from core.excel_export.styles import (
_EXPORT_VERSION,
    EXPORT_VERSION,
    _LEFT_GUTTER_WIDTH,
    _LEFT_GUTTER_COLS,
    _REPORT_COLS,
    _SOUND_DATA_COLS,
    _SUMMARY_COLS,
    _GRADE_SUMMARY_COLS,
    _SHORTAGE_COLS,
    _FMT_2DP,
    _FMT_PCT,
    _FMT_INT,
    _FMT_VCF,
    _ROW_TITLE,
    _ROW_SUBTITLE,
    _ROW_DATA,
    _ROW_SIG,
    _FILL_RED,
    _FILL_AMBER,
    _FILL_GREEN,
    _FILL_ALERT_RED,
    _FONT_RED_BOLD,
    _FONT_WHITE_BOLD,
    _FONT_WHITE_TITLE,
    _FONT_WHITE_SUBTITLE,
    _FONT_NAVY_BOLD,
    _FONT_DATA,
    _FONT_NOTE,
    _FONT_LABEL_BOLD,
    _FONT_PLACEHOLDER,
    _FONT_WHITE_BOLD_18,
    _FILL_NAVY,
    _FILL_NAVY_MID,
    _FILL_SECTION,
    _FILL_ALT_ROW,
    _FILL_WHITE,
    _FILL_TEAL,
    _FILL_SLATE,
    _FILL_INFO_BLUE,
    _FILL_SIG_GREY,
    _FILL_REMARKS,
    _FILL_TRIM_NOTE,
    _FONT_WHITE_TITLE_14,
    _FONT_ETA,
    _FONT_SECTION_9,
    _FONT_HEADER_COMPACT,
    _FILL_INPUT,
    _ALIGN_CENTER_PLAIN,
    _ALIGN_CENTER_ACROSS,
    _ALIGN_LEFT_PLAIN,
    _ALIGN_RIGHT_PLAIN,
    _SUMMARY_WIDTHS,
    _INFO_WIDTHS,
    _PLAN_WIDTHS,
    _CHANGELOG_WIDTHS,
    _PLAN_NOTE,
    _SHORTAGE_VOL_NOTE,
    _ALIGN_CENTER,
    _ALIGN_LEFT,
    _ALIGN_RIGHT,
    _SIDE_THIN,
    _SIDE_MEDIUM,
    _BORDER_THIN,
    _BORDER_MEDIUM_BOTTOM,
    _MIN_FILL_PCT,
    _MAX_FILL_PCT,
)

__all__ = [
    "_round2",
    "_round3",
    "_round_pct",
    "_round6",
    "_set_cell",
    "_merge_row",
    "_style_data_row",
    "_style_col_header_row",
    "_set_report_col_widths",
    "_prepend_left_gutter",
    "_shift_merged_columns_right",
    "_data_col",
    "_cell_ref",
    "_fmt_display_date",
    "_trim_note",
    "_obq_for_tank",
    "_snd_cell_value",
    "_bunkered_mt",
    "_master_cell",
    "_apply_outer_border",
    "_apply_rect_outer_border",
    "_remain_mt",
    "_bunkered_by_tank",
    "_pct_fill",
    "_vol_variance",
    "_variance_fill",
    "_plan_status",
    "_fmt_time_with_date",
    "_operation_times",
    "_style_summary_total_row",
    "_fill_total_row",
    "_align_sound_data_row",
    "_extend_row_fill",
    "_apply_info_sheet_border",
    "_stroke_sheet_border",
    "_fmt_survey_datetime",
    "_gsv_m3",
    "_sum_field",
    "_ordered_mt_for_grade",
]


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


def _ordered_mt_for_grade(info, grade: str) -> float | None:
    if "HFO" in grade:
        return info.hfo_ordered_mt if info.hfo_ordered_mt else None
    if "MGO" in grade or "MDO" in grade:
        return info.mgo_ordered_mt if info.mgo_ordered_mt else None
    return None

