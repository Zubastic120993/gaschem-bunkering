"""Monitoring mode display rules."""

from datetime import time

from app.bunker_fuel import FuelGradesActive
from app.services import (
    effective_monitoring_modes,
    effective_monitoring_temps,
    slot_time_filled,
)
from app.models import TankMonitoringSlot, TankReading, TankReadingValue


def _slot(idx: int, grade: str) -> TankMonitoringSlot:
    return TankMonitoringSlot(
        operation_id=1,
        slot_index=idx,
        tank_id=f"T{idx}",
        grade=grade,
    )


def _reading(no: int, vlsfo=None, lsmgo=None, values=None) -> TankReading:
    rd = TankReading(operation_id=1, reading_no=no, label=str(no))
    rd.values = values or []
    rd.vlsfo_time = vlsfo
    rd.lsmgo_time = lsmgo
    return rd


def test_mode_empty_when_hfo_time_missing():
    fuel = FuelGradesActive(hfo=True, mgo=False)
    slot = _slot(0, "HFO / VLSFO")
    val = TankReadingValue(id=10, reading_id=1, slot_index=0, mode="Sounding")
    rd = _reading(1, vlsfo=None, values=[val])
    assert not slot_time_filled(rd, slot, fuel)
    assert effective_monitoring_modes([rd], [slot], fuel)[10] == ""


def test_mode_inherits_from_row_above():
    fuel = FuelGradesActive(hfo=True, mgo=False)
    slot = _slot(0, "HFO / VLSFO")
    v1 = TankReadingValue(id=1, reading_id=1, slot_index=0, mode="Ullage")
    v2 = TankReadingValue(id=2, reading_id=2, slot_index=0, mode="")
    r1 = _reading(1, vlsfo=time(10, 0), values=[v1])
    r2 = _reading(2, vlsfo=time(11, 0), values=[v2])
    modes = effective_monitoring_modes([r1, r2], [slot], fuel)
    assert modes[1] == "Ullage"
    assert modes[2] == "Ullage"


def test_temp_empty_when_hfo_time_missing():
    fuel = FuelGradesActive(hfo=True, mgo=False)
    slot = _slot(0, "HFO / VLSFO")
    val = TankReadingValue(id=10, reading_id=1, slot_index=0, temp_c=41.0)
    rd = _reading(1, vlsfo=None, values=[val])
    assert effective_monitoring_temps([rd], [slot], fuel)[10] is None


def test_temp_inherits_from_row_above():
    fuel = FuelGradesActive(hfo=True, mgo=False)
    slot = _slot(0, "HFO / VLSFO")
    v1 = TankReadingValue(id=1, reading_id=1, slot_index=0, temp_c=41.0)
    v2 = TankReadingValue(id=2, reading_id=2, slot_index=0, temp_c=None)
    r1 = _reading(1, vlsfo=time(10, 0), values=[v1])
    r2 = _reading(2, vlsfo=time(11, 0), values=[v2])
    temps = effective_monitoring_temps([r1, r2], [slot], fuel)
    assert temps[1] == 41.0
    assert temps[2] == 41.0
