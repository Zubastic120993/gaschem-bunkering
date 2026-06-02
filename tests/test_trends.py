"""Tank filling trends chart data."""

from datetime import time

from app.bunker_fuel import FuelGradesActive
from core.trends import _apply_timeline_x, _eta_timeline_x, build_trends_data


def test_build_trends_data_per_grade():
    slots = [
        type("S", (), {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0})(),
        type("S", (), {"tank_id": "FO1P", "grade": "HFO / VLSFO", "slot_index": 1})(),
    ]
    plan = {
        "FO3C": type("P", (), {"planned_m3": 100.0, "obq_m3": 2.0})(),
        "FO1P": type("P", (), {"planned_m3": 80.0, "obq_m3": 1.0})(),
    }
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "lsmgo_time": None,
            "tanks": {
                0: {"volume_m3": 2.0, "vol_by_snd": 2.0},
                1: {"volume_m3": 1.0, "vol_by_snd": 1.0},
            },
        },
        {
            "reading_no": 2,
            "label": "2",
            "vlsfo_time": time(9, 0),
            "lsmgo_time": None,
            "tanks": {
                0: {"volume_m3": 12.0, "vol_by_snd": 11.0},
                1: {"volume_m3": 11.0, "vol_by_snd": 10.0},
            },
        },
    ]
    data = build_trends_data(
        slots=slots,
        readings=readings,
        plan_by_tank=plan,
        fuel_active=FuelGradesActive(hfo=True, mgo=False),
    )
    assert "by_volume" in data
    assert "by_soundings" in data
    g = data["by_volume"]["grades"][0]
    assert g["time_label"] == "VLSFO Time"
    by_tank = {t["tank_id"]: t for t in g["tanks"]}
    assert by_tank["FO3C"]["points"][0]["x"] == 8 * 60
    assert by_tank["FO3C"]["points"][1]["x"] == 9 * 60
    assert by_tank["FO3C"]["points"][1]["m3"] == 10.0
    assert by_tank["FO1P"]["color"] != by_tank["FO3C"]["color"]

    snd = {t["tank_id"]: t for t in data["by_soundings"]["grades"][0]["tanks"]}
    assert snd["FO3C"]["points"][1]["m3"] == 9.0


def test_build_speed_trends_over_time():
    slots = [
        {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0},
        {"tank_id": "FO1P", "grade": "HFO / VLSFO", "slot_index": 1},
    ]
    plan = {
        "FO3C": {"planned_m3": 100.0, "obq_m3": 2.0},
        "FO1P": {"planned_m3": 80.0, "obq_m3": 1.0},
    }
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "tanks": {
                0: {"volume_m3": 2.0},
                1: {"volume_m3": 1.0},
            },
        },
        {
            "reading_no": 2,
            "vlsfo_time": time(9, 0),
            "tanks": {
                0: {"volume_m3": 22.0},
                1: {"volume_m3": 16.0},
            },
        },
        {
            "reading_no": 3,
            "vlsfo_time": time(10, 0),
            "tanks": {
                0: {"volume_m3": 42.0},
                1: {"volume_m3": 31.0},
            },
        },
    ]
    data = build_trends_data(
        slots=slots,
        readings=readings,
        plan_by_tank=plan,
        fuel_active=FuelGradesActive(hfo=True, mgo=False),
    )
    speeds = data["by_volume"]["speeds"][0]["points"]
    assert len(speeds) == 3
    assert speeds[0]["avg_speed_m3h"] == 0.0
    assert speeds[0]["last_speed_m3h"] is None
    assert speeds[1]["avg_speed_m3h"] == 35.0
    assert speeds[1]["last_speed_m3h"] == 35.0
    assert speeds[2]["avg_speed_m3h"] == 35.0
    assert speeds[2]["last_speed_m3h"] == 35.0
    assert speeds[2]["x"] - speeds[1]["x"] == 60
    fill_x = data["by_volume"]["grades"][0]["tanks"][0]["points"][1]["x"]
    assert speeds[1]["x"] == fill_x


