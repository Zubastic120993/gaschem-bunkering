"""Excel export styles, fills, fonts, and layout constants."""

from __future__ import annotations

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

__all__ = [
    "_EXPORT_VERSION",
    "EXPORT_VERSION",
    "_LEFT_GUTTER_WIDTH",
    "_LEFT_GUTTER_COLS",
    "_REPORT_COLS",
    "_SOUND_DATA_COLS",
    "_SUMMARY_COLS",
    "_GRADE_SUMMARY_COLS",
    "_SHORTAGE_COLS",
    "_FMT_2DP",
    "_FMT_PCT",
    "_FMT_INT",
    "_FMT_VCF",
    "_ROW_TITLE",
    "_ROW_SUBTITLE",
    "_ROW_DATA",
    "_ROW_SIG",
    "_FILL_RED",
    "_FILL_AMBER",
    "_FILL_GREEN",
    "_FILL_ALERT_RED",
    "_FONT_RED_BOLD",
    "_FONT_WHITE_BOLD",
    "_FONT_WHITE_TITLE",
    "_FONT_WHITE_SUBTITLE",
    "_FONT_NAVY_BOLD",
    "_FONT_DATA",
    "_FONT_NOTE",
    "_FONT_LABEL_BOLD",
    "_FONT_PLACEHOLDER",
    "_FONT_WHITE_BOLD_18",
    "_FILL_NAVY",
    "_FILL_NAVY_MID",
    "_FILL_SECTION",
    "_FILL_ALT_ROW",
    "_FILL_WHITE",
    "_FILL_TEAL",
    "_FILL_SLATE",
    "_FILL_INFO_BLUE",
    "_FILL_SIG_GREY",
    "_FILL_REMARKS",
    "_FILL_TRIM_NOTE",
    "_FONT_WHITE_TITLE_14",
    "_FONT_ETA",
    "_FONT_SECTION_9",
    "_FONT_HEADER_COMPACT",
    "_FILL_INPUT",
    "_ALIGN_CENTER_PLAIN",
    "_ALIGN_CENTER_ACROSS",
    "_ALIGN_LEFT_PLAIN",
    "_ALIGN_RIGHT_PLAIN",
    "_SUMMARY_WIDTHS",
    "_INFO_WIDTHS",
    "_PLAN_WIDTHS",
    "_CHANGELOG_WIDTHS",
    "_PLAN_NOTE",
    "_SHORTAGE_VOL_NOTE",
    "_ALIGN_CENTER",
    "_ALIGN_LEFT",
    "_ALIGN_RIGHT",
    "_SIDE_THIN",
    "_SIDE_MEDIUM",
    "_BORDER_THIN",
    "_BORDER_MEDIUM_BOTTOM",
    "_MIN_FILL_PCT",
    "_MAX_FILL_PCT",
]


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
