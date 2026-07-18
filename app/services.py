"""Orchestration: load operation data and run calculations."""

from __future__ import annotations

from app.bunker_fuel import FuelGradesActive, apply_fuel_grade_from_form, fuel_grades_active
from app.form_parse import parse_time
from app.models import (
    BunkerInfo,
    BunkerPlanRow,
    BunkeringOperation,
    SoundingTableRow,
    TankCapacity,
    TankMonitoringSlot,
    TankReading,
    TankReadingValue,
)
from core.bunker_plan import (
    PlanRowInput,
    build_capacities_dict,
    compute_plan_rows,
)
from core.monitoring import (
    TankStartBaseline,
    apply_bunkering_mass,
    compute_tank_value,
    grade_default_density,
    is_start_reading,
    last_non_empty,
    monitoring_tank_calc,
)
from core.sounding import rows_from_db
from core.summary import compute_summary_dashboard
from core.vcf import vol_at_load_mt
from app.bunker_fuel import (
    fuel_grades_active,
    slot_matches_active,
    vol_at_load_for_grade,
)
from app.operations import ensure_bunker_info, apply_operation_name_from_bunker_info
from app.tanks import (
    ensure_monitoring_scaffold,
    get_bunkerable_tanks,
    sync_monitoring_slots,
    sync_plan_rows,
    sync_start_volumes_from_plan_obq,
)
from app.form_parse import parse_float
from core.sounding import tank_supports_ullage


def apply_monitoring_form(session, operation: BunkeringOperation, form) -> None:
    """Apply monitoring form fields to the operation (caller commits or rolls back)."""
    fuel_active = fuel_grades_active(operation.bunker_info)
    slots = active_monitoring_slots(operation)
    slot_by_index = {s.slot_index: s for s in slots}
    prev_mode_by_slot: dict[int, str] = {s.slot_index: "Sounding" for s in slots}
    prev_temp_by_slot: dict[int, float | None] = {s.slot_index: None for s in slots}
    info = operation.bunker_info

    for reading in sorted(operation.readings, key=lambda r: r.reading_no):
        rid = reading.id
        reading.trim = parse_float(form.get(f"trim_{rid}"))
        reading.remarks = form.get(f"remarks_{rid}", "")
        reading.vlsfo_time = parse_time(form.get(f"vlsfo_{rid}"))
        reading.lsmgo_time = parse_time(form.get(f"lsmgo_{rid}"))
        for val in reading.values:
            prefix = f"v_{val.id}_"
            val.snd_cm = parse_float(form.get(prefix + "snd"))
            slot = slot_by_index.get(val.slot_index)
            if slot and slot_time_filled(reading, slot, fuel_active):
                if not tank_supports_ullage(slot.tank_id):
                    val.mode = "Sounding"
                else:
                    raw = (form.get(prefix + "mode") or "").strip()
                    if raw in ("Sounding", "Ullage"):
                        val.mode = raw
                    else:
                        val.mode = prev_mode_by_slot.get(val.slot_index, "Sounding")
                prev_mode_by_slot[val.slot_index] = val.mode
            else:
                val.mode = ""
            if slot and slot_time_filled(reading, slot, fuel_active):
                parsed_temp = parse_float(form.get(prefix + "temp"))
                if parsed_temp is not None:
                    val.temp_c = parsed_temp
                else:
                    val.temp_c = prev_temp_by_slot.get(val.slot_index)
                if val.temp_c is not None:
                    prev_temp_by_slot[val.slot_index] = val.temp_c
            else:
                val.temp_c = None
            if slot and slot_time_filled(reading, slot, fuel_active):
                if is_start_reading(reading.reading_no, reading.label):
                    val.density = parse_float(form.get(prefix + "density"))
                else:
                    eff_den, _ = effective_monitoring_density(
                        reading, slot, fuel_active, info, None
                    )
                    val.density = eff_den
            else:
                val.density = None
            val.volume_m3 = parse_float(form.get(prefix + "volume"))


