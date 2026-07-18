from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DATA_DIR / 'bunkering.db'}"

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def reset_database(database_url: str) -> None:
    """Point the app at a different SQLite file (used by tests)."""
    global engine, DATABASE_URL
    DATABASE_URL = database_url
    engine.dispose()
    engine = create_engine(DATABASE_URL, echo=False)
    SessionLocal.configure(bind=engine)


def _migrate_schema():
    """Lightweight SQLite migrations for existing databases."""
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    cols = set()
    if "tank_capacities" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("tank_capacities")}
    if "tank_capacities" in insp.get_table_names() and "can_bunker" not in cols:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE tank_capacities "
                    "ADD COLUMN can_bunker BOOLEAN NOT NULL DEFAULT 0"
                )
            )
        from app.db import SessionLocal
        from app.models import TankCapacity
        from app.tanks import DEFAULT_BUNKERABLE_TANK_IDS

        session = SessionLocal()
        try:
            for tid in DEFAULT_BUNKERABLE_TANK_IDS:
                cap = session.query(TankCapacity).filter_by(tank_id=tid).first()
                if cap:
                    cap.can_bunker = True
            session.commit()
        finally:
            session.close()

    _migrate_bunker_info_nullable_fuel(insp)
    _migrate_plan_row_included(insp)
    _migrate_bunker_info_date_finish(insp)


def _migrate_bunker_info_date_finish(insp) -> None:
    from sqlalchemy import text

    if "bunker_info" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("bunker_info")}
    if "date_finish" in cols:
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE bunker_info ADD COLUMN date_finish DATE"))


def _migrate_plan_row_included(insp) -> None:
    from sqlalchemy import text

    if "bunker_plan_rows" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("bunker_plan_rows")}
    if "included" in cols:
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE bunker_plan_rows "
                "ADD COLUMN included BOOLEAN NOT NULL DEFAULT 1"
            )
        )


def _migrate_bunker_info_nullable_fuel(insp) -> None:
    """Allow NULL density/temp; clear fuel params when ordered MT is zero."""
    from sqlalchemy import text

    if "bunker_info" not in insp.get_table_names():
        return
    cols = {c["name"]: c for c in insp.get_columns("bunker_info")}
    if "hfo_density" in cols and cols["hfo_density"].get("nullable"):
        with engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE bunker_info SET hfo_density = NULL, hfo_load_temp = NULL "
                    "WHERE hfo_ordered_mt IS NULL OR hfo_ordered_mt <= 0"
                )
            )
            conn.execute(
                text(
                    "UPDATE bunker_info SET mgo_density = NULL, mgo_load_temp = NULL "
                    "WHERE mgo_ordered_mt IS NULL OR mgo_ordered_mt <= 0"
                )
            )
        return

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE bunker_info__new (
                    id INTEGER NOT NULL PRIMARY KEY,
                    operation_id INTEGER NOT NULL UNIQUE,
                    supplier VARCHAR(200) DEFAULT '',
                    bunker_barge VARCHAR(200) DEFAULT '',
                    barge_imo VARCHAR(40) DEFAULT '',
                    port VARCHAR(120) DEFAULT '',
                    berth VARCHAR(120) DEFAULT '',
                    bdn_number VARCHAR(80) DEFAULT '',
                    date_start DATE,
                    hoses_connected TIME,
                    pumping_started TIME,
                    pumping_completed TIME,
                    hoses_disconnected TIME,
                    surveyor VARCHAR(200) DEFAULT '',
                    notes TEXT DEFAULT '',
                    hfo_ordered_mt FLOAT DEFAULT 0,
                    hfo_density FLOAT,
                    hfo_sulphur FLOAT DEFAULT 0,
                    hfo_load_temp FLOAT,
                    mgo_ordered_mt FLOAT DEFAULT 0,
                    mgo_density FLOAT,
                    mgo_sulphur FLOAT DEFAULT 0,
                    mgo_load_temp FLOAT,
                    FOREIGN KEY(operation_id) REFERENCES bunkering_operations (id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO bunker_info__new (
                    id, operation_id, supplier, bunker_barge, barge_imo, port, berth,
                    bdn_number, date_start, hoses_connected, pumping_started,
                    pumping_completed, hoses_disconnected, surveyor, notes,
                    hfo_ordered_mt, hfo_density, hfo_sulphur, hfo_load_temp,
                    mgo_ordered_mt, mgo_density, mgo_sulphur, mgo_load_temp
                )
                SELECT
                    id, operation_id, supplier, bunker_barge, barge_imo, port, berth,
                    bdn_number, date_start, hoses_connected, pumping_started,
                    pumping_completed, hoses_disconnected, surveyor, notes,
                    COALESCE(hfo_ordered_mt, 0),
                    CASE WHEN COALESCE(hfo_ordered_mt, 0) > 0 THEN hfo_density ELSE NULL END,
                    COALESCE(hfo_sulphur, 0),
                    CASE WHEN COALESCE(hfo_ordered_mt, 0) > 0 THEN hfo_load_temp ELSE NULL END,
                    COALESCE(mgo_ordered_mt, 0),
                    CASE WHEN COALESCE(mgo_ordered_mt, 0) > 0 THEN mgo_density ELSE NULL END,
                    COALESCE(mgo_sulphur, 0),
                    CASE WHEN COALESCE(mgo_ordered_mt, 0) > 0 THEN mgo_load_temp ELSE NULL END
                FROM bunker_info
                """
            )
        )
        conn.execute(text("DROP TABLE bunker_info"))
        conn.execute(text("ALTER TABLE bunker_info__new RENAME TO bunker_info"))


def init_db():
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_schema()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
