import openpyxl
import pytest

from core.sounding import SoundingRow, sounding_from_volume, volume_from_sounding

TRIM_BREAKS = [-6, -4, -3, -2, -1, 0, 1, 2]

SOUNDING_SECTIONS = [
    ("FO3C", 7, 61),
    ("FO1P", 66, 138),
    ("FO1S", 144, 216),
    ("GO2C", 222, 276),
    ("GOV1", 282, 350),
]


def load_table(ws, start, end) -> list[SoundingRow]:
    rows = []
    for r in range(start, end + 1):
        snd = ws.cell(r, 1).value
        if snd is None:
            continue
        rows.append(
            SoundingRow(
                snd_cm=float(snd),
                ullage_cm=float(ws.cell(r, 2).value or 0),
                volumes=[ws.cell(r, c).value for c in range(3, 11)],
            )
        )
    return rows


@pytest.fixture(scope="module")
def workbook_tables(xlsm_path):
    wb = openpyxl.load_workbook(xlsm_path, data_only=True)
    ws = wb["Sounding Tables"]
    tables = {}
    for tank_id, start, end in SOUNDING_SECTIONS:
        tables[tank_id] = load_table(ws, start, end)
    wb.close()
    return tables


@pytest.mark.parametrize("tank_id,snd,trim", [
    ("FO3C", 100, 0),
    ("FO3C", 250, -2),
    ("FO1P", 500, 1),
    ("FO1S", 300, 0),
    ("GO2C", 200, -1),
    ("GOV1", 50, 0),
])
def test_volume_from_sounding_reasonable(workbook_tables, tank_id, snd, trim):
    table = workbook_tables[tank_id]
    vol = volume_from_sounding(table, snd, trim, "Sounding")
    assert vol is not None
    assert vol > 0


def test_fo3c_specific_point(workbook_tables):
    table = workbook_tables["FO3C"]
    vol = volume_from_sounding(table, 100, 0, "Sounding")
    assert vol == pytest.approx(50, rel=0.5)  # sanity: mid-range volume


def test_sounding_from_volume_ullage_in_ullage_range(workbook_tables):
    """Inverse ullage must search ullage cm keys, not sounding cm (was ~0 before fix)."""
    table = workbook_tables["FO3C"]
    vol = volume_from_sounding(table, 100, 0, "Sounding")
    assert vol is not None
    ull = sounding_from_volume(table, vol, 0, "Ullage")
    assert ull is not None
    assert ull > 1000  # FO3C ullage readings are ~1650–2190 cm
    back = volume_from_sounding(table, ull, 0, "Ullage")
    assert back == pytest.approx(vol, rel=0.05)


def test_ullage_bracket_fo1p_full_tank_volume(workbook_tables):
    """High ullage readings must not map to full-tank volume (regression)."""
    table = workbook_tables["FO1P"]
    assert volume_from_sounding(table, 1429, 0, "Ullage") == pytest.approx(1.3, abs=0.5)
    vol = volume_from_sounding(table, 763, 0, "Ullage")
    assert vol == pytest.approx(241.2, rel=0.02)
    ull = sounding_from_volume(table, 241.031, 0, "Ullage")
    assert ull == pytest.approx(763, abs=3)
    back = volume_from_sounding(table, ull, 0, "Ullage")
    assert back == pytest.approx(241.031, rel=0.02)
