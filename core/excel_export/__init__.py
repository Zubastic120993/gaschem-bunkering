"""Excel export package — public API matches the former excel_export module."""

from core.excel_export.styles import EXPORT_VERSION, _LEFT_GUTTER_WIDTH
from core.excel_export.workbook import export_operation_to_xlsx

__all__ = ["EXPORT_VERSION", "export_operation_to_xlsx", "_LEFT_GUTTER_WIDTH"]
