"""Bunkerable tanks drive plan rows and monitoring slot count (not a fixed 5)."""

from app.db import SessionLocal
from app.models import (
    BunkerInfo,
    BunkeringOperation,
    TankCapacity,
    TankMonitoringSlot,
)
from app.tanks import (
    ensure_monitoring_scaffold,
    get_bunkerable_tanks,
    monitoring_slot_count,
    sync_monitoring_slots,
    sync_plan_rows,
)


def _cap(session, tank_id: str, *, grade: str, can_bunker: bool) -> TankCapacity:
    cap = session.query(TankCapacity).filter_by(tank_id=tank_id).first()
    if cap is None:
        cap = TankCapacity(
            tank_id=tank_id,
            grade_group=grade,
            vnet_m3=100.0,
            fill_pct=0.95,
            density_tm3=0.99,
            can_bunker=can_bunker,
        )
        session.add(cap)
    else:
        cap.grade_group = grade
        cap.can_bunker = can_bunker
    return cap


def test_get_bunkerable_tanks_follows_can_bunker_flags():
    session = SessionLocal()
    try:
        session.query(TankCapacity).update({"can_bunker": False})
        for tid, grade, flag in (
            ("FO3C", "VLSFO", True),
            ("FO1P", "VLSFO", False),
            ("GO2C", "LSMGO", True),
            ("EXTRA1", "VLSFO", True),
        ):
            _cap(session, tid, grade=grade, can_bunker=flag)
        session.commit()

        ids = [t.tank_id for t in get_bunkerable_tanks(session)]
        assert ids == ["FO3C", "GO2C", "EXTRA1"]
    finally:
        session.close()


def test_monitoring_scaffold_grows_with_bunkerable_tanks():
    session = SessionLocal()
    try:
        session.query(TankCapacity).update({"can_bunker": False})
        for tid in ("FO3C", "FO1P", "FO1S", "GO2C", "GOV1", "FOV1"):
            _cap(
                session,
                tid,
                grade="LSMGO" if tid.startswith("GO") else "VLSFO",
                can_bunker=True,
            )
        session.commit()

        op = BunkeringOperation(name="Six tanks", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=100,
                hfo_density=990,
                hfo_load_temp=40,
                mgo_ordered_mt=20,
                mgo_density=850,
                mgo_load_temp=30,
            )
        )
        session.commit()
        session.refresh(op)

        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.commit()
        session.refresh(op)

        bunkerable = get_bunkerable_tanks(session, op.bunker_info)
        assert len(bunkerable) == 6
        assert monitoring_slot_count(session, op) == 6
        assert len(op.tank_slots) == 6
        assert len(op.plan_rows) == 6
        assert {s.tank_id for s in op.tank_slots} == {t.tank_id for t in bunkerable}
    finally:
        session.close()


def test_monitoring_scaffold_keeps_wider_existing_slots():
    session = SessionLocal()
    try:
        _cap(session, "FO3C", grade="VLSFO", can_bunker=True)
        session.query(TankCapacity).filter(TankCapacity.tank_id != "FO3C").update(
            {"can_bunker": False}
        )
        session.commit()

        op = BunkeringOperation(name="Shrink", status="active")
        session.add(op)
        session.flush()
        session.add(
            BunkerInfo(
                operation_id=op.id,
                hfo_ordered_mt=50,
                hfo_density=990,
                hfo_load_temp=40,
            )
        )
        for idx in range(4):
            session.add(
                TankMonitoringSlot(
                    operation_id=op.id,
                    slot_index=idx,
                    tank_id="",
                    grade="",
                )
            )
        session.commit()
        session.refresh(op)

        assert monitoring_slot_count(session, op) == 4
        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.commit()
        session.refresh(op)

        assert len(op.tank_slots) == 4
        filled = [s for s in op.tank_slots if s.tank_id]
        assert len(filled) == 1
        assert filled[0].tank_id == "FO3C"
        assert len(op.plan_rows) == 1
    finally:
        session.close()
