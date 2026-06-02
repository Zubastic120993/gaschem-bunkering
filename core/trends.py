"""Tank filling trends over monitoring time (for charts)."""

from __future__ import annotations

from datetime import time

from app.bunker_fuel import FuelGradesActive
from core.summary import _grade_bunkered_series, _grade_speeds, _grade_times

SPEED_AVG_COLOR = "#1e5a8a"
SPEED_LAST_COLOR = "#c45c26"


def _norm_slots(slots: list) -> list[dict]:
    out: list[dict] = []
    for slot in slots:
        if isinstance(slot, dict):
            out.append(slot)
        else:
            out.append(
                {
                    "tank_id": slot.tank_id,
                    "grade": slot.grade,
                    "slot_index": slot.slot_index,
                }
            )
    return out


def _norm_plan(plan_by_tank: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for tid, plan in plan_by_tank.items():
        if isinstance(plan, dict):
            out[tid] = plan
        else:
            out[tid] = {
                "planned_m3": plan.planned_m3,
                "obq_m3": plan.obq_m3,
            }
    return out


def _grade_order(fuel_active: FuelGradesActive) -> list[str]:
    order: list[str] = []
    if fuel_active.hfo:
        order.append("HFO / VLSFO")
    if fuel_active.mgo:
        order.append("MGO / MDO")
    return order


TANK_CHART_COLORS = [
    "#1e5a8a",
    "#c45c26",
    "#2a7a4b",
    "#6b4c9a",
    "#b8860b",
]


def _time_minutes(t: time | None) -> int | None:
    if t is None:
        return None
    return t.hour * 60 + t.minute


def _time_label(t: time | None) -> str | None:
    if t is None:
        return None
    return t.strftime("%H:%M")


def _is_start_reading(reading: dict) -> bool:
    return reading.get("reading_no") == 1 or "START" in (
        reading.get("label") or ""
    ).upper()


def _grade_time(reading: dict, grade: str) -> time | None:
    if "HFO" in grade:
        return reading.get("vlsfo_time")
    if "MGO" in grade or "MDO" in grade:
        return reading.get("lsmgo_time")
    return None


def _grade_active(grade: str, fuel_active: FuelGradesActive) -> bool:
    if "HFO" in grade:
        return bool(fuel_active.hfo)
    if "MGO" in grade or "MDO" in grade:
        return bool(fuel_active.mgo)
    return False


def _etas_by_grade(summary, *, summary_attr: str = "by_volume") -> dict[str, dict[str, str]]:
    if summary is None:
        return {}
    out: dict[str, dict[str, str]] = {}
    for table in getattr(summary, summary_attr, []) or []:
        grade = table.grade
        out[grade] = {
            row.tank_id: row.eta
            for row in table.rows
            if row.tank_id and row.eta
        }
    return out


def _clock_minutes(hhmm: str) -> int | None:
    parts = hhmm.strip().split(":")
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]) * 60 + int(parts[1])
    except ValueError:
        return None


def _apply_timeline_x(points: list[dict]) -> None:
    """Add monotonic timeline x (minutes) so the chart axis is time-proportional."""
    if not points:
        return
    day_offset = 0
    prev_clock = points[0]["minutes"]
    points[0]["x"] = prev_clock
    for p in points[1:]:
        clock = p["minutes"]
        if clock < prev_clock:
            day_offset += 24 * 60
        p["x"] = clock + day_offset
        prev_clock = clock


def _eta_timeline_x(eta_hhmm: str, last_x: float) -> int | None:
    """ETA position on the same timeline as reading points."""
    clock = _clock_minutes(eta_hhmm)
    if clock is None:
        return None
    x = float(clock)
    while x <= last_x:
        x += 24 * 60
    return int(x)


def _build_grade_timeline_x(readings: list[dict], grade: str) -> dict[int, int]:
    """Map grade reading clock minutes -> shared timeline x for one grade."""
    anchors: list[dict] = []
    for reading in readings:
        t = _grade_time(reading, grade)
        if t is None:
            continue
        t_label = _time_label(t)
        t_min = _time_minutes(t)
        if t_label is None or t_min is None:
            continue
        anchors.append({"time": t_label, "minutes": t_min})
    if not anchors:
        return {}
    anchors.sort(key=lambda p: p["minutes"])
    _apply_timeline_x(anchors)
    return {a["minutes"]: a["x"] for a in anchors}


def _assign_timeline_x(points: list[dict], timeline_x: dict[int, int]) -> None:
    for point in points:
        x = timeline_x.get(point["minutes"])
        if x is not None:
            point["x"] = x


def _grade_time_column_label(grade: str) -> str:
    if "HFO" in grade:
        return "VLSFO Time"
    if "MGO" in grade or "MDO" in grade:
        return "LSMGO Time"
    return "Monitoring time"


