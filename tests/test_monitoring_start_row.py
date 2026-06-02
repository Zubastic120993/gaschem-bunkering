"""START row monitoring calculations without grade time."""

import pytest

from app.bunker_fuel import FuelGradesActive
from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.services import build_monitoring_state, recalc_reading, effective_monitoring_modes, effective_monitoring_temps, active_monitoring_slots
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots


def test_start_row_fo3c_calculates_without_vlsfo_time():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="START calc test", status="draft")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_density=940.0,
                hfo_ordered_mt=640.0,
                hfo_load_temp=40.0,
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
        val.volume_m3 = 3.86
        val.mode = ""
        session.flush()

        state = build_monitoring_state(session, op)
        tv = state["readings"][0]["tanks"][0]
        assert tv["vol_by_snd"] == pytest.approx(56.3, rel=0.01)
        assert tv["mass_by_snd"] == pytest.approx(51.914, rel=0.01)
        assert tv["mass_mt"] == pytest.approx(3.559, rel=0.01)
    finally:
        session.close()


def test_recalc_uses_effective_mode_when_stored_empty():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="mode test", status="draft")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_density=940.0,
                hfo_ordered_mt=640.0,
                hfo_load_temp=40.0,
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
        val.mode = ""
        session.flush()

        slots = active_monitoring_slots(op)
        fuel = FuelGradesActive(hfo=True, mgo=False)
        temps = effective_monitoring_temps([start], slots, fuel)
        modes = effective_monitoring_modes([start], slots, fuel)
        comp = recalc_reading(
            session,
            op,
            start,
            fuel_active=fuel,
            slots=slots,
            temps_effective=temps,
            modes_effective=modes,
        )
        assert comp[0].mode == "Sounding"
        assert comp[0].vol_by_snd == pytest.approx(56.3, rel=0.01)
    finally:
        session.close()