def monitoring_state_json(state: dict, operation: BunkeringOperation) -> dict:
    """JSON payload for live monitoring calc / autosave responses."""
    readings = []
    for i, reading in enumerate(sorted(operation.readings, key=lambda r: r.reading_no)):
        rd = state["readings"][i]
        tanks = {str(k): v for k, v in rd["tanks"].items()}
        readings.append(
            {
                "reading_id": reading.id,
                "reading_no": reading.reading_no,
                "tanks": tanks,
            }
        )
    latest = {str(k): v for k, v in state["latest"].items()}
    return {"readings": readings, "latest": latest}


def apply_bunker_info_form(session, operation: BunkeringOperation, form) -> None:
    from datetime import date

    info = operation.bunker_info
    info.supplier = form.get("supplier", "")
    info.bunker_barge = form.get("bunker_barge", "")
    info.barge_imo = form.get("barge_imo", "")
    info.port = form.get("port", "")
    info.berth = form.get("berth", "")
    info.bdn_number = form.get("bdn_number", "")
    ds = form.get("date_start")
    if ds:
        info.date_start = date.fromisoformat(ds)
    else:
        info.date_start = None
    df = form.get("date_finish")
    if df:
        info.date_finish = date.fromisoformat(df)
    else:
        info.date_finish = None
    info.pumping_started = parse_time(form.get("time_start"))
    info.pumping_completed = parse_time(form.get("time_finish"))
    apply_fuel_grade_from_form(info, "hfo", form)
    apply_fuel_grade_from_form(info, "mgo", form)
    apply_operation_name_from_bunker_info(operation, info)
    ensure_monitoring_scaffold(session, operation)
    sync_plan_rows(session, operation)
    sync_monitoring_slots(session, operation)


def apply_bunker_plan_form(session, operation: BunkeringOperation, form) -> None:
    for row in operation.plan_rows:
        prefix = f"row_{row.sequence}_"
        row.included = form.get(prefix + "included") == "1"
        fp = form.get(prefix + "fill_pct")
        row.fill_pct = float(fp) if fp else None
        obq = form.get(prefix + "obq_m3")
        row.obq_m3 = float(obq) if obq else None
    sync_monitoring_slots(session, operation)
    sync_start_volumes_from_plan_obq(session, operation)


def plan_rows_json(plan) -> list[dict]:
    return [
        {
            "sequence": r.sequence,
            "included": r.included,
            "planned_m3": r.planned_m3,
            "final_fill_pct": r.final_fill_pct,
            "expected_snd_cm": r.expected_snd_cm,
            "expected_ull_cm": r.expected_ull_cm,
        }
        for r in plan
    ]


def get_capacities(session):
    caps = session.query(TankCapacity).all()
    return build_capacities_dict(caps)


def included_plan_tank_ids(operation: BunkeringOperation) -> set[str]:
    return {r.tank_id for r in operation.plan_rows if r.tank_id and r.included}


def active_monitoring_slots(operation: BunkeringOperation) -> list[TankMonitoringSlot]:
    info = operation.bunker_info
    active = fuel_grades_active(info)
    included_ids = included_plan_tank_ids(operation)
    return [
        s
        for s in sorted(operation.tank_slots, key=lambda x: x.slot_index)
        if s.tank_id
        and s.tank_id in included_ids
        and slot_matches_active(s.grade, active)
    ]


