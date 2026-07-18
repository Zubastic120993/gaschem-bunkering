"""Monitoring live recalc when grade time is set."""

from datetime import time

from app import create_app
from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots


def _setup_operation():
    init_db()
    session = SessionLocal()
    op = BunkeringOperation(name="recalc test", status="active")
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
    row2 = next(r for r in op.readings if r.reading_no == 2)
    v_start = next(v for v in start.values if v.slot_index == 0)
    v_row2 = next(v for v in row2.values if v.slot_index == 0)

    v_start.snd_cm = 100.0
    v_start.temp_c = 41.0
    v_start.density = 940.0
    v_start.volume_m3 = 3.86
    v_start.mode = "Sounding"

    row2.vlsfo_time = time(9, 0)
    v_row2.snd_cm = 120.0
    v_row2.temp_c = 41.0
    v_row2.mode = "Sounding"
    v_row2.volume_m3 = 10.0
    session.commit()
    op_id = op.id
    ids = (v_start.id, v_row2.id, start.id, row2.id)
    session.close()
    return op_id, *ids


def test_monitoring_calc_updates_vol_by_snd_when_snd_changes():
    op_id, v_start_id, v_row2_id, start_id, row2_id = _setup_operation()
    app = create_app(testing=True)
    client = app.test_client()

    form = {
        f"trim_{start_id}": "",
        f"remarks_{start_id}": "",
        f"vlsfo_{start_id}": "08:00",
        f"v_{v_start_id}_snd": "100",
        f"v_{v_start_id}_mode": "Sounding",
        f"v_{v_start_id}_temp": "41",
        f"v_{v_start_id}_density": "940",
        f"v_{v_start_id}_volume": "3.86",
        f"trim_{row2_id}": "",
        f"remarks_{row2_id}": "",
        f"vlsfo_{row2_id}": "09:00",
        f"v_{v_row2_id}_snd": "150",
        f"v_{v_row2_id}_mode": "Sounding",
        f"v_{v_row2_id}_temp": "41",
        f"v_{v_row2_id}_volume": "10",
    }

    res = client.post(f"/operation/{op_id}/monitoring/calc", data=form)
    assert res.status_code == 200
    data = res.get_json()
    row2_payload = next(r for r in data["readings"] if r["reading_id"] == row2_id)
    vol_snd = row2_payload["tanks"]["0"]["vol_by_snd"]
    assert vol_snd is not None
    assert vol_snd > 56.3

    form[f"v_{v_row2_id}_snd"] = "120"
    res2 = client.post(f"/operation/{op_id}/monitoring/calc", data=form)
    row2_payload2 = next(
        r for r in res2.get_json()["readings"] if r["reading_id"] == row2_id
    )
    assert row2_payload2["tanks"]["0"]["vol_by_snd"] < vol_snd
    assert row2_payload2["tanks"]["0"]["mass_by_snd"] is not None
