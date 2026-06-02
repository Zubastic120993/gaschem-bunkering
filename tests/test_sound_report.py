"""Sound / ullage report data."""

from datetime import time

import pytest

from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots
from core.sound_report import build_sound_ullage_report


def test_sound_ullage_report_start_and_end_from_soundings():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="snd report", status="active")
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
        start.vlsfo_time = time(8, 0)
        val.snd_cm = 100.0
        val.temp_c = 41.0
        val.density = 940.0
        val.volume_m3 = 3.86
        session.flush()

        end = next(r for r in op.readings if r.reading_no == 2)
        val2 = next(v for v in end.values if v.slot_index == 0)
        end.vlsfo_time = time(10, 0)
        val2.snd_cm = 120.0
        val2.temp_c = 41.0
        val2.density = 940.0
        val2.volume_m3 = 60.0
        session.commit()
        session.refresh(op)

        rows = build_sound_ullage_report(session, op)
        assert len(rows) == 1
        row = rows[0]
        assert row.tank_id == "FO3C"
        assert row.start.volume_m3 == pytest.approx(56.3, rel=0.01)
        assert row.start.mass_mt == pytest.approx(51.914, rel=0.01)
        assert row.start.vcf is not None
        assert row.end.volume_m3 is not None
        assert row.end.volume_m3 > row.start.volume_m3
        assert row.end.mass_mt > row.start.mass_mt
        assert row.end.snd_cm == 120.0
    finally:
        session.close()