def compute_operation_plan(session, operation: BunkeringOperation):
    ensure_bunker_info(session, operation)
    sync_plan_rows(session, operation)
    info = operation.bunker_info
    caps = get_capacities(session)
    active = fuel_grades_active(info)
    hfo_vol = vol_at_load_for_grade(info, "hfo", active)
    mgo_vol = vol_at_load_for_grade(info, "mgo", active)

    bunkerable_ids = {t.tank_id for t in get_bunkerable_tanks(session, info)}
    rows = sorted(operation.plan_rows, key=lambda r: r.sequence)
    rows = [r for r in rows if r.tank_id in bunkerable_ids]
    inputs = [
        PlanRowInput(
            sequence=r.sequence,
            tank_id=r.tank_id or "",
            fill_pct=r.fill_pct,
            grade=r.grade or "",
            obq_m3=r.obq_m3,
            included=bool(r.included),
        )
        for r in rows
    ]
    tank_ids = [r.tank_id for r in inputs if r.tank_id]
    sounding = load_sounding_tables(session, tank_ids)
    return compute_plan_rows(inputs, caps, hfo_vol, mgo_vol, sounding)


def plan_by_tank(session, operation: BunkeringOperation) -> dict:
    computed = compute_operation_plan(session, operation)
    return {c.tank_id: c for c in computed if c.tank_id and c.included}


def get_sounding_table(session, tank_id: str):
    db_rows = (
        session.query(SoundingTableRow)
        .filter_by(tank_id=tank_id)
        .order_by(SoundingTableRow.snd_cm)
        .all()
    )
    return rows_from_db(db_rows) if db_rows else []


def load_sounding_tables(session, tank_ids: list[str]) -> dict:
    out = {}
    for tid in tank_ids:
        if not tid:
            continue
        table = get_sounding_table(session, tid)
        if table:
            out[tid] = table
    return out


def effective_monitoring_density(
    reading: TankReading,
    slot: TankMonitoringSlot,
    fuel_active: FuelGradesActive,
    info: BunkerInfo,
    stored_density: float | None,
) -> tuple[float | None, bool]:
    """
    Density for monitoring calculations and display.
    Row 1 (START): stored value (onboard fuel). Row 2+: Bunker Info density.
    Shown only when the grade time is set on this row.
    """
    if not slot_time_filled(reading, slot, fuel_active):
        return None, False
    bunker_den = grade_default_density(
        slot.grade, info.hfo_density, info.mgo_density
    )
    if is_start_reading(reading.reading_no, reading.label):
        return (stored_density if stored_density is not None else bunker_den), True
    return bunker_den, bunker_den is not None


def slot_time_filled(
    reading: TankReading, slot: TankMonitoringSlot, fuel_active: FuelGradesActive
) -> bool:
    """True when this tank's grade is active for the row.

    START (reading 1) is always active so OBQ/soundings can calculate before
    bunkering times are entered. Later rows require the grade time on the row.
    """
    if "HFO" in slot.grade:
        if not fuel_active.hfo:
            return False
        if is_start_reading(reading.reading_no, reading.label):
            return True
        return bool(reading.vlsfo_time)
    if "MGO" in slot.grade or "MDO" in slot.grade:
        if not fuel_active.mgo:
            return False
        if is_start_reading(reading.reading_no, reading.label):
            return True
        return bool(reading.lsmgo_time)
    return False


def effective_monitoring_temps(
    readings: list[TankReading],
    slots: list[TankMonitoringSlot],
    fuel_active: FuelGradesActive,
) -> dict[int, float | None]:
    """Temp per TankReadingValue id (None when grade time empty; else stored or row above)."""
    prev_by_slot: dict[int, float | None] = {s.slot_index: None for s in slots}
    out: dict[int, float | None] = {}
    for reading in sorted(readings, key=lambda r: r.reading_no):
        val_map = {v.slot_index: v for v in reading.values}
        for slot in slots:
            val = val_map.get(slot.slot_index)
            if not val:
                continue
            if not slot_time_filled(reading, slot, fuel_active):
                out[val.id] = None
                continue
            if val.temp_c is not None:
                temp = val.temp_c
            else:
                temp = prev_by_slot.get(slot.slot_index)
            out[val.id] = temp
            if temp is not None:
                prev_by_slot[slot.slot_index] = temp
    return out


