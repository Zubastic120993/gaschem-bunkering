import pytest

from core.bunker_plan import PlanRowInput, compute_plan_rows
from core.sounding import SoundingRow


def test_planned_distribution():
    caps = {
        "FO1P": {"vnet_m3": 254.2, "fill_pct": 0.95},
        "FO1S": {"vnet_m3": 254.2, "fill_pct": 0.95},
        "FO3C": {"vnet_m3": 234.5, "fill_pct": 0.95},
    }
    rows = [
        PlanRowInput(1, "FO1P", 0.95, "HFO / VLSFO", 2.6),
        PlanRowInput(2, "FO1S", 0.95, "HFO / VLSFO", 0),
        PlanRowInput(3, "FO3C", 0.95, "HFO / VLSFO", 0),
    ]
    hfo_vol = 696.0
    result = compute_plan_rows(rows, caps, hfo_vol, 0, None)
    planned = [r for r in result if r.tank_id]
    assert len(planned) == 3
    assert all(r.planned_m3 is not None and r.planned_m3 >= 0 for r in planned)
    total_planned = sum(r.planned_m3 + (r.obq_m3 or 0) for r in planned)
    assert total_planned == pytest.approx(hfo_vol + 2.6, rel=0.05)


def test_excluded_tank_not_in_distribution():
    caps = {
        "FO1P": {"vnet_m3": 254.2, "fill_pct": 0.95},
        "FO1S": {"vnet_m3": 254.2, "fill_pct": 0.95},
        "FO3C": {"vnet_m3": 234.5, "fill_pct": 0.95},
    }
    rows = [
        PlanRowInput(1, "FO1P", 0.95, "HFO / VLSFO", 2.6, included=True),
        PlanRowInput(2, "FO1S", 0.95, "HFO / VLSFO", 0, included=False),
        PlanRowInput(3, "FO3C", 0.95, "HFO / VLSFO", 0, included=True),
    ]
    hfo_vol = 696.0
    result = compute_plan_rows(rows, caps, hfo_vol, 0, None)
    by_tank = {r.tank_id: r for r in result}
    assert by_tank["FO1S"].planned_m3 is None
    assert by_tank["FO1S"].included is False
    assert by_tank["FO1P"].planned_m3 is not None
    assert by_tank["FO3C"].planned_m3 is not None
    included = [r for r in result if r.included and r.planned_m3 is not None]
    total = sum((r.planned_m3 or 0) + (r.obq_m3 or 0) for r in included)
    assert total == pytest.approx(hfo_vol + 2.6, rel=0.05)


def test_gov1_has_no_expected_ullage():
    caps = {"GOV1": {"vnet_m3": 100.0, "fill_pct": 0.95}}
    rows = [PlanRowInput(1, "GOV1", 0.95, "MGO / MDO", 0, included=True)]
    vols = [50.0] * 8
    sounding = {
        "GOV1": [
            SoundingRow(snd_cm=0, ullage_cm=500, volumes=vols),
            SoundingRow(snd_cm=80, ullage_cm=100, volumes=[100.0] * 8),
        ]
    }
    result = compute_plan_rows(rows, caps, 0, 40.0, sounding)
    gov1 = next(r for r in result if r.tank_id == "GOV1")
    assert gov1.expected_snd_cm is not None
    assert gov1.expected_ull_cm is None