def test_build_trends_two_grades_separate_blocks():
    slots = [
        type("S", (), {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0})(),
        type("S", (), {"tank_id": "GO2C", "grade": "MGO / MDO", "slot_index": 1})(),
    ]
    plan = {
        "FO3C": type("P", (), {"planned_m3": 100.0, "obq_m3": 0.0})(),
        "GO2C": type("P", (), {"planned_m3": 50.0, "obq_m3": 0.0})(),
    }
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "lsmgo_time": time(8, 30),
            "tanks": {
                0: {"volume_m3": 0.0, "vol_by_snd": 0.0},
                1: {"volume_m3": 0.0, "vol_by_snd": 0.0},
            },
        },
        {
            "reading_no": 2,
            "vlsfo_time": time(9, 0),
            "lsmgo_time": time(10, 0),
            "tanks": {
                0: {"volume_m3": 20.0, "vol_by_snd": 19.0},
                1: {"volume_m3": 10.0, "vol_by_snd": 9.5},
            },
        },
    ]
    data = build_trends_data(
        slots=slots,
        readings=readings,
        plan_by_tank=plan,
        fuel_active=FuelGradesActive(hfo=True, mgo=True),
    )
    vol_grades = data["by_volume"]["grades"]
    assert len(vol_grades) == 2
    assert vol_grades[0]["grade"] == "HFO / VLSFO"
    assert vol_grades[0]["time_label"] == "VLSFO Time"
    assert vol_grades[1]["grade"] == "MGO / MDO"
    assert vol_grades[1]["time_label"] == "LSMGO Time"
    assert vol_grades[0]["tanks"][0]["tank_id"] == "FO3C"
    assert vol_grades[1]["tanks"][0]["tank_id"] == "GO2C"
    assert len(data["by_soundings"]["grades"]) == 2


def test_timeline_x_is_time_proportional():
    points = [
        {"minutes": 8 * 60, "time": "08:00"},
        {"minutes": 9 * 60, "time": "09:00"},
        {"minutes": 11 * 60, "time": "11:00"},
    ]
    _apply_timeline_x(points)
    assert points[1]["x"] - points[0]["x"] == 60
    assert points[2]["x"] - points[1]["x"] == 120


def test_eta_timeline_x_after_midnight():
    assert _eta_timeline_x("02:58", 23 * 60) == 2 * 60 + 58 + 24 * 60
    assert _eta_timeline_x("11:00", 9 * 60) == 11 * 60


def test_build_trends_extends_to_eta_by_volume():
    slots = [
        type("S", (), {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0})(),
    ]
    plan = {"FO3C": type("P", (), {"planned_m3": 100.0, "obq_m3": 0.0})()}
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "tanks": {0: {"volume_m3": 0.0, "vol_by_snd": 0.0}},
        },
        {
            "reading_no": 2,
            "vlsfo_time": time(9, 0),
            "tanks": {0: {"volume_m3": 10.0, "vol_by_snd": 9.0}},
        },
    ]

    class Row:
        tank_id = "FO3C"
        eta = "11:00"

    class VolTable:
        grade = "HFO / VLSFO"
        rows = [Row()]

    class SndRow:
        tank_id = "FO3C"
        eta = "11:30"

    class SndTable:
        grade = "HFO / VLSFO"
        rows = [SndRow()]

    class Summary:
        by_volume = [VolTable()]
        by_soundings = [SndTable()]

    data = build_trends_data(
        slots=slots,
        readings=readings,
        plan_by_tank=plan,
        fuel_active=FuelGradesActive(hfo=True, mgo=False),
        summary=Summary(),
    )
    vol_tank = data["by_volume"]["grades"][0]["tanks"][0]
    assert vol_tank["eta"] == "11:00"
    assert vol_tank["eta_x"] == 11 * 60
    assert vol_tank["target_m3"] == 100.0

    snd_tank = data["by_soundings"]["grades"][0]["tanks"][0]
    assert snd_tank["eta"] == "11:30"
    assert snd_tank["eta_x"] == 11 * 60 + 30
