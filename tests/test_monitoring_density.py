"""Monitoring density: START manual, row 2+ from Bunker Info when time set."""

from datetime import time

from app.bunker_fuel import FuelGradesActive
from app.services import effective_monitoring_density, slot_time_filled


class _Info:
    hfo_density = 965.9
    mgo_density = 850.0


class _Slot:
    grade = "HFO / VLSFO"
    slot_index = 0


class _Reading:
    reading_no = 2
    label = "09:00"
    vlsfo_time = time(9, 0)
    lsmgo_time = None


def test_row2_uses_bunker_density_when_time_set():
    den, show = effective_monitoring_density(
        _Reading(), _Slot(), FuelGradesActive(hfo=True, mgo=False), _Info(), 999.0
    )
    assert show is True
    assert den == 965.9


def test_row2_hidden_when_time_empty():
    rd = _Reading()
    rd.vlsfo_time = None
    den, show = effective_monitoring_density(
        rd, _Slot(), FuelGradesActive(hfo=True, mgo=False), _Info(), None
    )
    assert show is False
    assert den is None
    assert not slot_time_filled(rd, _Slot(), FuelGradesActive(hfo=True, mgo=False))


def test_start_uses_stored_density():
    rd = _Reading()
    rd.reading_no = 1
    rd.label = "START"
    rd.vlsfo_time = None  # START calculates before bunkering times are set
    den, show = effective_monitoring_density(
        rd, _Slot(), FuelGradesActive(hfo=True, mgo=False), _Info(), 940.0
    )
    assert show is True
    assert den == 940.0
