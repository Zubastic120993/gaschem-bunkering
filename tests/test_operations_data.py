"""Operations list and database helpers."""

from app.db import SessionLocal, init_db
from app.models import BunkeringOperation, BunkerInfo
from app.operations import set_active_operation
from app.tanks import ensure_monitoring_scaffold


def test_set_active_operation():
    init_db()
    session = SessionLocal()
    try:
        a = BunkeringOperation(name="A", status="active")
        b = BunkeringOperation(name="B", status="archived")
        session.add_all([a, b])
        session.flush()
        session.add(BunkerInfo(operation_id=a.id))
        session.add(BunkerInfo(operation_id=b.id))
        session.commit()

        set_active_operation(session, b.id)
        session.expire_all()
        assert session.get(BunkeringOperation, a.id).status == "archived"
        assert session.get(BunkeringOperation, b.id).status == "active"
    finally:
        session.close()


def test_ensure_monitoring_scaffold():
    init_db()
    session = SessionLocal()
    try:
        op = BunkeringOperation(name="Scaffold test", status="draft")
        session.add(op)
        session.flush()
        session.add(BunkerInfo(operation_id=op.id))
        session.commit()

        ensure_monitoring_scaffold(session, op)
        session.commit()
        session.refresh(op)

        assert len(op.tank_slots) == 5
        assert len(op.readings) == 24
        assert all(len(r.values) == 5 for r in op.readings)
    finally:
        session.close()
