"""Bunker Plan OBQ sync to Monitoring START row."""

import pytest

from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation, TankMonitoringSlot
from app.tanks import ensure_monitoring_scaffold, sync_start_volumes_from_plan_obq


def test_sync_start_volumes_from_plan_obq():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="OBQ sync test", status="draft")
        session.add(op)
        session.flush()
        session.add(BunkerInfo(operation_id=op.id))
        session.add_all(
            [
                BunkerPlanRow(
                    operation_id=op.id,
                    sequence=1,
                    tank_id="FO3C",
                    grade="HFO / VLSFO",
                    included=True,
                    obq_m3=3.856,
                ),
                BunkerPlanRow(
                    operation_id=op.id,
                    sequence=2,
                    tank_id="FO1P",
                    grade="HFO / VLSFO",
                    included=True,
                    obq_m3=2.6,
                ),
            ]
        )
        ensure_monitoring_scaffold(session, op)
        session.add(
            TankMonitoringSlot(
                operation_id=op.id,
                slot_index=0,
                tank_id="FO3C",
                grade="HFO / VLSFO",
            )
        )
        session.add(
            TankMonitoringSlot(
                operation_id=op.id,
                slot_index=1,
                tank_id="FO1P",
                grade="HFO / VLSFO",
            )
        )
        session.flush()

        sync_start_volumes_from_plan_obq(session, op)
        session.commit()
        session.refresh(op)

        start = next(r for r in op.readings if r.reading_no == 1)
        by_slot = {v.slot_index: v for v in start.values}
        assert by_slot[0].volume_m3 == pytest.approx(3.856)
        assert by_slot[1].volume_m3 == pytest.approx(2.6)
    finally:
        session.close()


def test_sync_start_volumes_clears_when_obq_empty():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="OBQ clear test", status="draft")
        session.add(op)
        session.flush()
        session.add(BunkerInfo(operation_id=op.id))
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=1,
                tank_id="FO3C",
                grade="HFO / VLSFO",
                included=True,
                obq_m3=None,
            )
        )
        ensure_monitoring_scaffold(session, op)
        session.add(
            TankMonitoringSlot(
                operation_id=op.id,
                slot_index=0,
                tank_id="FO3C",
                grade="HFO / VLSFO",
            )
        )
        session.flush()

        start = next(r for r in op.readings if r.reading_no == 1)
        val = next(v for v in start.values if v.slot_index == 0)
        val.volume_m3 = 99.0
        session.flush()

        sync_start_volumes_from_plan_obq(session, op)
        session.commit()

        assert val.volume_m3 is None
    finally:
        session.close()
