import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

XLSM = (
    Path.home()
    / "Desktop/Gaschen Europe/02 Fuel sounding/Bunkering_Monitoring_Final_macr.xlsm"
)


@pytest.fixture(scope="session")
def xlsm_path():
    if not XLSM.exists():
        pytest.skip(f"Workbook not found: {XLSM}")
    return XLSM
