import pytest

from core.vcf import vcf_54b, vol_at_load_mt

EXCEL_G28 = 0.9779988172041171
EXCEL_F28 = 696.1675738792713


def test_vcf_54b_matches_excel_hfo():
    assert vcf_54b(940, 45) == pytest.approx(EXCEL_G28, rel=0.002)


def test_vol_at_load_matches_excel():
    assert vol_at_load_mt(640, 940, 45) == pytest.approx(EXCEL_F28, rel=0.002)
