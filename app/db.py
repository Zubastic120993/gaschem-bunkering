from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{DATA_DIR / 'bunkering.db'}"
ROOT_DIR = Path(__file__).resolve().parent.parent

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


def _run_alembic_upgrade() -> None:
    """Apply formal Alembic migrations to the current engine URL."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT_DIR / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", str(engine.url))
    command.upgrade(cfg, "head")


def _migrate_data_fixes() -> None:
    """Non-schema data cleanup after Alembic column migrations."""
    names = set(inspect(engine).get_table_names())
    if "bunker_info" in names:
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

    if "tank_capacities" not in names:
        return
    cols = {c["name"] for c in inspect(engine).get_columns("tank_capacities")}
    if "can_bunker" not in cols:
        return
    from app.models import TankCapacity
    from app.tanks import DEFAULT_BUNKERABLE_TANK_IDS

    session = SessionLocal()
    try:
        if session.query(TankCapacity).filter_by(can_bunker=True).count():
            return
        for tid in DEFAULT_BUNKERABLE_TANK_IDS:
            cap = session.query(TankCapacity).filter_by(tank_id=tid).first()
            if cap:
                cap.can_bunker = True
        session.commit()
    finally:
        session.close()


def init_db():
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _run_alembic_upgrade()
    _migrate_data_fixes()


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
