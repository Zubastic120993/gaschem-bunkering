"""Excel export number formatting."""

from datetime import time

import openpyxl
import pytest

from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots
from app.export import export_operation_to_xlsx
from core.excel_export import _LEFT_GUTTER_WIDTH

_DATA_COL = 2  # column B — content starts after narrow gutter in A


def test_export_summary_number_formats():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="export fmt 2", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=640.0,
                hfo_density=940.0,
                hfo_load_temp=45.0,
            )
        )
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=1,
                tank_id="FO3C",
                grade="HFO / VLSFO",
                included=True,
                fill_pct=0.95,
                obq_m3=2.0,
            )
        )
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.flush()

        start = next(r for r in op.readings if r.reading_no == 1)
        val = next(v for v in start.values if v.slot_index == 0)
        start.vlsfo_time = time(8, 0)
        val.volume_m3 = 2.0
        val.temp_c = 41.0
        val.density = 940.0
        session.flush()

        reading = next(r for r in op.readings if r.reading_no == 2)
        val2 = next(v for v in reading.values if v.slot_index == 0)
        reading.vlsfo_time = time(10, 0)
        val2.volume_m3 = 50.0
        val2.temp_c = 41.0
        val2.density = 940.0
        session.commit()
        session.refresh(op)

        path = export_operation_to_xlsx(session, op)
        wb = openpyxl.load_workbook(path)
        ws = wb["Summary"]
        assert ws.column_dimensions["A"].width == _LEFT_GUTTER_WIDTH
        data_row = next(
            r
            for r in range(1, ws.max_row + 1)
            if ws.cell(r, _DATA_COL).value == "FO3C"
            and ws.cell(r - 1, _DATA_COL).value == "Tank"
        )
        assert ws.cell(data_row, _DATA_COL + 1).number_format == "0.00"
        assert ws.cell(data_row, _DATA_COL + 5).number_format == "0.00"
        assert ws.cell(data_row, _DATA_COL + 6).number_format == "0.00%"
        assert ws.cell(data_row, _DATA_COL + 1).value == round(
            ws.cell(data_row, _DATA_COL + 1).value, 2
        )
        assert ws.cell(data_row, _DATA_COL + 5).value == round(
            ws.cell(data_row, _DATA_COL + 5).value, 2
        )
        assert 0 < ws.cell(data_row, _DATA_COL + 6).value < 1
        wb.close()
    finally:
        session.close()


def test_export_bunker_plan_number_formats():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="export plan fmt", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=640.0,
                hfo_density=940.0,
                hfo_load_temp=45.0,
            )
        )
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=1,
                tank_id="FO3C",
                grade="HFO / VLSFO",
                included=True,
                fill_pct=0.95,
                obq_m3=2.0,
            )
        )
        session.commit()
        session.refresh(op)

        path = export_operation_to_xlsx(session, op)
        wb = openpyxl.load_workbook(path)
        ws = wb["Bunker Plan"]
        assert ws.column_dimensions["A"].width == _LEFT_GUTTER_WIDTH
        data_row = 4
        assert ws.cell(data_row, _DATA_COL + 2).number_format == "0.00%"
        assert ws.cell(data_row, _DATA_COL + 2).value == 0.95
        assert ws.cell(data_row, _DATA_COL + 5).number_format == "0.00"
        assert ws.cell(data_row, _DATA_COL + 6).number_format == "0.00"
        if ws.cell(data_row, _DATA_COL + 5).value is not None:
            assert ws.cell(data_row, _DATA_COL + 5).value == round(
                ws.cell(data_row, _DATA_COL + 5).value, 2
            )
        if ws.cell(data_row, _DATA_COL + 6).value is not None:
            assert ws.cell(data_row, _DATA_COL + 6).value == round(
                ws.cell(data_row, _DATA_COL + 6).value, 2
            )
        wb.close()
    finally:
        session.close()


def test_export_includes_sound_ullage_report_sheet():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="export snd sheet", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=640.0,
                hfo_density=940.0,
                hfo_load_temp=45.0,
            )
        )
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=1,
                tank_id="FO3C",
                grade="HFO / VLSFO",
                included=True,
                fill_pct=0.95,
            )
        )
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.flush()

        start = next(r for r in op.readings if r.reading_no == 1)
        val = next(v for v in start.values if v.slot_index == 0)
        val.snd_cm = 100.0
        val.temp_c = 41.0
        val.density = 940.0
        session.commit()
        session.refresh(op)

        path = export_operation_to_xlsx(session, op)
        wb = openpyxl.load_workbook(path)
        assert "Sound Ullage Report" in wb.sheetnames
        ws = wb["Sound Ullage Report"]
        assert ws.column_dimensions["A"].width == _LEFT_GUTTER_WIDTH
        assert ws.cell(1, _DATA_COL).value == "SOUND / ULLAGE REPORT"
        tank_row = next(
            r
            for r in range(1, ws.max_row + 1)
            if ws.cell(r, _DATA_COL).value == "FO3C"
        )
        start_vol = ws.cell(tank_row, _DATA_COL + 3).value
        assert start_vol == pytest.approx(56.3, rel=0.01)
        wb.close()
    finally:
        session.close()


def test_export_includes_bunker_survey_sheet():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="export survey", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=640.0,
                hfo_density=940.0,
                hfo_load_temp=45.0,
                port="Singapore",
                surveyor="Test Surveyor",
            )
        )
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=1,
                tank_id="FO3C",
                grade="HFO / VLSFO",
                included=True,
                fill_pct=0.95,
            )
        )
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.flush()

        start = next(r for r in op.readings if r.reading_no == 1)
        val = next(v for v in start.values if v.slot_index == 0)
        start.vlsfo_time = time(6, 30)
        val.snd_cm = 100.0
        val.temp_c = 41.0
        val.density = 940.0
        session.commit()
        session.refresh(op)

        path = export_operation_to_xlsx(session, op)
        wb = openpyxl.load_workbook(path)
        assert "Bunker Survey" in wb.sheetnames
        ws = wb["Bunker Survey"]
        assert ws.column_dimensions["A"].width == _LEFT_GUTTER_WIDTH
        assert ws.cell(1, _DATA_COL).value == "BUNKER SURVEY REPORT"
        assert any(
            ws.cell(r, _DATA_COL).value
            and "prior to bunkering" in str(ws.cell(r, _DATA_COL).value)
            for r in range(1, ws.max_row + 1)
        )
        assert any(
            ws.cell(r, _DATA_COL).value
            and "after bunkering" in str(ws.cell(r, _DATA_COL).value)
            for r in range(1, ws.max_row + 1)
        )
        assert any(
            ws.cell(r, _DATA_COL).value == "Received (soundings)"
            for r in range(1, ws.max_row + 1)
        )
        wb.close()
    finally:
        session.close()
