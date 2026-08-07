"""ASTM Table 54B volume correction factor (VCF_54B)."""

from __future__ import annotations

from marine_calc import vcf_54b as _vcf_54b_marine_calc


def vcf_54b(density_15: float, temp_c: float) -> float:
    """
    ASTM MPMS Ch. 11.1 Table 54B — residual / bunker fuel oils.
    Matches Excel Module1 VCF_54B (alpha bands + 6-decimal round).

    Formula itself lives in the shared marine-calc package
    (https://github.com/Zubastic120993/marine-calc); this wrapper keeps the
    density<=0 guard and 6-decimal rounding this project's callers rely on.
    """
    if not density_15 or density_15 <= 0:
        return 1.0
    vcf = _vcf_54b_marine_calc(float(density_15), float(temp_c))
    return round(vcf, 6)


def vol_at_load_mt(
    ordered_mt: float, density_15: float, load_temp_c: float | None
) -> float:
    """Fuel Grades F28: ordered MT -> m³ at load temperature."""
    if not ordered_mt or not density_15 or load_temp_c is None:
        return 0.0
    vcf = vcf_54b(density_15, load_temp_c)
    return ordered_mt * 1000.0 / (vcf * density_15)
