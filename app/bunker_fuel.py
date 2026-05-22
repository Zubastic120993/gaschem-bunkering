"""Bunker Info fuel grade parsing and derived metrics."""

from __future__ import annotations

from dataclasses import dataclass

from core.vcf import vcf_54b, vol_at_load_mt

HFO_GRADE_LABEL = "HFO / VLSFO"
MGO_GRADE_LABEL = "MGO / MDO"


@dataclass
class FuelGradesActive:
    hfo: bool
    mgo: bool


@dataclass
class FuelGradeView:
    ordered_mt: float
    density: float | None
    load_temp: float | None
    vcf: float | None
    vol_at_load: float | None

    @property
    def ordered_display(self) -> str:
        return "" if not grade_is_ordered(self.ordered_mt) else _fmt(self.ordered_mt, 3)

    @property
    def density_display(self) -> str:
        if not grade_is_ordered(self.ordered_mt) or self.density is None:
            return ""
        return _fmt(self.density, 1)

    @property
    def temp_display(self) -> str:
        if not grade_is_ordered(self.ordered_mt) or self.load_temp is None:
            return ""
        return _fmt(self.load_temp, 1)

    @property
    def vcf_display(self) -> str:
        if self.vcf is None:
            return ""
        return f"{self.vcf:.6f}"

    @property
    def vol_display(self) -> str:
        if self.vol_at_load is None:
            return ""
        return f"{self.vol_at_load:.3f}"


def _fmt(value: float, decimals: int) -> str:
    return f"{value:.{decimals}f}".rstrip("0").rstrip(".") or "0"


def grade_is_ordered(ordered_mt: float | None) -> bool:
    return ordered_mt is not None and ordered_mt > 0


def parse_ordered_mt(raw) -> float:
    if raw is None or str(raw).strip() == "":
        return 0.0
    return float(raw)


def parse_optional_float(raw) -> float | None:
    if raw is None or str(raw).strip() == "":
        return None
    return float(raw)


def fuel_metrics(
    ordered_mt: float,
    density: float | None,
    load_temp: float | None,
) -> tuple[float | None, float | None]:
    if not grade_is_ordered(ordered_mt):
        return None, None
    if density is None or load_temp is None:
        return None, None
    return vcf_54b(density, load_temp), vol_at_load_mt(ordered_mt, density, load_temp)


def fuel_grade_view(ordered_mt: float, density: float | None, load_temp: float | None) -> FuelGradeView:
    vcf, vol = fuel_metrics(ordered_mt, density, load_temp)
    return FuelGradeView(
        ordered_mt=ordered_mt,
        density=density if grade_is_ordered(ordered_mt) else None,
        load_temp=load_temp if grade_is_ordered(ordered_mt) else None,
        vcf=vcf,
        vol_at_load=vol,
    )


def apply_fuel_grade_from_form(info, prefix: str, form) -> None:
    """prefix: hfo or mgo — field names {prefix}_ordered_mt, etc."""
    mt = parse_ordered_mt(form.get(f"{prefix}_ordered_mt"))
    setattr(info, f"{prefix}_ordered_mt", mt)
    if not grade_is_ordered(mt):
        setattr(info, f"{prefix}_density", None)
        setattr(info, f"{prefix}_load_temp", None)
    else:
        setattr(info, f"{prefix}_density", parse_optional_float(form.get(f"{prefix}_density")))
        setattr(info, f"{prefix}_load_temp", parse_optional_float(form.get(f"{prefix}_load_temp")))


def fuel_grades_active(info) -> FuelGradesActive:
    return FuelGradesActive(
        hfo=grade_is_ordered(getattr(info, "hfo_ordered_mt", 0)),
        mgo=grade_is_ordered(getattr(info, "mgo_ordered_mt", 0)),
    )


def is_hfo_grade(grade: str) -> bool:
    if not grade:
        return False
    g = grade.upper()
    return "HFO" in g or "VLSFO" in g


def is_mgo_grade(grade: str) -> bool:
    if not grade:
        return False
    g = grade.upper()
    return "MGO" in g or "MDO" in g or "LSMGO" in g


def tank_capacity_matches_active(cap, active: FuelGradesActive) -> bool:
    if cap.grade_group == "LSMGO":
        return active.mgo
    return active.hfo


def slot_matches_active(grade: str, active: FuelGradesActive) -> bool:
    if is_mgo_grade(grade):
        return active.mgo
    if is_hfo_grade(grade):
        return active.hfo
    return False


def vol_at_load_for_grade(info, prefix: str, active: FuelGradesActive) -> float:
    if prefix == "hfo":
        if not active.hfo:
            return 0.0
        return vol_at_load_mt(
            info.hfo_ordered_mt, info.hfo_density, info.hfo_load_temp
        )
    if not active.mgo:
        return 0.0
    return vol_at_load_mt(
        info.mgo_ordered_mt, info.mgo_density, info.mgo_load_temp
    )


def fuel_metrics_from_form(data: dict, prefix: str) -> tuple[float | None, float | None]:
    mt = parse_ordered_mt(data.get(f"{prefix}_ordered_mt"))
    density = parse_optional_float(data.get(f"{prefix}_density"))
    temp = parse_optional_float(data.get(f"{prefix}_load_temp"))
    if not grade_is_ordered(mt):
        return None, None
    return fuel_metrics(mt, density, temp)