def effective_monitoring_modes(
    readings: list[TankReading],
    slots: list[TankMonitoringSlot],
    fuel_active: FuelGradesActive,
) -> dict[int, str]:
    """Display/save mode per TankReadingValue id ('' when grade time is empty)."""
    prev_by_slot: dict[int, str] = {s.slot_index: "Sounding" for s in slots}
    out: dict[int, str] = {}
    for reading in sorted(readings, key=lambda r: r.reading_no):
        val_map = {v.slot_index: v for v in reading.values}
        for slot in slots:
            val = val_map.get(slot.slot_index)
            if not val:
                continue
            if not slot_time_filled(reading, slot, fuel_active):
                out[val.id] = ""
                continue
            if not tank_supports_ullage(slot.tank_id):
                mode = "Sounding"
            else:
                stored = (val.mode or "").strip()
                if stored in ("Sounding", "Ullage"):
                    mode = stored
                else:
                    mode = prev_by_slot.get(slot.slot_index, "Sounding")
            out[val.id] = mode
            prev_by_slot[slot.slot_index] = mode
    return out


def recalc_reading(
    session,
    operation: BunkeringOperation,
    reading: TankReading,
    fuel_active: FuelGradesActive | None = None,
    slots: list[TankMonitoringSlot] | None = None,
    temps_effective: dict[int, float | None] | None = None,
    modes_effective: dict[int, str] | None = None,
):
    info = operation.bunker_info
    plan = plan_by_tank(session, operation)
    if slots is None:
        slots = active_monitoring_slots(operation)
    if fuel_active is None:
        fuel_active = fuel_grades_active(operation.bunker_info)
    max_fill = {}
    for s in slots:
        if s.tank_id and s.tank_id in plan:
            max_fill[s.slot_index] = plan[s.tank_id].vol_at_max_m3

    results = {}
    val_map = {v.slot_index: v for v in reading.values}
    trim = reading.trim

    for slot in slots:
        val = val_map.get(slot.slot_index)
        if not val:
            continue
        table = get_sounding_table(session, slot.tank_id) if slot.tank_id else []
        time_filled = slot_time_filled(reading, slot, fuel_active)
        if time_filled and modes_effective is not None:
            mode = modes_effective.get(val.id, "")
        elif time_filled:
            stored = (val.mode or "").strip()
            mode = stored if stored in ("Sounding", "Ullage") else "Sounding"
        else:
            mode = ""
        eff_temp = None
        if time_filled and temps_effective is not None:
            eff_temp = temps_effective.get(val.id)
        elif time_filled:
            eff_temp = val.temp_c
        default_temp = None
        if "HFO" in slot.grade:
            default_temp = info.hfo_load_temp
        elif "MGO" in slot.grade or "MDO" in slot.grade:
            default_temp = info.mgo_load_temp
        eff_den, density_show = effective_monitoring_density(
            reading, slot, fuel_active, info, val.density
        )
        comp = compute_tank_value(
            snd_cm=val.snd_cm,
            mode=mode,
            temp_c=eff_temp,
            density=eff_den,
            volume_m3=val.volume_m3,
            table=table,
            trim=trim,
            default_density=None,
            max_planned_fill=max_fill.get(slot.slot_index),
            prior_temp=None,
            default_temp=default_temp,
        )
        comp.density = eff_den if density_show else None
        comp.density_show = density_show
        comp.density_editable = density_show and is_start_reading(
            reading.reading_no, reading.label
        )
        results[slot.slot_index] = comp
    return results


