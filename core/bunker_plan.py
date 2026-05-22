"""Bunker plan calculations."""

from __future__ import annotations

from dataclasses import dataclass

from core.sounding import SoundingRow, sounding_from_volume, rows_from_db, tank_supports_ullage
from core.vcf import vol_at_load_mt


@dataclass
class PlanRowInput:
    sequence: int
    tank_id: str
    fill_pct: float | None
    grade: str
    obq_m3: float | None
    included: bool = True


@dataclass
class PlanRowComputed:
    sequence: int
    tank_id: str
    fill_pct: float | None
    grade: str
    obq_m3: float | None
    included: bool
    vol_at_max_m3: float | None
    available_m3: float | None
    planned_m3: float | None
    final_fill_pct: float | None
    expected_snd_cm: float | None
    expected_ull_cm: float | None


def tank_grade(tank_id: str) -> str:
    if tank_id in ("FO3C", "FO1P", "FO1S", "FOV1", "FOV2", "FOL1", "FOL2"):
        return "HFO / VLSFO"
    if tank_id in ("GOV1", "GOV2", "GO2C"):
        return "MGO / MDO"
    return ""


def lookup_vnet(tank_id: str, capacities: dict) -> float | None:
    cap = capacities.get(tank_id)
    if cap is None:
        return None
    return cap.get("vnet_m3")


def compute_plan_rows(
    rows: list[PlanRowInput],
    capacities: dict[str, dict],
    hfo_vol_at_load: float,
    mgo_vol_at_load: float,
    sounding_tables: dict[str, list[SoundingRow]] | None = None,
) -> list[PlanRowComputed]:
    """Compute bunker plan row fields (mirrors Excel H44 logic)."""
    computed: list[PlanRowComputed] = []
    vol_at_max: dict[int, float] = {}
    grades: dict[int, str] = {}

    for row in rows:
        if not row.tank_id:
            computed.append(
                PlanRowComputed(
                    sequence=row.sequence,
                    tank_id="",
                    fill_pct=row.fill_pct,
                    grade=row.grade,
                    obq_m3=row.obq_m3,
                    included=row.included,
                    vol_at_max_m3=None,
                    available_m3=None,
                    planned_m3=None,
                    final_fill_pct=None,
                    expected_snd_cm=None,
                    expected_ull_cm=None,
                )
            )
            continue

        cap = capacities.get(row.tank_id, {})
        vnet = cap.get("vnet_m3", 0) or 0
        fill = row.fill_pct if row.fill_pct is not None else cap.get("fill_pct", 0.95)
        grade = row.grade or tank_grade(row.tank_id)
        vmax = vnet * fill
        obq = row.obq_m3 or 0
        vol_at_max[row.sequence] = vmax
        grades[row.sequence] = grade

    hfo_obq_sum = sum(
        (r.obq_m3 or 0)
        for r in rows
        if r.tank_id
        and r.included
        and (r.grade or tank_grade(r.tank_id)) == "HFO / VLSFO"
    )
    mgo_obq_sum = sum(
        (r.obq_m3 or 0)
        for r in rows
        if r.tank_id
        and r.included
        and (r.grade or tank_grade(r.tank_id)) == "MGO / MDO"
    )
    hfo_vmax_sum = sum(
        vol_at_max.get(r.sequence, 0)
        for r in rows
        if r.tank_id and r.included and grades.get(r.sequence) == "HFO / VLSFO"
    )
    mgo_vmax_sum = sum(
        vol_at_max.get(r.sequence, 0)
        for r in rows
        if r.tank_id and r.included and grades.get(r.sequence) == "MGO / MDO"
    )

    for row in rows:
        if not row.tank_id:
            computed.append(
                PlanRowComputed(
                    sequence=row.sequence,
                    tank_id="",
                    fill_pct=row.fill_pct,
                    grade=row.grade,
                    obq_m3=row.obq_m3,
                    included=row.included,
                    vol_at_max_m3=None,
                    available_m3=None,
                    planned_m3=None,
                    final_fill_pct=None,
                    expected_snd_cm=None,
                    expected_ull_cm=None,
                )
            )
            continue

        cap = capacities.get(row.tank_id, {})
        vnet = cap.get("vnet_m3", 0) or 0
        fill = row.fill_pct if row.fill_pct is not None else cap.get("fill_pct", 0.95)
        grade = row.grade or tank_grade(row.tank_id)
        vmax = vnet * fill
        obq = row.obq_m3 or 0
        available = vmax - obq

        planned = None
        if row.included:
            if grade == "HFO / VLSFO" and hfo_vmax_sum > 0:
                planned = (hfo_vol_at_load + hfo_obq_sum) / hfo_vmax_sum * vmax - obq
            elif grade == "MGO / MDO" and mgo_vmax_sum > 0:
                planned = (mgo_vol_at_load + mgo_obq_sum) / mgo_vmax_sum * vmax - obq

            if planned is not None:
                planned = max(0.0, planned)

        final_pct = None
        if row.included and vmax and planned is not None:
            final_pct = (obq + planned) / vmax

        exp_snd = exp_ull = None
        if (
            row.included
            and sounding_tables
            and row.tank_id in sounding_tables
            and planned is not None
        ):
            target = obq + planned
            table = sounding_tables[row.tank_id]
            exp_snd = sounding_from_volume(table, target, 0.0, "Sounding")
            exp_ull = None
            if tank_supports_ullage(row.tank_id):
                exp_ull = sounding_from_volume(table, target, 0.0, "Ullage")
            if exp_snd is not None:
                exp_snd = round(exp_snd)
            if exp_ull is not None:
                exp_ull = round(exp_ull)

        computed.append(
            PlanRowComputed(
                sequence=row.sequence,
                tank_id=row.tank_id,
                fill_pct=fill,
                grade=grade,
                obq_m3=obq,
                included=row.included,
                vol_at_max_m3=vmax,
                available_m3=available,
                planned_m3=planned,
                final_fill_pct=final_pct,
                expected_snd_cm=exp_snd,
                expected_ull_cm=exp_ull,
            )
        )

    return computed


def build_capacities_dict(db_caps) -> dict[str, dict]:
    return {
        c.tank_id: {
            "vnet_m3": c.vnet_m3,
            "fill_pct": c.fill_pct,
            "density_tm3": c.density_tm3,
            "grade_group": c.grade_group,
        }
        for c in db_caps
    }


def load_sounding_tables(session, tank_ids: list[str]) -> dict[str, list[SoundingRow]]:
    from app.models import SoundingTableRow

    out = {}
    for tid in tank_ids:
        if not tid:
            continue
        db_rows = (
            session.query(SoundingTableRow)
            .filter_by(tank_id=tid)
            .order_by(SoundingTableRow.snd_cm)
            .all()
        )
        if db_rows:
            out[tid] = rows_from_db(db_rows)
    return out
