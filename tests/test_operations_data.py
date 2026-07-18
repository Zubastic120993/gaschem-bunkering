"""Operations list and database helpers."""

from app.db import SessionLocal, init_db
from app.models import BunkeringOperation, BunkerInfo
from app.operations import ensure_bunker_info, ensure_single_active_operation, set_active_operation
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


def test_index_without_bunker_info():
    init_db()
    from app import create_app

    session = SessionLocal()
    try:
        op = BunkeringOperation(name="No info yet", status="active")
        session.add(op)
        session.commit()
        app = create_app(testing=True)
        with app.test_client() as client:
            r = client.get("/")
            assert r.status_code == 200
        session.refresh(op)
        assert op.bunker_info is not None
    finally:
        session.close()


def test_ensure_single_active_operation():
    init_db()
    session = SessionLocal()
    try:
        a = BunkeringOperation(name="A", status="active")
        b = BunkeringOperation(name="B", status="active")
        session.add_all([a, b])
        session.commit()
        keeper = ensure_single_active_operation(session)
        session.expire_all()
        assert keeper.id == b.id
        assert session.get(BunkeringOperation, a.id).status == "archived"
        assert session.get(BunkeringOperation, b.id).status == "active"
    finally:
        session.close()


def test_ensure_monitoring_scaffold():
    init_db()
    session = SessionLocal()
    try:
        from app.tanks import get_bunkerable_tanks

        op = BunkeringOperation(name="Scaffold test", status="draft")
        session.add(op)
        session.flush()
        session.add(BunkerInfo(operation_id=op.id))
        session.commit()

        ensure_monitoring_scaffold(session, op)
        session.commit()
        session.refresh(op)

        n = len(get_bunkerable_tanks(session))
        assert n >= 1
        assert len(op.tank_slots) == n
        assert len(op.readings) == 24
        assert all(len(r.values) == n for r in op.readings)
    finally:
        session.close()