def _build_grades_for_source(
    *,
    slots: list,
    readings: list[dict],
    plan_by_tank: dict,
    fuel_active: FuelGradesActive,
    vol_field: str,
    etas_by_grade: dict[str, dict[str, str]],
) -> list[dict]:
    slots_n = _norm_slots(slots)
    grade_order = _grade_order(fuel_active)
    grades_out: list[dict] = []
    for grade in grade_order:
        if not _grade_active(grade, fuel_active):
            continue
        grade_slots = [
            s for s in slots_n if s.get("grade") == grade and s.get("tank_id")
        ]
        if not grade_slots:
            continue

        timeline_x = _build_grade_timeline_x(readings, grade)
        tanks_out: list[dict] = []

        for color_idx, slot in enumerate(grade_slots):
            tid = slot["tank_id"]
            plan = plan_by_tank.get(tid)
            if isinstance(plan, dict):
                planned_m3 = plan.get("planned_m3")
                obq = plan.get("obq_m3") if plan.get("obq_m3") is not None else 0
            else:
                planned_m3 = plan.planned_m3 if plan else None
                obq = (plan.obq_m3 if plan and plan.obq_m3 is not None else 0) or 0
            obq = obq or 0
            points: list[dict] = []

            for reading in readings:
                is_start = _is_start_reading(reading)
                t = _grade_time(reading, grade)
                if t is None and not (is_start and _grade_active(grade, fuel_active)):
                    continue
                if t is None:
                    continue

                tv = reading.get("tanks", {}).get(slot["slot_index"], {})
                vol = tv.get(vol_field)
                if vol is None:
                    continue

                bunkered = max(0.0, float(vol) - obq)
                pct = None
                if planned_m3 and planned_m3 > 0:
                    pct = min(100.0, bunkered / planned_m3 * 100.0)

                t_label = _time_label(t)
                t_min = _time_minutes(t)
                if t_label is None or t_min is None:
                    continue

                points.append(
                    {
                        "time": t_label,
                        "minutes": t_min,
                        "m3": round(bunkered, 3),
                        "pct": round(pct, 2) if pct is not None else None,
                    }
                )

            if not points:
                continue

            points.sort(key=lambda p: p["minutes"])
            _assign_timeline_x(points, timeline_x)
            tank_entry: dict = {
                "tank_id": tid,
                "color": TANK_CHART_COLORS[color_idx % len(TANK_CHART_COLORS)],
                "planned_m3": planned_m3,
                "points": points,
            }
            eta_str = etas_by_grade.get(grade, {}).get(tid)
            last_x = points[-1]["x"]
            if (
                eta_str
                and planned_m3
                and planned_m3 > 0
                and points[-1]["m3"] < planned_m3 - 1e-6
            ):
                eta_x = _eta_timeline_x(eta_str, last_x)
                if eta_x is not None and eta_x > last_x:
                    tank_entry["eta"] = eta_str
                    tank_entry["eta_x"] = eta_x
                    tank_entry["target_m3"] = round(planned_m3, 3)
                    tank_entry["target_pct"] = 100.0
            tanks_out.append(tank_entry)

        grades_out.append(
            {
                "grade": grade,
                "time_label": _grade_time_column_label(grade),
                "tanks": tanks_out,
            }
        )

    return grades_out


def _build_speed_grades_for_source(
    *,
    slots: list,
    readings: list[dict],
    plan_by_tank: dict,
    fuel_active: FuelGradesActive,
    vol_field: str,
) -> list[dict]:
    """Grade total avg / last speed (m³/h) at each monitoring reading."""
    slots_n = _norm_slots(slots)
    plan_n = _norm_plan(plan_by_tank)
    speeds_out: list[dict] = []

    for grade in _grade_order(fuel_active):
        if not _grade_active(grade, fuel_active):
            continue
        if not any(s.get("grade") == grade and s.get("tank_id") for s in slots_n):
            continue

        timeline_x = _build_grade_timeline_x(readings, grade)
        points: list[dict] = []
        for i in range(len(readings)):
            prefix = readings[: i + 1]
            reading = readings[i]
            t = _grade_time(reading, grade)
            if t is None:
                continue

            start_time, latest_time = _grade_times(prefix, grade)
            if latest_time is None:
                continue

            series = _grade_bunkered_series(slots_n, plan_n, prefix, grade, vol_field)
            avg_speed, last_speed = _grade_speeds(
                series,
                start_time=start_time,
                latest_time=latest_time,
            )
            if avg_speed is None and last_speed is None:
                continue

            t_label = _time_label(t)
            t_min = _time_minutes(t)
            if t_label is None or t_min is None:
                continue

            points.append(
                {
                    "time": t_label,
                    "minutes": t_min,
                    "avg_speed_m3h": round(avg_speed, 2)
                    if avg_speed is not None
                    else None,
                    "last_speed_m3h": round(last_speed, 2)
                    if last_speed is not None
                    else None,
                }
            )

        if points:
            points.sort(key=lambda p: p["minutes"])
            _assign_timeline_x(points, timeline_x)

        speeds_out.append(
            {
                "grade": grade,
                "time_label": _grade_time_column_label(grade),
                "points": points,
            }
        )

    return speeds_out


def build_trends_data(
    *,
    slots: list,
    readings: list[dict],
    plan_by_tank: dict,
    fuel_active: FuelGradesActive,
    summary=None,
) -> dict:
    """Build per-grade time series for tank fill % and m³ (volume and soundings)."""
    common = {
        "slots": slots,
        "readings": readings,
        "plan_by_tank": plan_by_tank,
        "fuel_active": fuel_active,
    }
    return {
        "by_volume": {
            "label": "By volume",
            "grades": _build_grades_for_source(
                **common,
                vol_field="volume_m3",
                etas_by_grade=_etas_by_grade(summary, summary_attr="by_volume"),
            ),
            "speeds": _build_speed_grades_for_source(
                **common,
                vol_field="volume_m3",
            ),
        },
        "by_soundings": {
            "label": "By soundings",
            "grades": _build_grades_for_source(
                **common,
                vol_field="vol_by_snd",
                etas_by_grade=_etas_by_grade(summary, summary_attr="by_soundings"),
            ),
            "speeds": _build_speed_grades_for_source(
                **common,
                vol_field="vol_by_snd",
            ),
        },
    }
