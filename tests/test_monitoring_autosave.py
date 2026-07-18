"""Monitoring autosave persists values for Summary and other pages."""

from datetime import time

from app import create_app
from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.services import build_monitoring_state
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots


def test_monitoring_autosave_persists_row_values():
    init_db()
    session = SessionLocal()
    op = BunkeringOperation(name="autosave test", status="active")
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
    row3 = next(r for r in op.readings if r.reading_no == 3)
    v_start = next(v for v in start.values if v.slot_index == 0)
    v_row3 = next(v for v in row3.values if v.slot_index == 0)
    session.commit()
    op_id = op.id
    ids = (v_start.id, v_row3.id, start.id, row3.id)
    session.close()

    v_start_id, v_row3_id, start_id, row3_id = ids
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
        f"trim_{row3_id}": "0.5",
        f"remarks_{row3_id}": "hour three",
        f"vlsfo_{row3_id}": "10:00",
        f"v_{v_row3_id}_snd": "130",
        f"v_{v_row3_id}_mode": "Sounding",
        f"v_{v_row3_id}_temp": "41",
        f"v_{v_row3_id}_volume": "25",
    }

    res = client.post(f"/operation/{op_id}/monitoring/save", data=form)
    assert res.status_code == 200
    assert res.get_json()["ok"] is True

    session = SessionLocal()
    op = session.get(BunkeringOperation, op_id)
    row3 = next(r for r in op.readings if r.reading_no == 3)
    v_row3 = next(v for v in row3.values if v.slot_index == 0)
    assert row3.vlsfo_time == time(10, 0)
    assert row3.trim == 0.5
    assert row3.remarks == "hour three"
    assert v_row3.snd_cm == 130.0
    assert v_row3.volume_m3 == 25.0

    state = build_monitoring_state(session, op)
    tv = state["readings"][2]["tanks"][0]
    assert tv["vol_by_snd"] is not None
    assert tv["mass_mt"] is not None
    session.close()

    summary = client.get("/")
    assert summary.status_code == 200
    assert b"hour three" not in summary.data  # remarks not on summary
    assert b"25" in summary.data or b"130" in summary.data
