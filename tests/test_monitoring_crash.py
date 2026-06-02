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

    app = create_app()
    client = app.test_client()
    assert client.get(f"/operation/{op_id}/monitoring").status_code == 200
    assert client.get("/").status_code == 200