def build_monitoring_state(session, operation: BunkeringOperation):
    ensure_bunker_info(session, operation)
    info = operation.bunker_info
    plan = plan_by_tank(session, operation)
    slots = active_monitoring_slots(operation)
    readings_out = []

    fuel_active = fuel_grades_active(info)
    temps_effective = effective_monitoring_temps(
        list(operation.readings), slots, fuel_active
    )
    modes_effective = effective_monitoring_modes(
        list(operation.readings), slots, fuel_active
    )
    start_baselines: dict[int, TankStartBaseline] = {}
    for reading in sorted(operation.readings, key=lambda r: r.reading_no):
        is_start = is_start_reading(reading.reading_no, reading.label)
        computed = recalc_reading(
            session,
            operation,
            reading,
            fuel_active=fuel_active,
            slots=slots,
            temps_effective=temps_effective,
            modes_effective=modes_effective,
        )
        tanks = {}
        for idx, comp in computed.items():
            apply_bunkering_mass(
                comp,
                is_start_row=is_start,
                baseline=start_baselines.get(idx),
            )
            if is_start:
                start_baselines[idx] = TankStartBaseline(
                    volume_m3=comp.volume_m3,
                    vol_by_snd=comp.vol_by_snd,
                    mass_mt=comp.mass_mt,
                    mass_by_snd=comp.mass_by_snd,
                )
            calc = monitoring_tank_calc(
                volume_m3=comp.volume_m3,
                vol_by_snd=comp.vol_by_snd,
                density=comp.density,
                temp_c=comp.temp_c,
                is_start_row=is_start,
                baseline=start_baselines.get(idx)
                if not is_start
                else None,
            )
            tanks[idx] = {
                "vol_by_snd": comp.vol_by_snd,
                "mass_by_snd": comp.mass_by_snd,
                "mass_mt": comp.mass_mt,
                "vol_delta_m3": calc["vol_delta_m3"],
                "vol_delta_snd_m3": calc["vol_delta_snd_m3"],
                "mass_old_mt": calc["mass_old_mt"],
                "mass_old_snd_mt": calc["mass_old_snd_mt"],
                "mass_new_mt": calc["mass_new_mt"],
                "mass_new_snd_mt": calc["mass_new_snd_mt"],
                "temp_c": comp.temp_c,
                "density": comp.density,
                "density_show": comp.density_show,
                "density_editable": comp.density_editable,
                "volume_m3": comp.volume_m3,
                "overfill": comp.overfill,
            }
        readings_out.append(
            {
                "reading_no": reading.reading_no,
                "label": reading.label,
                "vlsfo_time": reading.vlsfo_time,
                "lsmgo_time": reading.lsmgo_time,
                "trim": reading.trim,
                "remarks": reading.remarks,
                "tanks": tanks,
            }
        )

    latest = {}
    for slot in slots:
        idx = slot.slot_index
        vols, vol_snds, dens, temps = [], [], [], []
        for rd in readings_out:
            tv = rd["tanks"].get(idx, {})
            vols.append(tv.get("volume_m3"))
            vol_snds.append(tv.get("vol_by_snd"))
            dens.append(tv.get("density"))
            temps.append(tv.get("temp_c"))
        vol_now = last_non_empty(vols)
        vol_snd_now = last_non_empty(vol_snds)
        den = last_non_empty(dens)
        temp = last_non_empty(temps)
        baseline = start_baselines.get(idx)
        calc = monitoring_tank_calc(
            volume_m3=vol_now,
            vol_by_snd=vol_snd_now,
            density=den,
            temp_c=temp,
            is_start_row=False,
            baseline=baseline,
        )
        latest[idx] = {
            "vol_by_snd": vol_snd_now,
            "mass_by_snd": calc["mass_by_snd"],
            "density": den,
            "volume_m3": vol_now,
            "vol_delta_m3": calc["vol_delta_m3"],
            "vol_delta_snd_m3": calc["vol_delta_snd_m3"],
            "mass_old_mt": calc["mass_old_mt"],
            "mass_old_snd_mt": calc["mass_old_snd_mt"],
            "mass_new_mt": calc["mass_new_mt"],
            "mass_new_snd_mt": calc["mass_new_snd_mt"],
            "mass_mt": calc["mass_mt"],
        }

    slot_dicts = [
        {"tank_id": s.tank_id, "grade": s.grade, "slot_index": s.slot_index}
        for s in slots
    ]
    plan_dict = {
        tid: {"planned_m3": p.planned_m3, "obq_m3": p.obq_m3} for tid, p in plan.items()
    }
    summary = compute_summary_dashboard(
        slot_dicts,
        plan_dict,
        readings_out,
        hfo_ordered_mt=info.hfo_ordered_mt,
        mgo_ordered_mt=info.mgo_ordered_mt,
        hfo_density=info.hfo_density,
        mgo_density=info.mgo_density,
        hfo_vol_at_load=vol_at_load_for_grade(info, "hfo", fuel_active),
        mgo_vol_at_load=vol_at_load_for_grade(info, "mgo", fuel_active),
        hfo_active=fuel_active.hfo,
        mgo_active=fuel_active.mgo,
    )

    return {
        "slots": slots,
        "readings": readings_out,
        "latest": latest,
        "summary": summary,
        "plan": plan,
        "fuel_active": fuel_active,
        "modes_effective": effective_monitoring_modes(
            list(operation.readings), slots, fuel_active
        ),
        "temps_effective": temps_effective,
        "hfo_vol_at_load": vol_at_load_for_grade(info, "hfo", fuel_grades_active(info)),
        "mgo_vol_at_load": vol_at_load_for_grade(info, "mgo", fuel_grades_active(info)),
    }


