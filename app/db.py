from pathlib import Path

from sqlalchemy import create_engine, inspect, text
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


def _table_names() -> set[str]:
    return set(inspect(engine).get_table_names())


def _column_names(table: str) -> set[str]:
    if table not in _table_names():
        return set()
    return {c["name"] for c in inspect(engine).get_columns(table)}


def _add_column_if_missing(table: str, column: str, ddl: str) -> None:
    """Additive-only migration: ALTER TABLE … ADD COLUMN when missing."""
    if table not in _table_names():
        return
    if column in _column_names(table):
        return
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))


def _migrate_schema():
    """Lightweight SQLite migrations — additive ALTER / data fixes only (no table rebuilds)."""
    _migrate_tank_can_bunker()
    _migrate_plan_row_included()
    _migrate_bunker_info_date_finish()
    _migrate_bunker_info_clear_unused_fuel()


def _migrate_tank_can_bunker() -> None:
    if "tank_capacities" not in _table_names():
        return
    if "can_bunker" in _column_names("tank_capacities"):
        return
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE tank_capacities "
                "ADD COLUMN can_bunker BOOLEAN NOT NULL DEFAULT 0"
            )
        )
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


def _migrate_bunker_info_date_finish() -> None:
    _add_column_if_missing("bunker_info", "date_finish", "date_finish DATE")


def _migrate_plan_row_included() -> None:
    _add_column_if_missing(
        "bunker_plan_rows",
        "included",
        "included BOOLEAN NOT NULL DEFAULT 1",
    )


def _migrate_bunker_info_clear_unused_fuel() -> None:
    """Clear density/temp when ordered MT is zero (no schema rebuild)."""
    if "bunker_info" not in _table_names():
        return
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


def init_db():
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_schema()


def get_session():
    """Return the request-scoped SQLAlchemy session (one per Flask app context)."""
    from flask import g

    session = getattr(g, "db_session", None)
    if session is None:
        session = SessionLocal()
        g.db_session = session
    return session


def close_session(exception=None) -> None:
    """Close the request-scoped session; rollback if the request failed."""
    from flask import g

    session = g.pop("db_session", None)
    if session is None:
        return
    try:
        if exception is not None:
            session.rollback()
    finally:
        session.close()
