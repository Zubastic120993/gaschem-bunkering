"""Tank monitoring row calculations."""

from __future__ import annotations

from dataclasses import dataclass

from core.sounding import SoundingRow, volume_from_sounding
from core.vcf import vcf_54b, wcf_56


@dataclass
class TankStartBaseline:
    """Row 1 (START) inventory per tank — old fuel before bunkering."""

    volume_m3: float | None
    vol_by_snd: float | None
    mass_mt: float | None
    mass_by_snd: float | None


def is_start_reading(reading_no: int, label: str | None) -> bool:
    return reading_no == 1 or "START" in (label or "").upper()


def mass_from_volume_vcf(
    volume_m3: float | None, density: float | None, temp_c: float | None
) -> float | None:
    if volume_m3 is None or density is None or temp_c is None:
        return None
    vcf = vcf_54b(density, temp_c)
    wcf = wcf_56(density)
    return volume_m3 * vcf * density * wcf / 1000.0


def bunkering_mass_total(
    volume_now: float | None,
    volume_start: float | None,
    mass_start: float | None,
    density: float | None,
    temp_c: float | None,
    *,
    is_start_row: bool,
) -> float | None:
    """
    START row: total mass of old fuel in tank.
    Later rows: mass_start + mass from volume added since START (ΔV × VCF × ρ).
    """
    if density is None or temp_c is None:
        return None
    if is_start_row:
        return mass_from_volume_vcf(volume_now, density, temp_c)
    if mass_start is None or volume_now is None:
        return None
    if volume_start is None:
        return mass_from_volume_vcf(volume_now, density, temp_c)
    delta = max(0.0, volume_now - volume_start)
    mass_new = mass_from_volume_vcf(delta, density, temp_c) or 0.0
    return mass_start + mass_new


def bunkering_vol_delta_m3(
    volume_now: float | None,
    volume_start: float | None,
    *,
    is_start_row: bool,
) -> float | None:
    """Volume of new fuel since START (m³)."""
    if is_start_row or volume_now is None or volume_start is None:
        return None
    return max(0.0, volume_now - volume_start)


def bunkering_mass_new_mt(
    volume_now: float | None,
    volume_start: float | None,
    density: float | None,
    temp_c: float | None,
    *,
    is_start_row: bool,
) -> float | None:
    delta = bunkering_vol_delta_m3(
        volume_now, volume_start, is_start_row=is_start_row
    )
    if delta is None:
        return None
    return mass_from_volume_vcf(delta, density, temp_c)


def monitoring_tank_calc(
    *,
    volume_m3: float | None,
    vol_by_snd: float | None,
    density: float | None,
    temp_c: float | None,
    is_start_row: bool,
    baseline: TankStartBaseline | None,
) -> dict[str, float | None]:
    """Monitoring log: old fuel at START; later rows add mass from ΔV since START."""
    vol_start = baseline.volume_m3 if baseline else None
    vol_snd_start = baseline.vol_by_snd if baseline else None
    mass_start = baseline.mass_mt if baseline else None
    mass_snd_start = baseline.mass_by_snd if baseline else None

    mass_old = (
        mass_from_volume_vcf(volume_m3, density, temp_c)
        if is_start_row
        else mass_start
    )
    mass_old_snd = (
        mass_from_volume_vcf(vol_by_snd, density, temp_c)
        if is_start_row
        else mass_snd_start
    )

    return {
        "vol_delta_m3": bunkering_vol_delta_m3(
            volume_m3, vol_start, is_start_row=is_start_row
        ),
        "vol_delta_snd_m3": bunkering_vol_delta_m3(
            vol_by_snd, vol_snd_start, is_start_row=is_start_row
        ),
        "mass_old_mt": mass_old,
        "mass_old_snd_mt": mass_old_snd,
        "mass_new_mt": bunkering_mass_new_mt(
            volume_m3, vol_start, density, temp_c, is_start_row=is_start_row
        ),
        "mass_new_snd_mt": bunkering_mass_new_mt(
            vol_by_snd, vol_snd_start, density, temp_c, is_start_row=is_start_row
        ),
        "mass_mt": bunkering_mass_total(
            volume_m3, vol_start, mass_start, density, temp_c, is_start_row=is_start_row
        ),
        "mass_by_snd": bunkering_mass_total(
            vol_by_snd,
            vol_snd_start,
            mass_snd_start,
            density,
            temp_c,
            is_start_row=is_start_row,
        ),
    }


def apply_bunkering_mass(
    comp: TankValueComputed,
    *,
    is_start_row: bool,
    baseline: TankStartBaseline | None,
) -> None:
    fields = monitoring_tank_calc(
        volume_m3=comp.volume_m3,
        vol_by_snd=comp.vol_by_snd,
        density=comp.density,
        temp_c=comp.temp_c,
        is_start_row=is_start_row,
        baseline=baseline,
    )
    comp.mass_mt = fields["mass_mt"]
    comp.mass_by_snd = fields["mass_by_snd"]


@dataclass
class TankValueComputed:
    snd_cm: float | None
    mode: str
    vol_by_snd: float | None
    mass_by_snd: float | None
    temp_c: float | None
    density: float | None
    volume_m3: float | None
    mass_mt: float | None
    overfill: bool
    density_show: bool = False
    density_editable: bool = False


def last_non_empty(values: list[float | None]) -> float | None:
    """Excel LOOKUP(2,1/(range<>""),range)."""
    result = None
    for v in values:
        if v is not None and v != "":
            result = v
    return result


def compute_tank_value(
    snd_cm: float | None,
    mode: str,
    temp_c: float | None,
    density: float | None,
    volume_m3: float | None,
    table: list[SoundingRow] | None,
    trim: float | None,
    default_density: float | None,
    max_planned_fill: float | None,
    prior_temp: float | None,
    default_temp: float | None = None,
) -> TankValueComputed:
    mode_key = (mode or "").strip()
    trim_val = trim if trim is not None else 0.0

    vol_snd = None
    if mode_key and table and snd_cm is not None:
        vol_snd = volume_from_sounding(table, snd_cm, trim_val, mode_key)

    den = density if density is not None else default_density
    temp = temp_c if temp_c is not None else prior_temp
    if temp is None:
        temp = default_temp

    mass_snd = mass_from_volume_vcf(vol_snd, den, temp)
    mass = mass_from_volume_vcf(volume_m3, den, temp)

    overfill = False
    if volume_m3 is not None and max_planned_fill is not None:
        overfill = volume_m3 > max_planned_fill

    return TankValueComputed(
        snd_cm=snd_cm,
        mode=mode_key,
        vol_by_snd=vol_snd,
        mass_by_snd=mass_snd,
        temp_c=temp,
        density=den,
        volume_m3=volume_m3,
        mass_mt=mass,
        overfill=overfill,
    )


def grade_default_density(
    grade: str, hfo_density: float | None, mgo_density: float | None
) -> float | None:
    if grade == "HFO / VLSFO":
        return hfo_density
    if grade == "MGO / MDO":
        return mgo_density
    return None
