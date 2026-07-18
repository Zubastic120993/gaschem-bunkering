"""Sound / ullage bunkering report (ORM-backed; figures from calibration only)."""

from __future__ import annotations

from dataclasses import dataclass

from app.bunker_fuel import fuel_grades_active
from app.services import (
    active_monitoring_slots,
    build_monitoring_state,
    effective_monitoring_density,
    effective_monitoring_modes,
    effective_monitoring_temps,
    get_sounding_table,
    plan_by_tank,
    slot_time_filled,
)
from core.monitoring import (
    TankStartBaseline,
    apply_bunkering_mass,
    compute_tank_value,
    is_start_reading,
)
from core.sounding import tank_supports_ullage
from core.vcf import vcf_54b


@dataclass
class SoundUllageSnapshot:
    time: str
    trim: float | None
    mode: str
    snd_cm: float | None
    volume_m3: float | None
    temp_c: float | None
    density: float | None
    vcf: float | None
    mass_mt: float | None


@dataclass
class TankSoundReportRow:
    tank_id: str
    grade: str
    start: SoundUllageSnapshot
    end: SoundUllageSnapshot


def _grade_time_label(reading, grade: str) -> str:
    t = reading.vlsfo_time if grade == "HFO / VLSFO" else reading.lsmgo_time
    return t.strftime("%H:%M") if t else ""


def _snapshot_from_comp(reading, slot, comp) -> SoundUllageSnapshot:
    den = comp.density
    temp = comp.temp_c
    vcf = vcf_54b(den, temp) if den is not None and temp is not None else None
    return SoundUllageSnapshot(
        time=_grade_time_label(reading, slot.grade),
        trim=reading.trim,
        mode=comp.mode or "",
        snd_cm=comp.snd_cm,
        volume_m3=comp.vol_by_snd,
        temp_c=temp,
        density=den,
        vcf=vcf,
        mass_mt=comp.mass_by_snd,
    )


def _report_temps_and_modes(readings, slots, fuel_active):
    """Like monitoring effective fields, but keep mode/temp when snd is entered."""
    temps = dict(effective_monitoring_temps(readings, slots, fuel_active))
    modes = dict(effective_monitoring_modes(readings, slots, fuel_active))
    prev_temp: dict[int, float | None] = {}
    prev_mode: dict[int, str] = {s.slot_index: "Sounding" for s in slots}

    for reading in sorted(readings, key=lambda r: r.reading_no):
        val_map = {v.slot_index: v for v in reading.values}
        for slot in slots:
            val = val_map.get(slot.slot_index)
            if not val:
                continue
            if temps.get(val.id) is None and val.temp_c is not None:
                temps[val.id] = val.temp_c
            elif temps.get(val.id) is None:
                temps[val.id] = prev_temp.get(slot.slot_index)

            if not modes.get(val.id) and val.snd_cm is not None:
                modes[val.id] = prev_mode.get(slot.slot_index, "Sounding")
            elif (
                not modes.get(val.id)
                and slot_time_filled(reading, slot, fuel_active)
                and not tank_supports_ullage(slot.tank_id)
            ):
                modes[val.id] = "Sounding"

            if temps.get(val.id) is not None:
                prev_temp[slot.slot_index] = temps[val.id]
            if modes.get(val.id):
                prev_mode[slot.slot_index] = modes[val.id]

    return temps, modes


def _recalc_reading_report(
    session,
    operation,
    reading,
    *,
    slots,
    fuel_active,
    temps_eff,
    modes_eff,
):
    """Recalc sounding fields; apply effective mode/temp when snd is entered."""
    info = operation.bunker_info
    plan = plan_by_tank(session, operation)
    max_fill = {
        s.slot_index: plan[s.tank_id].vol_at_max_m3
        for s in slots
        if s.tank_id and s.tank_id in plan
    }
    results = {}
    val_map = {v.slot_index: v for v in reading.values}
    trim = reading.trim

    for slot in slots:
        val = val_map.get(slot.slot_index)
        if not val:
            continue
        table = get_sounding_table(session, slot.tank_id) if slot.tank_id else []
        time_filled = slot_time_filled(reading, slot, fuel_active)
        mode = modes_eff.get(val.id, "") if modes_eff is not None else ""
        if not mode and time_filled:
            mode = val.mode or ""
        temp = temps_eff.get(val.id) if temps_eff is not None else None
        if temp is None and time_filled:
            temp = val.temp_c
        eff_den, density_show = effective_monitoring_density(
            reading, slot, fuel_active, info, val.density
        )
        comp = compute_tank_value(
            snd_cm=val.snd_cm,
            mode=mode,
            temp_c=temp,
            density=eff_den,
            volume_m3=val.volume_m3,
            table=table,
            trim=trim,
            default_density=None,
            max_planned_fill=max_fill.get(slot.slot_index),
            prior_temp=None,
            default_temp=None,
        )
        comp.density = eff_den if density_show else None
        comp.density_show = density_show
        results[slot.slot_index] = comp
    return results


