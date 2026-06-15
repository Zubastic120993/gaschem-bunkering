"""Summary dashboard — three tables like Excel."""

from datetime import time

from core.summary import compute_summary_dashboard


def test_summary_dashboard_has_three_views():
    slots = [
        {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0},
    ]
    plan = {"FO3C": {"planned_m3": 100.0, "obq_m3": 2.0}}
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "lsmgo_time": None,
            "tanks": {
                0: {
                    "volume_m3": 2.0,
                    "vol_by_snd": 2.0,
                    "mass_mt": 1.0,
                    "mass_by_snd": 1.0,
                }
            },
        },
        {
            "reading_no": 2,
            "label": "10:00",
            "vlsfo_time": time(10, 0),
            "lsmgo_time": None,
            "tanks": {
                0: {
                    "volume_m3": 50.0,
                    "vol_by_snd": 48.0,
                    "mass_mt": 10.0,
                    "mass_by_snd": 9.5,
                }
            },
        },
    ]
    dash = compute_summary_dashboard(
        slots,
        plan,
        readings,
        hfo_ordered_mt=640.0,
        mgo_ordered_mt=None,
        hfo_density=940.0,
        mgo_density=850.0,
        hfo_vol_at_load=696.0,
        mgo_vol_at_load=185.0,
        hfo_active=True,
        mgo_active=False,
    )
    assert len(dash.by_volume) == 1
    assert len(dash.by_soundings) == 1
    assert dash.by_volume[0].grade == "HFO / VLSFO"
    assert dash.by_volume[0].rows[0].current_vol_m3 == 50.0
    assert dash.by_soundings[0].rows[0].current_vol_m3 == 48.0
    assert dash.by_volume[0].rows[0].bunkered_mass_mt == 9.0
    assert dash.by_soundings[0].rows[0].bunkered_mass_mt == 8.5
    assert len(dash.by_grade) == 1
    assert dash.by_grade[0].ordered_mt == 640.0
    assert dash.by_grade[0].bunkered_by_vol_mt == 9.0
    assert dash.by_volume[0].totals is not None
    assert dash.by_volume[0].totals.plan_bunker_m3 == 100.0


def test_summary_eta_shows_finish_time():
    slots = [
        {"tank_id": "FO3C", "grade": "HFO / VLSFO", "slot_index": 0},
    ]
    plan = {"FO3C": {"planned_m3": 100.0, "obq_m3": 2.0}}
    readings = [
        {
            "reading_no": 1,
            "label": "START",
            "vlsfo_time": time(8, 0),
            "lsmgo_time": None,
            "tanks": {0: {"volume_m3": 2.0, "vol_by_snd": 2.0}},
        },
        {
            "reading_no": 2,
            "label": "10:00",
            "vlsfo_time": time(10, 0),
            "lsmgo_time": None,
            "tanks": {0: {"volume_m3": 50.0, "vol_by_snd": 48.0}},
        },
    ]
    row = compute_summary_dashboard(
        slots, plan, readings, hfo_active=True, mgo_active=False
    ).by_volume[0].rows[0]
    # 48 m³ bunkered at 10:00; last speed 24 m³/h → 52 m³ left → finish ~12:10
    assert row.eta == "12:10"
