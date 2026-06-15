"""Summary dashboard calculations (matches Excel Summary sheet)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time


@dataclass
class TankSummaryRow:
    tank_id: str
    grade: str
    plan_bunker_m3: float | None
    obq_m3: float | None
    current_vol_m3: float | None
    bunkered_vol_m3: float | None
    bunkered_mass_mt: float | None
    pct_of_plan: float | None
    avg_speed_m3h: float | None
    last_speed_m3h: float | None
    eta: str | None


@dataclass
class TankSummaryTotals:
    plan_bunker_m3: float | None
    obq_m3: float | None
    current_vol_m3: float | None
    bunkered_vol_m3: float | None
    bunkered_mass_mt: float | None
    pct_of_plan: float | None


@dataclass
class GradeSummaryRow:
    grade: str
    ordered_mt: float | None
    bunkered_by_vol_mt: float | None
    bunkered_by_snd_mt: float | None
    diff_vol_mt: float | None
    diff_snd_mt: float | None
    pct_vol: float | None
    pct_snd: float | None
    density: float | None
    vol_at_load_m3: float | None


@dataclass
class GradeTankTable:
    grade: str
    rows: list[TankSummaryRow]
    totals: TankSummaryTotals | None


@dataclass
class SummaryDashboard:
    by_volume: list[GradeTankTable]
    by_soundings: list[GradeTankTable]
    by_grade: list[GradeSummaryRow]


def _time_to_minutes(t: time | None) -> float | None:
    if t is None:
        return None
    return t.hour * 60 + t.minute + t.second / 60.0


def _elapsed_hours(t0: time | None, t1: time | None) -> float | None:
    m0, m1 = _time_to_minutes(t0), _time_to_minutes(t1)
    if m0 is None or m1 is None:
        return None
    dt = m1 - m0
    if dt <= 0:
        dt += 24 * 60
    if dt <= 0:
        return None
    return dt / 60.0


def _format_time_hhmm(t: time) -> str:
    return f"{t.hour:02d}:{t.minute:02d}"


def _finish_time_hhmm(base: time, hours_ahead: float) -> str:
    """Clock time when bunkering finishes, from latest reading + remaining hours."""
    base_min = _time_to_minutes(base)
    if base_min is None:
        return _format_time_hhmm(base)
    finish_min = (base_min + hours_ahead * 60) % (24 * 60)
    h = int(finish_min // 60)
    m = int(finish_min % 60)
    return f"{h:02d}:{m:02d}"


def _grade_times(readings: list[dict], grade: str) -> tuple[time | None, time | None]:
    """START row time and latest grade time from monitoring readings."""
    start_time: time | None = None
    latest_time: time | None = None
    for rd in readings:
        t = rd.get("vlsfo_time") if grade == "HFO / VLSFO" else rd.get("lsmgo_time")
        if t is None:
            continue
        if rd.get("reading_no") == 1 or "START" in (rd.get("label") or "").upper():
            start_time = t
        latest_time = t
    return start_time, latest_time


def _grade_bunkered_series(
    slots: list[dict],
    plan_by_tank: dict[str, dict],
    readings: list[dict],
    grade: str,
    vol_field: str,
) -> list[tuple[float | None, time | None]]:
    """Total bunkered m³ for a grade at each monitoring reading."""
    grade_slots = [
        s for s in slots if s.get("grade") == grade and s.get("tank_id")
    ]
    series: list[tuple[float | None, time | None]] = []
    for rd in readings:
        grade_time = (
            rd.get("vlsfo_time")
            if grade == "HFO / VLSFO"
            else rd.get("lsmgo_time")
        )
        total = 0.0
        has_data = False
        for slot in grade_slots:
            tv = rd.get("tanks", {}).get(slot.get("slot_index"))
            if not tv:
                continue
            vol = tv.get(vol_field)
            if vol is None:
                continue
            obq = plan_by_tank.get(slot["tank_id"], {}).get("obq_m3") or 0
            total += max(0.0, vol - obq)
            has_data = True
        series.append((total if has_data else None, grade_time))
    return series


def _grade_speeds(
    series: list[tuple[float | None, time | None]],
    *,
    start_time: time | None,
    latest_time: time | None,
) -> tuple[float | None, float | None]:
    """Grade total avg speed (bunkered/elapsed) and last interval speed."""
    points = [(v, t) for v, t in series if v is not None and t is not None]
    if not points:
        return None, None

    latest_total = points[-1][0]
    avg_speed: float | None = None
    elapsed = _elapsed_hours(start_time, latest_time)
    if elapsed and elapsed > 0 and latest_total is not None:
        avg_speed = latest_total / elapsed
    elif latest_total == 0:
        avg_speed = 0.0

    last_speed = None
    if len(points) >= 2:
        (v0, t0), (v1, t1) = points[-2], points[-1]
        dt = _elapsed_hours(t0, t1)
        if dt and dt > 0:
            last_speed = (v1 - v0) / dt

    return avg_speed, last_speed


def _speed_between(v1: float, v0: float, t1: time | None, t0: time | None) -> float | None:
    m1, m0 = _time_to_minutes(t1), _time_to_minutes(t0)
    if m1 is None or m0 is None:
        return None
    dt = m1 - m0
    if dt <= 0:
        dt += 24 * 60
    if dt <= 0:
        return None
    return (v1 - v0) / (dt / 60.0)


def last_non_empty_list(values: list) -> float | None:
    result = None
    for v in values:
        if v is not None:
            result = v
    return result


def _tank_summary_rows(
    slots: list[dict],
    plan_by_tank: dict[str, dict],
    readings: list[dict],
    *,
    vol_field: str,
    mass_field: str,
) -> list[TankSummaryRow]:
    rows: list[TankSummaryRow] = []
    start_masses: dict[int, float | None] = {}

    for slot in slots:
        if not slot.get("tank_id"):
            continue
        tid = slot["tank_id"]
        grade = slot.get("grade", "")
        plan = plan_by_tank.get(tid, {})
        plan_m3 = plan.get("planned_m3")
        obq = plan.get("obq_m3") or 0

        volumes = []
        masses = []
        times = []
        for rd in readings:
            tv = rd.get("tanks", {}).get(slot.get("slot_index"))
            if not tv:
                continue
            vol = tv.get(vol_field)
            mass = tv.get(mass_field)
            if rd.get("reading_no") == 1 or (rd.get("label") or "").upper() == "START":
                start_masses[slot.get("slot_index")] = mass
            if vol is not None:
                volumes.append(vol)
            if mass is not None:
                masses.append(mass)
            t = rd.get("vlsfo_time") if grade == "HFO / VLSFO" else rd.get("lsmgo_time")
            times.append((vol, t, rd.get("reading_no")))

        current_vol = last_non_empty_list(volumes)
        bunkered_vol = (
            max(0.0, (current_vol or 0) - obq) if current_vol is not None else None
        )

        start_mass = start_masses.get(slot.get("slot_index"))
        max_mass = max((m for m in masses if m is not None), default=None)
        bunkered_mass = None
        if max_mass is not None and start_mass is not None:
            bunkered_mass = max(0.0, max_mass - start_mass)

        pct = None
        if plan_m3 and bunkered_vol is not None and plan_m3 > 0:
            pct = bunkered_vol / plan_m3

        speeds = []
        prev = None
        for vol, t, _ in times:
            if vol is None:
                continue
            if prev is not None:
                sp = _speed_between(vol, prev[0], t, prev[1])
                if sp is not None:
                    speeds.append(sp)
            prev = (vol, t)

        avg_speed = sum(speeds) / len(speeds) if speeds else None
        last_speed = speeds[-1] if speeds else None
        latest_time = prev[1] if prev else None

        eta = None
        if plan_m3 and bunkered_vol is not None and latest_time is not None:
            remaining = max(0.0, plan_m3 - bunkered_vol)
            if remaining == 0:
                eta = _format_time_hhmm(latest_time)
            elif last_speed and last_speed > 0:
                eta = _finish_time_hhmm(latest_time, remaining / last_speed)

        rows.append(
            TankSummaryRow(
                tank_id=tid,
                grade=grade,
                plan_bunker_m3=plan_m3,
                obq_m3=obq,
                current_vol_m3=current_vol,
                bunkered_vol_m3=bunkered_vol,
                bunkered_mass_mt=bunkered_mass,
                pct_of_plan=pct,
                avg_speed_m3h=avg_speed,
                last_speed_m3h=last_speed,
                eta=eta,
            )
        )
    return rows


def _tank_summary_totals(rows: list[TankSummaryRow]) -> TankSummaryTotals | None:
    if not rows:
        return None

    def _sum(attr: str) -> float | None:
        vals = [getattr(r, attr) for r in rows if getattr(r, attr) is not None]
        return sum(vals) if vals else None

    plan = _sum("plan_bunker_m3")
    bunkered_vol = _sum("bunkered_vol_m3")
    pct = None
    if plan and bunkered_vol is not None and plan > 0:
        pct = bunkered_vol / plan

    return TankSummaryTotals(
        plan_bunker_m3=plan,
        obq_m3=_sum("obq_m3"),
        current_vol_m3=_sum("current_vol_m3"),
        bunkered_vol_m3=bunkered_vol,
        bunkered_mass_mt=_sum("bunkered_mass_mt"),
        pct_of_plan=pct,
    )


def _grade_summary_rows(
    by_volume: list[TankSummaryRow],
    by_soundings: list[TankSummaryRow],
    *,
    hfo_ordered_mt: float | None,
    mgo_ordered_mt: float | None,
    hfo_density: float | None,
    mgo_density: float | None,
    hfo_vol_at_load: float | None,
    mgo_vol_at_load: float | None,
    hfo_active: bool,
    mgo_active: bool,
) -> list[GradeSummaryRow]:
    def _sum_mass(rows: list[TankSummaryRow], grade: str) -> float | None:
        vals = [
            r.bunkered_mass_mt
            for r in rows
            if r.grade == grade and r.bunkered_mass_mt is not None
        ]
        return sum(vals) if vals else 0.0

    out: list[GradeSummaryRow] = []
    specs = []
    if hfo_active:
        specs.append(
            (
                "HFO / VLSFO",
                hfo_ordered_mt,
                hfo_density,
                hfo_vol_at_load,
            )
        )
    if mgo_active:
        specs.append(
            (
                "MGO / MDO",
                mgo_ordered_mt,
                mgo_density,
                mgo_vol_at_load,
            )
        )

    for grade, ordered, density, vol_load in specs:
        if not ordered or ordered <= 0:
            continue
        bunk_vol = _sum_mass(by_volume, grade)
        bunk_snd = _sum_mass(by_soundings, grade)
        diff_vol = (bunk_vol - ordered) if bunk_vol is not None else None
        diff_snd = (bunk_snd - ordered) if bunk_snd is not None else None
        pct_vol = (bunk_vol / ordered) if bunk_vol is not None and ordered else None
        pct_snd = (bunk_snd / ordered) if bunk_snd is not None and ordered else None
        out.append(
            GradeSummaryRow(
                grade=grade,
                ordered_mt=ordered,
                bunkered_by_vol_mt=bunk_vol,
                bunkered_by_snd_mt=bunk_snd,
                diff_vol_mt=diff_vol,
                diff_snd_mt=diff_snd,
                pct_vol=pct_vol,
                pct_snd=pct_snd,
                density=density,
                vol_at_load_m3=vol_load,
            )
        )
    return out


def _grade_table_order(
    rows: list[TankSummaryRow], *, hfo_active: bool, mgo_active: bool
) -> list[str]:
    grades: list[str] = []
    if hfo_active or any(r.grade == "HFO / VLSFO" for r in rows):
        grades.append("HFO / VLSFO")
    if mgo_active or any(r.grade == "MGO / MDO" for r in rows):
        grades.append("MGO / MDO")
    return grades


def _split_tank_rows_by_grade(
    rows: list[TankSummaryRow], *, hfo_active: bool, mgo_active: bool
) -> list[GradeTankTable]:
    out: list[GradeTankTable] = []
    for grade in _grade_table_order(rows, hfo_active=hfo_active, mgo_active=mgo_active):
        grade_rows = [r for r in rows if r.grade == grade]
        if not grade_rows:
            continue
        out.append(
            GradeTankTable(
                grade=grade,
                rows=grade_rows,
                totals=_tank_summary_totals(grade_rows),
            )
        )
    return out


def compute_summary(
    slots: list[dict],
    plan_by_tank: dict[str, dict],
    readings: list[dict],
) -> list[TankSummaryRow]:
    """Legacy: BY VOLUME tank table only."""
    return _tank_summary_rows(
        slots, plan_by_tank, readings, vol_field="volume_m3", mass_field="mass_mt"
    )


def compute_summary_dashboard(
    slots: list[dict],
    plan_by_tank: dict[str, dict],
    readings: list[dict],
    *,
    hfo_ordered_mt: float | None = None,
    mgo_ordered_mt: float | None = None,
    hfo_density: float | None = None,
    mgo_density: float | None = None,
    hfo_vol_at_load: float | None = None,
    mgo_vol_at_load: float | None = None,
    hfo_active: bool = True,
    mgo_active: bool = True,
) -> SummaryDashboard:
    by_volume_all = _tank_summary_rows(
        slots, plan_by_tank, readings, vol_field="volume_m3", mass_field="mass_mt"
    )
    by_soundings_all = _tank_summary_rows(
        slots,
        plan_by_tank,
        readings,
        vol_field="vol_by_snd",
        mass_field="mass_by_snd",
    )
    return SummaryDashboard(
        by_volume=_split_tank_rows_by_grade(
            by_volume_all, hfo_active=hfo_active, mgo_active=mgo_active
        ),
        by_soundings=_split_tank_rows_by_grade(
            by_soundings_all, hfo_active=hfo_active, mgo_active=mgo_active
        ),
        by_grade=_grade_summary_rows(
            by_volume_all,
            by_soundings_all,
            hfo_ordered_mt=hfo_ordered_mt,
            mgo_ordered_mt=mgo_ordered_mt,
            hfo_density=hfo_density,
            mgo_density=mgo_density,
            hfo_vol_at_load=hfo_vol_at_load,
            mgo_vol_at_load=mgo_vol_at_load,
            hfo_active=hfo_active,
            mgo_active=mgo_active,
        ),
    )