def build_sidebar_stats(session, operation: BunkeringOperation) -> dict:
    """Metrics for the live summary sidebar — one block per active fuel grade."""
    ensure_bunker_info(session, operation)
    info = operation.bunker_info
    active = fuel_grades_active(info)
    plan = compute_operation_plan(session, operation)

    def grade_block(grade: str, short_label: str, *, ordered_mt: float, vol_at_load: float) -> dict:
        grade_plan = [p for p in plan if p.grade == grade and p.included and p.tank_id]
        planned = sum(p.planned_m3 or 0 for p in grade_plan)
        available = sum(p.available_m3 or 0 for p in grade_plan if p.available_m3)
        warnings: list[tuple[str, str]] = []
        max_util = 0.0
        for p in grade_plan:
            if p.final_fill_pct is None:
                continue
            util = p.final_fill_pct
            max_util = max(max_util, util)
            if util > 1.0:
                warnings.append(("danger", f"{p.tank_id}: overfill risk ({util * 100:.0f}%)"))
            elif util > 0.95:
                warnings.append(("warn", f"{p.tank_id}: high utilization ({util * 100:.0f}%)"))
        risk = "safe"
        if any(w[0] == "danger" for w in warnings):
            risk = "danger"
        elif any(w[0] == "warn" for w in warnings):
            risk = "warn"
        return {
            "label": short_label,
            "grade": grade,
            "ordered_mt": ordered_mt,
            "vol_at_load": vol_at_load,
            "planned_m3": planned,
            "free_capacity_m3": max(0, available - planned) if available else None,
            "max_utilization_pct": max_util * 100 if max_util else None,
            "warnings": warnings,
            "risk": risk,
        }

    grade_blocks: list[dict] = []
    if active.hfo:
        grade_blocks.append(
            grade_block(
                "HFO / VLSFO",
                "VLSFO / HFO",
                ordered_mt=info.hfo_ordered_mt or 0,
                vol_at_load=vol_at_load_for_grade(info, "hfo", active),
            )
        )
    if active.mgo:
        grade_blocks.append(
            grade_block(
                "MGO / MDO",
                "LSMGO / MDO",
                ordered_mt=info.mgo_ordered_mt or 0,
                vol_at_load=vol_at_load_for_grade(info, "mgo", active),
            )
        )

    return {
        "fuel_active": active,
        "grade_blocks": grade_blocks,
    }
