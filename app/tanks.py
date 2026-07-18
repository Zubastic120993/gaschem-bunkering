"""Tank master data helpers — which tanks receive bunkering."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.bunker_fuel import fuel_grades_active, tank_capacity_matches_active
from app.models import (
    BunkerPlanRow,
    BunkeringOperation,
    TankCapacity,
    TankMonitoringSlot,
    TankReading,
    TankReadingValue,
)
from core.bunker_plan import tank_grade
from core.monitoring import is_start_reading
from core.sounding import tank_supports_ullage  # noqa: F401 — re-export for templates

# Preferred display/seed order for Gaschem Europe (not a hard slot limit).
PREFERRED_BUNKER_ORDER = ("FO3C", "FO1P", "FO1S", "GO2C", "GOV1")
DEFAULT_BUNKERABLE_TANK_IDS = PREFERRED_BUNKER_ORDER  # seed / migration alias
MONITORING_READING_COUNT = 24


def _start_reading(operation: BunkeringOperation) -> TankReading | None:
    for reading in operation.readings:
        if is_start_reading(reading.reading_no, reading.label):
            return reading
    return None


def _included_plan_tank_ids(operation: BunkeringOperation) -> set[str]:
    return {r.tank_id for r in operation.plan_rows if r.tank_id and r.included}


def grade_label_for_tank(cap: TankCapacity) -> str:
    if cap.grade_group == "LSMGO":
        return "MGO / MDO"
    return tank_grade(cap.tank_id) or "HFO / VLSFO"


def sort_bunkerable_tanks(tanks: list[TankCapacity]) -> list[TankCapacity]:
    order = {tid: i for i, tid in enumerate(PREFERRED_BUNKER_ORDER)}
    return sorted(
        tanks,
        key=lambda t: (
            order.get(t.tank_id, 1000),
            0 if t.grade_group == "VLSFO" else 1,
            t.tank_id,
        ),
    )


def get_bunkerable_tanks(session: Session, info=None) -> list[TankCapacity]:
    """Tanks marked for bunkering, optionally filtered by ordered fuel grades."""
    tanks = session.query(TankCapacity).filter_by(can_bunker=True).all()
    tanks = sort_bunkerable_tanks(tanks)
    if info is None:
        return tanks
    active = fuel_grades_active(info)
    return [t for t in tanks if tank_capacity_matches_active(t, active)]


def monitoring_slot_count(session: Session, operation: BunkeringOperation) -> int:
    """Slot columns follow all can_bunker tanks (fuel filter applies later when assigning)."""
    bunkerable = get_bunkerable_tanks(session, None)
    existing = len(operation.tank_slots)
    return max(len(bunkerable), existing, 0)


def monitoring_reading_count(operation: BunkeringOperation) -> int:
    """Default reading rows, grown if the operation already has more."""
    existing = max((r.reading_no for r in operation.readings), default=0)
    return max(MONITORING_READING_COUNT, existing)


def ensure_default_bunker_flags(session: Session) -> None:
    """Mark preferred bunkering tanks when none are configured."""
    if session.query(TankCapacity).filter_by(can_bunker=True).count():
        return
    for tid in PREFERRED_BUNKER_ORDER:
        cap = session.query(TankCapacity).filter_by(tank_id=tid).first()
        if cap:
            cap.can_bunker = True


def sync_plan_rows(session: Session, operation: BunkeringOperation) -> list[BunkerPlanRow]:
    """Align plan rows with bunkerable tanks for active fuel grades only."""
    ensure_default_bunker_flags(session)
    info = operation.bunker_info
    bunkerable = get_bunkerable_tanks(session, info)
    if not bunkerable:
        for row in list(operation.plan_rows):
            session.delete(row)
        session.flush()
        return []

    by_seq = {r.sequence: r for r in operation.plan_rows}
    target = len(bunkerable)

    for row in list(operation.plan_rows):
        if row.sequence > target:
            session.delete(row)

    rows_out: list[BunkerPlanRow] = []
    for seq, cap in enumerate(bunkerable, start=1):
        row = by_seq.get(seq)
        if row is None:
            row = BunkerPlanRow(
                operation_id=operation.id,
                sequence=seq,
                tank_id=cap.tank_id,
                fill_pct=cap.fill_pct,
                grade=grade_label_for_tank(cap),
                obq_m3=None,
                included=True,
            )
            session.add(row)
        else:
            row.tank_id = cap.tank_id
            row.grade = grade_label_for_tank(cap)
            if row.fill_pct is None:
                row.fill_pct = cap.fill_pct
        rows_out.append(row)

    session.flush()
    session.expire(operation, ["plan_rows"])
    return rows_out


def ensure_monitoring_scaffold(session: Session, operation: BunkeringOperation) -> None:
    """Create monitoring slots and reading rows to match bunkerable tanks."""
    session.flush()
    ensure_default_bunker_flags(session)
    slot_count = monitoring_slot_count(session, operation)
    existing_slots = {s.slot_index: s for s in operation.tank_slots}
    for idx in range(slot_count):
        if idx not in existing_slots:
            session.add(
                TankMonitoringSlot(
                    operation_id=operation.id,
                    slot_index=idx,
                    tank_id="",
                    grade="",
                )
            )
    session.flush()

    reading_count = monitoring_reading_count(operation)
    by_no = {r.reading_no: r for r in operation.readings}
    for n in range(1, reading_count + 1):
        label = "#1  START" if n == 1 else str(n)
        reading = by_no.get(n)
        if reading is None:
            reading = TankReading(
                operation_id=operation.id,
                reading_no=n,
                label=label,
            )
            session.add(reading)
            session.flush()
        have_vals = {v.slot_index for v in reading.values}
        for idx in range(slot_count):
            if idx not in have_vals:
                session.add(
                    TankReadingValue(
                        reading_id=reading.id,
                        slot_index=idx,
                        mode="Sounding",
                    )
                )
    session.flush()
    session.expire(operation, ["tank_slots", "readings"])


def sync_monitoring_slots(session: Session, operation: BunkeringOperation) -> None:
    """Assign monitoring columns to plan-selected tanks; clear the rest."""
    info = operation.bunker_info
    bunkerable = get_bunkerable_tanks(session, info)
    included_ids = _included_plan_tank_ids(operation)
    active = [t for t in bunkerable if t.tank_id in included_ids]
    slots = sorted(operation.tank_slots, key=lambda s: s.slot_index)
    for idx, slot in enumerate(slots):
        if idx < len(active):
            cap = active[idx]
            slot.tank_id = cap.tank_id
            slot.grade = grade_label_for_tank(cap)
        else:
            slot.tank_id = ""
            slot.grade = ""
    session.flush()
    session.expire(operation, ["tank_slots"])


def sync_active_operation_tanks(session: Session) -> BunkeringOperation | None:
    """After tank-capacity edits, realign the active operation's plan/monitoring."""
    from app.operations import resolve_nav_operation

    op = resolve_nav_operation(session)
    if not op:
        return None
    sync_plan_rows(session, op)
    ensure_monitoring_scaffold(session, op)
    sync_monitoring_slots(session, op)
    session.flush()
    return op


def sync_start_volumes_from_plan_obq(
    session: Session, operation: BunkeringOperation
) -> None:
    """Copy Bunker Plan OBQ into Monitoring row #1 Volume for each tank."""
    start = _start_reading(operation)
    if start is None:
        return

    obq_by_tank = {
        row.tank_id: row.obq_m3
        for row in operation.plan_rows
        if row.tank_id
    }
    val_by_slot = {v.slot_index: v for v in start.values}
    for slot in sorted(operation.tank_slots, key=lambda s: s.slot_index):
        if not slot.tank_id:
            continue
        val = val_by_slot.get(slot.slot_index)
        if val is None:
            continue
        val.volume_m3 = obq_by_tank.get(slot.tank_id)
    session.flush()