def _finalize_end_snapshot(
    slot,
    end_reading,
    end_comp,
    start_reading,
    latest_tv: dict,
) -> SoundUllageSnapshot:
    end_snap = _snapshot_from_comp(end_reading, slot, end_comp)
    if end_snap.temp_c is None:
        end_snap.temp_c = latest_tv.get("temp_c")
    if end_snap.density is None:
        end_snap.density = latest_tv.get("density")

    if end_reading is start_reading:
        if latest_tv.get("vol_by_snd") is not None:
            end_snap.volume_m3 = latest_tv["vol_by_snd"]
        if latest_tv.get("mass_by_snd") is not None:
            end_snap.mass_mt = latest_tv["mass_by_snd"]
    else:
        if end_comp.vol_by_snd is not None:
            end_snap.volume_m3 = end_comp.vol_by_snd
        if end_comp.mass_by_snd is not None:
            end_snap.mass_mt = end_comp.mass_by_snd

    den, temp = end_snap.density, end_snap.temp_c
    end_snap.vcf = vcf_54b(den, temp) if den is not None and temp is not None else None
    return end_snap


def build_sound_ullage_report(session, operation) -> list[TankSoundReportRow]:
    """START and END per-tank figures from soundings/ullage only."""
    slots = active_monitoring_slots(operation)
    readings = sorted(operation.readings, key=lambda r: r.reading_no)
    if not slots or not readings:
        return []

    fuel_active = fuel_grades_active(operation.bunker_info)
    temps_eff, modes_eff = _report_temps_and_modes(readings, slots, fuel_active)
    state = build_monitoring_state(session, operation)
    latest_by_slot = state.get("latest") or {}

    start_baselines: dict[int, TankStartBaseline] = {}
    comps_by_reading: list[tuple] = []

    for reading in readings:
        is_start = is_start_reading(reading.reading_no, reading.label)
        computed = _recalc_reading_report(
            session,
            operation,
            reading,
            slots=slots,
            fuel_active=fuel_active,
            temps_eff=temps_eff,
            modes_eff=modes_eff,
        )
        for idx, comp in computed.items():
            apply_bunkering_mass(
                comp,
                is_start_row=is_start,
                baseline=start_baselines.get(idx) if not is_start else None,
            )
            if is_start:
                start_baselines[idx] = TankStartBaseline(
                    volume_m3=comp.volume_m3,
                    vol_by_snd=comp.vol_by_snd,
                    mass_mt=comp.mass_mt,
                    mass_by_snd=comp.mass_by_snd,
                )
        comps_by_reading.append((reading, computed))

    start_reading, start_comps = comps_by_reading[0]
    rows: list[TankSoundReportRow] = []

    for slot in slots:
        if not slot.tank_id:
            continue
        idx = slot.slot_index
        start_comp = start_comps.get(idx)
        if not start_comp:
            continue

        end_reading = start_reading
        end_comp = start_comp
        for reading, computed in reversed(comps_by_reading):
            comp = computed.get(idx)
            if comp and comp.snd_cm is not None:
                end_reading = reading
                end_comp = comp
                break

        latest_tv = latest_by_slot.get(idx, {})
        end_snap = _finalize_end_snapshot(
            slot,
            end_reading,
            end_comp,
            start_reading,
            latest_tv,
        )

        rows.append(
            TankSoundReportRow(
                tank_id=slot.tank_id,
                grade=slot.grade,
                start=_snapshot_from_comp(start_reading, slot, start_comp),
                end=end_snap,
            )
        )

    return rows
