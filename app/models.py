from datetime import date, datetime, time, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

TRIM_BREAKS = [-6, -4, -3, -2, -1, 0, 1, 2]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class VesselDefault(Base):
    __tablename__ = "vessel_defaults"

    id: Mapped[int] = mapped_column(primary_key=True)
    vessel_name: Mapped[str] = mapped_column(String(120), default="")
    imo_number: Mapped[str] = mapped_column(String(20), default="")
    call_sign: Mapped[str] = mapped_column(String(20), default="")
    flag: Mapped[str] = mapped_column(String(60), default="")
    master_oow: Mapped[str] = mapped_column(String(120), default="")
    chief_engineer: Mapped[str] = mapped_column(String(120), default="")


class TankCapacity(Base):
    __tablename__ = "tank_capacities"

    id: Mapped[int] = mapped_column(primary_key=True)
    tank_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    grade_group: Mapped[str] = mapped_column(String(20), default="VLSFO")  # VLSFO or LSMGO
    frmin: Mapped[float | None] = mapped_column(Float, nullable=True)
    frmax: Mapped[float | None] = mapped_column(Float, nullable=True)
    vnet_m3: Mapped[float] = mapped_column(Float, default=0)
    density_tm3: Mapped[float] = mapped_column(Float, default=0.991)
    fill_pct: Mapped[float] = mapped_column(Float, default=0.95)
    temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    can_bunker: Mapped[bool] = mapped_column(Boolean, default=False)


class SoundingTableRow(Base):
    __tablename__ = "sounding_table_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    tank_id: Mapped[str] = mapped_column(String(20), index=True)
    snd_cm: Mapped[float] = mapped_column(Float)
    ullage_cm: Mapped[float] = mapped_column(Float)
    v_tr_m6: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_m4: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_m1: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_0: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_p1: Mapped[float | None] = mapped_column(Float, nullable=True)
    v_tr_p2: Mapped[float | None] = mapped_column(Float, nullable=True)

    def volumes_by_trim(self) -> list[float | None]:
        return [
            self.v_tr_m6,
            self.v_tr_m4,
            self.v_tr_m3,
            self.v_tr_m2,
            self.v_tr_m1,
            self.v_tr_0,
            self.v_tr_p1,
            self.v_tr_p2,
        ]


class BunkeringOperation(Base):
    __tablename__ = "bunkering_operations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="Bunkering")
    status: Mapped[str] = mapped_column(String(40), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utc_now)

    bunker_info: Mapped["BunkerInfo"] = relationship(
        back_populates="operation", uselist=False, cascade="all, delete-orphan"
    )
    plan_rows: Mapped[list["BunkerPlanRow"]] = relationship(
        back_populates="operation", cascade="all, delete-orphan"
    )
    tank_slots: Mapped[list["TankMonitoringSlot"]] = relationship(
        back_populates="operation", cascade="all, delete-orphan"
    )
    readings: Mapped[list["TankReading"]] = relationship(
        back_populates="operation", cascade="all, delete-orphan"
    )


class BunkerInfo(Base):
    __tablename__ = "bunker_info"

    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[int] = mapped_column(ForeignKey("bunkering_operations.id"), unique=True)
    supplier: Mapped[str] = mapped_column(String(200), default="")
    bunker_barge: Mapped[str] = mapped_column(String(200), default="")
    barge_imo: Mapped[str] = mapped_column(String(40), default="")
    port: Mapped[str] = mapped_column(String(120), default="")
    berth: Mapped[str] = mapped_column(String(120), default="")
    bdn_number: Mapped[str] = mapped_column(String(80), default="")
    date_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_finish: Mapped[date | None] = mapped_column(Date, nullable=True)
    hoses_connected: Mapped[time | None] = mapped_column(Time, nullable=True)
    pumping_started: Mapped[time | None] = mapped_column(Time, nullable=True)
    pumping_completed: Mapped[time | None] = mapped_column(Time, nullable=True)
    hoses_disconnected: Mapped[time | None] = mapped_column(Time, nullable=True)
    surveyor: Mapped[str] = mapped_column(String(200), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    hfo_ordered_mt: Mapped[float] = mapped_column(Float, default=0)
    hfo_density: Mapped[float | None] = mapped_column(Float, nullable=True)
    hfo_sulphur: Mapped[float] = mapped_column(Float, default=0)
    hfo_load_temp: Mapped[float | None] = mapped_column(Float, nullable=True)
    mgo_ordered_mt: Mapped[float] = mapped_column(Float, default=0)
    mgo_density: Mapped[float | None] = mapped_column(Float, nullable=True)
    mgo_sulphur: Mapped[float] = mapped_column(Float, default=0)
    mgo_load_temp: Mapped[float | None] = mapped_column(Float, nullable=True)

    operation: Mapped["BunkeringOperation"] = relationship(back_populates="bunker_info")


class BunkerPlanRow(Base):
    __tablename__ = "bunker_plan_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[int] = mapped_column(ForeignKey("bunkering_operations.id"))
    sequence: Mapped[int] = mapped_column(Integer)
    tank_id: Mapped[str] = mapped_column(String(20), default="")
    fill_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    grade: Mapped[str] = mapped_column(String(40), default="")
    obq_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    included: Mapped[bool] = mapped_column(Boolean, default=True)

    operation: Mapped["BunkeringOperation"] = relationship(back_populates="plan_rows")


class TankMonitoringSlot(Base):
    __tablename__ = "tank_monitoring_slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[int] = mapped_column(ForeignKey("bunkering_operations.id"))
    slot_index: Mapped[int] = mapped_column(Integer)  # 0..n-1 (n = bunkerable tanks)
    tank_id: Mapped[str] = mapped_column(String(20), default="")
    grade: Mapped[str] = mapped_column(String(40), default="")

    operation: Mapped["BunkeringOperation"] = relationship(back_populates="tank_slots")


class TankReading(Base):
    __tablename__ = "tank_readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    operation_id: Mapped[int] = mapped_column(ForeignKey("bunkering_operations.id"))
    reading_no: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(40), default="")
    vlsfo_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    lsmgo_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    trim: Mapped[float | None] = mapped_column(Float, nullable=True)
    remarks: Mapped[str] = mapped_column(Text, default="")

    operation: Mapped["BunkeringOperation"] = relationship(back_populates="readings")
    values: Mapped[list["TankReadingValue"]] = relationship(
        back_populates="reading", cascade="all, delete-orphan"
    )


class TankReadingValue(Base):
    __tablename__ = "tank_reading_values"

    id: Mapped[int] = mapped_column(primary_key=True)
    reading_id: Mapped[int] = mapped_column(ForeignKey("tank_readings.id"))
    slot_index: Mapped[int] = mapped_column(Integer)
    snd_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    mode: Mapped[str] = mapped_column(String(20), default="Sounding")
    temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    density: Mapped[float | None] = mapped_column(Float, nullable=True)
    volume_m3: Mapped[float | None] = mapped_column(Float, nullable=True)

    reading: Mapped["TankReading"] = relationship(back_populates="values")


class ChangelogEntry(Base):
    __tablename__ = "changelog_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    rev: Mapped[str] = mapped_column(String(10))
    rev_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    author: Mapped[str] = mapped_column(String(120), default="")
    section: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(80), default="")
