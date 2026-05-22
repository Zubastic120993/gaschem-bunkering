"""Monitoring mass matches Excel Tank Monitoring (VCF_54B)."""

import pytest

from core.monitoring import (
    TankStartBaseline,
    apply_bunkering_mass,
    compute_tank_value,
    mass_from_volume_vcf,
    monitoring_tank_calc,
)
from core.vcf import vcf_54b


def test_mass_matches_excel_row9_fo3c():
    """Excel I9: H9=2.6, J9=41, K9=965.9 -> Mass by Snd with VCF."""
    hfo_vol_snd = 2.6
    temp = 41.0
    density = 965.9
    vcf = vcf_54b(density, temp)
    expected = hfo_vol_snd * vcf * density / 1000.0

    comp = compute_tank_value(
        snd_cm=None,
        mode="",
        temp_c=temp,
        density=density,
        volume_m3=hfo_vol_snd,
        table=None,
        trim=-0.8,
        default_density=None,
        max_planned_fill=None,
        prior_temp=None,
        default_temp=45.0,
    )
    assert comp.mass_mt == pytest.approx(expected, rel=0.002)
    assert comp.mass_mt == pytest.approx(2.465146371459462, rel=0.002)


def test_bunkering_mass_is_old_plus_delta_volume():
    """After START: mass = mass_old + VCF×ρ×(V_now − V_start)."""
    temp = 40.0
    density = 940.0
    baseline = TankStartBaseline(
        volume_m3=10.0,
        vol_by_snd=10.0,
        mass_mt=mass_from_volume_vcf(10.0, density, temp),
        mass_by_snd=mass_from_volume_vcf(10.0, density, temp),
    )
    comp = compute_tank_value(
        snd_cm=200.0,
        mode="Sounding",
        temp_c=temp,
        density=density,
        volume_m3=50.0,
        table=None,
        trim=0.0,
        default_density=density,
        max_planned_fill=None,
        prior_temp=None,
        default_temp=temp,
    )
    apply_bunkering_mass(comp, is_start_row=False, baseline=baseline)
    mass_new = mass_from_volume_vcf(40.0, density, temp)
    assert comp.mass_mt == pytest.approx(baseline.mass_mt + mass_new, rel=1e-6)

    fields = monitoring_tank_calc(
        volume_m3=50.0,
        vol_by_snd=comp.vol_by_snd,
        density=density,
        temp_c=temp,
        is_start_row=False,
        baseline=baseline,
    )
    assert fields["vol_delta_m3"] == pytest.approx(40.0)
    assert fields["mass_new_mt"] == pytest.approx(mass_new, rel=1e-6)
    assert fields["mass_mt"] == pytest.approx(baseline.mass_mt + mass_new, rel=1e-6)


def test_mass_without_temp_is_empty():
    comp = compute_tank_value(
        snd_cm=None,
        mode="Sounding",
        temp_c=None,
        density=965.9,
        volume_m3=2.6,
        table=None,
        trim=0.0,
        default_density=965.9,
        max_planned_fill=None,
        prior_temp=None,
        default_temp=None,
    )
    assert comp.mass_mt is None
