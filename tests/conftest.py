import shutil
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

XLSM = (
    Path.home()
    / "Desktop/Gaschen Europe/02 Fuel sounding/Bunkering_Monitoring_Final_macr.xlsm"
)

_PROD_DB = ROOT / "data" / "bunkering.db"
_OPS_TABLES = (
    "tank_reading_values",
    "tank_readings",
    "tank_monitoring_slots",
    "bunker_plan_rows",
    "bunker_info",
    "bunkering_operations",
)


@pytest.fixture(scope="session")
def xlsm_path():
    if not XLSM.exists():
        pytest.skip(f"Workbook not found: {XLSM}")
    return XLSM


def _seed_minimal_master(engine) -> None:
    """Fallback when production DB is missing — enough for FO3C calc tests."""
    from app.models import SoundingTableRow, TankCapacity, VesselDefault

    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        session.add(VesselDefault(vessel_name="Test Vessel", imo_number="0000000"))
        session.add(
            TankCapacity(
                tank_id="FO3C",
                grade_group="VLSFO",
                frmin=94.0,
                frmax=100.0,
                vnet_m3=234.5,
                fill_pct=0.95,
                can_bunker=True,
            )
        )
        for snd, ull, vols in (
            (50, 2141, (25.7, 26.6, 27.1, 27.5, 28.0, 28.5, 28.9, 29.4)),
            (100, 2091, (52.8, 54.0, 54.6, 55.2, 55.7, 56.3, 56.9, 57.5)),
            (150, 2041, (84.5, 85.5, 86.0, 86.5, 87.0, 87.5, 88.0, 88.5)),
            (200, 1991, (113.7, 114.6, 115.0, 115.4, 115.9, 116.3, 116.7, 117.2)),
            (250, 1941, (141.2, 142.0, 142.2, 142.5, 143.0, 143.3, 143.8, 144.1)),
        ):
            session.add(
                SoundingTableRow(
                    tank_id="FO3C",
                    snd_cm=snd,
                    ullage_cm=ull,
                    v_tr_m6=vols[0],
                    v_tr_m4=vols[1],
                    v_tr_m3=vols[2],
                    v_tr_m2=vols[3],
                    v_tr_m1=vols[4],
                    v_tr_0=vols[5],
                    v_tr_p1=vols[6],
                    v_tr_p2=vols[7],
                )
            )
        session.commit()
    finally:
        session.close()


def _clear_operations(engine) -> None:
    with engine.begin() as conn:
        for table in _OPS_TABLES:
            conn.execute(text(f"DELETE FROM {table}"))


@pytest.fixture(scope="session")
def _seed_db_path(tmp_path_factory):
    """One seed DB with vessel/tanks/sounding — no operation data."""
    from app.db import engine, init_db, reset_database

    path = tmp_path_factory.mktemp("seed") / "seed.db"
    engine.dispose()
    if _PROD_DB.exists():
        shutil.copy(_PROD_DB, path)
        reset_database(f"sqlite:///{path}")
        from app.db import engine as seed_engine

        _clear_operations(seed_engine)
    else:
        reset_database(f"sqlite:///{path}")
        init_db()
        from app.db import engine as seed_engine

        _seed_minimal_master(seed_engine)
    yield path


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, _seed_db_path):
    """Every test gets a fresh copy of the seed DB (never touches data/bunkering.db)."""
    from app.db import init_db, reset_database

    test_db = tmp_path / "test.db"
    shutil.copy(_seed_db_path, test_db)
    reset_database(f"sqlite:///{test_db}")
    init_db()
    yield
