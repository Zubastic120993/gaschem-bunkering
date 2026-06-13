"""ASTM Table 54B volume correction factor (VCF_54B)."""

from __future__ import annotations

import math


def _alpha_54b(rho: float) -> float:
    """Alpha coefficients per Excel Module1 VCF_54B density bands."""
    if rho <= 770.0:
        return (346.42278 + 0.43884 * rho) / (rho * rho)
    if rho < 778.0:
        return -0.0033612 + 2680.32 / (rho * rho)
    if rho < 839.0:
        return 594.5418 / (rho * rho)
    return (186.9696 + 0.48618 * rho) / (rho * rho)


def vcf_54b(density_15: float, temp_c: float) -> float:
    """
    ASTM MPMS Ch. 11.1 Table 54B — residual / bunker fuel oils.
    Matches Excel Module1 VCF_54B (alpha bands + 6-decimal round).
    """
    if not density_15 or density_15 <= 0:
        return 1.0
    rho = float(density_15)
    dt = float(temp_c) - 15.0
    alpha = _alpha_54b(rho)
    vcf = math.exp(-alpha * dt * (1.0 + 0.8 * alpha * dt))
    return round(vcf, 6)


def vol_at_load_mt(
    ordered_mt: float, density_15: float, load_temp_c: float | None
) -> float:
    """Fuel Grades F28: ordered MT -> m³ at load temperature."""
    if not ordered_mt or not density_15 or load_temp_c is None:
        return 0.0
    vcf = vcf_54b(density_15, load_temp_c)
    return ordered_mt * 1000.0 / (vcf * density_15)
