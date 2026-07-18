"""Monitoring page must not crash when bunker fuel fields are incomplete."""

from app import create_app
from app.db import SessionLocal, init_db
from app.models import BunkerInfo, BunkerPlanRow, BunkeringOperation
from app.tanks import ensure_monitoring_scaffold, sync_monitoring_slots, sync_plan_rows


def test_monitoring_survives_missing_hfo_load_temp():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="incomplete fuel", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=640.0,
                hfo_density=940.0,
                hfo_load_temp=None,
            )
        )
        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.commit()
        op_id = op.id
    finally:
        session.close()

    app = create_app(testing=True)
    client = app.test_client()
    assert client.get(f"/operation/{op_id}/monitoring").status_code == 200
    assert client.get("/").status_code == 200


def test_monitoring_post_accepts_comma_decimal_trim():
    init_db()
    session = SessionLocal()
    op = BunkeringOperation(name="comma trim", status="active")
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
    sync_plan_rows(session, op)
    ensure_monitoring_scaffold(session, op)
    sync_monitoring_slots(session, op)
    session.flush()
    start = next(r for r in op.readings if r.reading_no == 1)
    v_start = next(v for v in start.values if v.slot_index == 0)
    session.commit()
    op_id = op.id
    start_id = start.id
    v_start_id = v_start.id
    session.close()

    app = create_app(testing=True)
    client = app.test_client()
    form = {
        f"trim_{start_id}": "3,5",
        f"remarks_{start_id}": "",
        f"vlsfo_{start_id}": "08:00",
        f"v_{v_start_id}_snd": "100",
        f"v_{v_start_id}_mode": "Sounding",
        f"v_{v_start_id}_temp": "41",
        f"v_{v_start_id}_density": "940",
        f"v_{v_start_id}_volume": "3,86",
    }
    res = client.post(f"/operation/{op_id}/monitoring", data=form, follow_redirects=False)
    assert res.status_code in (200, 302), res.get_data(as_text=True)

    session = SessionLocal()
    op = session.get(BunkeringOperation, op_id)
    start = next(r for r in op.readings if r.id == start_id)
    v_start = next(v for v in start.values if v.id == v_start_id)
    assert start.trim == 3.5
    assert v_start.volume_m3 == 3.86
    session.close()
