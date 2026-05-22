#!/usr/bin/env python3
"""Import master data and sample operation from Bunkering_Monitoring xlsm."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.db import SessionLocal, init_db  # noqa: E402
from app.tanks import DEFAULT_BUNKERABLE_TANK_IDS, grade_label_for_tank  # noqa: E402
from app.models import (  # noqa: E402
    BunkerInfo,
    BunkerPlanRow,
    BunkeringOperation,
    ChangelogEntry,
    SoundingTableRow,
    TankCapacity,
    TankMonitoringSlot,
    TankReading,
    TankReadingValue,
    VesselDefault,
)

DEFAULT_XLSM = (
    Path.home()
    / "Desktop/Gaschen Europe/02 Fuel sounding/Bunkering_Monitoring_Final_macr.xlsm"
)

SOUNDING_SECTIONS = [
    ("FO3C", 7, 61),
    ("FO1P", 66, 138),
    ("FO1S", 144, 216),
    ("GO2C", 222, 276),
    ("GOV1", 282, 350),
]

VLSFO_TANKS = ["FOV1", "FOV2", "FOL1", "FOL2", "FO3C", "FO1P", "FO1S"]
MGO_TANKS = ["GOV1", "GOV2", "GO2C"]


def _float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _time(v):
    if v is None or v == "":
        return None
    if isinstance(v, time):
        return v
    if isinstance(v, datetime):
        return v.time()
    return None


def _date(v):
    if v is None:
        return None
    if isinstance(v, date) and not isinstance(v, datetime):
        return v
    if isinstance(v, datetime):
        return v.date()
    return None


def import_vessel_defaults(ws, session, force: bool):
    if session.query(VesselDefault).count() and not force:
        return
    session.query(VesselDefault).delete()
    vd = VesselDefault(
        vessel_name=str(ws["B5"].value or ""),
        imo_number=str(ws["B6"].value or ""),
        call_sign=str(ws["B7"].value or ""),
        flag=str(ws["B8"].value or ""),
        master_oow=str(ws["B20"].value or ""),
        chief_engineer=str(ws["B21"].value or ""),
    )
    session.add(vd)


def import_tank_capacities(ws, session, force: bool):
    if session.query(TankCapacity).count() and not force:
        return
    session.query(TankCapacity).delete()
    for r in range(6, 13):
        tid = ws.cell(r, 1).value
        if not tid or tid == "SUBTOTAL":
            continue
        session.add(
            TankCapacity(
                tank_id=str(tid),
                grade_group="VLSFO",
                frmin=_float(ws.cell(r, 2).value),
                frmax=_float(ws.cell(r, 3).value),
                vnet_m3=_float(ws.cell(r, 4).value) or 0,
                density_tm3=_float(ws.cell(r, 6).value) or 0.991,
                fill_pct=_float(ws.cell(r, 8).value) or 0.95,
                temp_c=_float(ws.cell(r, 11).value),
                notes=str(ws.cell(r, 12).value or ""),
                can_bunker=str(tid) in DEFAULT_BUNKERABLE_TANK_IDS,
            )
        )
    for r in range(17, 20):
        tid = ws.cell(r, 1).value
        if not tid:
            continue
        session.add(
            TankCapacity(
                tank_id=str(tid),
                grade_group="LSMGO",
                frmin=_float(ws.cell(r, 2).value),
                frmax=_float(ws.cell(r, 3).value),
                vnet_m3=_float(ws.cell(r, 4).value) or 0,
                density_tm3=_float(ws.cell(r, 6).value) or 0.85,
                fill_pct=_float(ws.cell(r, 8).value) or 0.95,
                temp_c=_float(ws.cell(r, 11).value),
                notes=str(ws.cell(r, 12).value or ""),
                can_bunker=str(tid) in DEFAULT_BUNKERABLE_TANK_IDS,
            )
        )


def import_sounding_tables(ws, session, force: bool):
    if session.query(SoundingTableRow).count() and not force:
        return
    session.query(SoundingTableRow).delete()
    for tank_id, start, end in SOUNDING_SECTIONS:
        for r in range(start, end + 1):
            snd = _float(ws.cell(r, 1).value)
            if snd is None:
                continue
            session.add(
                SoundingTableRow(
                    tank_id=tank_id,
                    snd_cm=snd,
                    ullage_cm=_float(ws.cell(r, 2).value) or 0,
                    v_tr_m6=_float(ws.cell(r, 3).value),
                    v_tr_m4=_float(ws.cell(r, 4).value),
                    v_tr_m3=_float(ws.cell(r, 5).value),
                    v_tr_m2=_float(ws.cell(r, 6).value),
                    v_tr_m1=_float(ws.cell(r, 7).value),
                    v_tr_0=_float(ws.cell(r, 8).value),
                    v_tr_p1=_float(ws.cell(r, 9).value),
                    v_tr_p2=_float(ws.cell(r, 10).value),
                )
            )


def import_changelog(ws, session, force: bool):
    if session.query(ChangelogEntry).count() and not force:
        return
    session.query(ChangelogEntry).delete()
    for r in range(5, 30):
        rev = ws.cell(r, 1).value
        if not rev or not str(rev).startswith("R"):
            continue
        session.add(
            ChangelogEntry(
                rev=str(rev),
                rev_date=_date(ws.cell(r, 2).value),
                author=str(ws.cell(r, 3).value or ""),
                section=str(ws.cell(r, 4).value or ""),
                description=str(ws.cell(r, 5).value or ""),
                status=str(ws.cell(r, 6).value or ""),
            )
        )


def import_operation(wb_vals, wb_form, session, force: bool):
    if session.query(BunkeringOperation).count() and not force:
        return
    session.query(TankReadingValue).delete()
    session.query(TankReading).delete()
    session.query(TankMonitoringSlot).delete()
    session.query(BunkerPlanRow).delete()
    session.query(BunkerInfo).delete()
    session.query(BunkeringOperation).delete()

    bi = wb_vals["Bunker Info"]
    tm = wb_vals["Tank Monitoring"]

    op = BunkeringOperation(name="Imported from workbook", status="active")
    session.add(op)
    session.flush()

    info = BunkerInfo(
        operation_id=op.id,
        supplier=str(bi["B12"].value or ""),
        bunker_barge=str(bi["B13"].value or ""),
        barge_imo=str(bi["B14"].value or ""),
        port=str(bi["B15"].value or ""),
        berth=str(bi["B16"].value or ""),
        bdn_number=str(bi["B18"].value or ""),
        date_start=_date(bi["B19"].value),
        hoses_connected=_time(bi["B20"].value),
        pumping_started=_time(bi["B21"].value),
        pumping_completed=_time(bi["B22"].value),
        hoses_disconnected=_time(bi["B23"].value),
        surveyor=str(bi["B24"].value or ""),
        hfo_ordered_mt=_float(bi["B28"].value) or 0,
        hfo_density=_float(bi["C28"].value) if (_float(bi["B28"].value) or 0) > 0 else None,
        hfo_sulphur=_float(bi["D28"].value) or 0,
        hfo_load_temp=_float(bi["E28"].value) if (_float(bi["B28"].value) or 0) > 0 else None,
        mgo_ordered_mt=_float(bi["B29"].value) or 0,
        mgo_density=_float(bi["C29"].value) if (_float(bi["B29"].value) or 0) > 0 else None,
        mgo_sulphur=_float(bi["D29"].value) or 0,
        mgo_load_temp=_float(bi["E29"].value) if (_float(bi["B29"].value) or 0) > 0 else None,
    )
    session.add(info)

    plan_by_tank: dict[str, int] = {}
    for r in range(44, 52):
        tid = str(bi.cell(r, 2).value or "").strip()
        if tid:
            plan_by_tank[tid] = r

    for seq, tid in enumerate(DEFAULT_BUNKERABLE_TANK_IDS, start=1):
        cap = session.query(TankCapacity).filter_by(tank_id=tid).first()
        excel_r = plan_by_tank.get(tid)
        session.add(
            BunkerPlanRow(
                operation_id=op.id,
                sequence=seq,
                tank_id=tid,
                fill_pct=_float(bi.cell(excel_r, 4).value) if excel_r else (cap.fill_pct if cap else None),
                grade=str(bi.cell(excel_r, 5).value or "") if excel_r else (grade_label_for_tank(cap) if cap else ""),
                obq_m3=_float(bi.cell(excel_r, 6).value) if excel_r else None,
            )
        )

    slot_cols = [6, 14, 22, 30, 38]  # F, N, V, AD, AL
    for idx, col in enumerate(slot_cols):
        tank_id = str(tm.cell(3, col).value or "")
        grade = str(tm.cell(4, col).value or "")
        session.add(
            TankMonitoringSlot(
                operation_id=op.id,
                slot_index=idx,
                tank_id=tank_id,
                grade=grade,
            )
        )

    for r in range(9, 33):
        raw_no = tm.cell(r, 1).value
        if raw_no is None:
            continue
        if isinstance(raw_no, str):
            label = raw_no.strip()
            reading_no = 1 if "START" in label.upper() else r - 8
        else:
            reading_no = int(raw_no)
            label = "#1  START" if reading_no == 1 else str(reading_no)

        reading = TankReading(
            operation_id=op.id,
            reading_no=reading_no,
            label=label,
            vlsfo_time=_time(tm.cell(r, 2).value),
            lsmgo_time=_time(tm.cell(r, 3).value),
            trim=_float(tm.cell(r, 4).value),
            remarks=str(tm.cell(r, 5).value or ""),
        )
        session.add(reading)
        session.flush()

        for idx, col in enumerate(slot_cols):
            snd = _float(tm.cell(r, col).value)
            mode = str(tm.cell(r, col + 1).value or "Sounding")
            temp = _float(tm.cell(r, col + 4).value)
            density = _float(tm.cell(r, col + 5).value)
            volume = _float(tm.cell(r, col + 6).value)
            session.add(
                TankReadingValue(
                    reading_id=reading.id,
                    slot_index=idx,
                    snd_cm=snd,
                    mode=mode if mode in ("Sounding", "Ullage") else "Sounding",
                    temp_c=temp,
                    density=density,
                    volume_m3=volume,
                )
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("xlsm", nargs="?", default=str(DEFAULT_XLSM))
    parser.add_argument("--force", action="store_true", help="Re-import master data")
    parser.add_argument("--master-only", action="store_true")
    args = parser.parse_args()

    path = Path(args.xlsm)
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    init_db()
    wb_vals = openpyxl.load_workbook(path, data_only=True, keep_vba=False)
    wb_form = openpyxl.load_workbook(path, data_only=False, keep_vba=False)

    session = SessionLocal()
    try:
        import_vessel_defaults(wb_vals["Vessel Defaults"], session, args.force)
        import_tank_capacities(wb_vals["Tank Capacities"], session, args.force)
        import_sounding_tables(wb_vals["Sounding Tables"], session, args.force)
        import_changelog(wb_vals["Changelog"], session, args.force)
        if not args.master_only:
            import_operation(wb_vals, wb_form, session, args.force)
        session.commit()
        print(f"Import complete from {path}")
    finally:
        session.close()
        wb_vals.close()
        wb_form.close()


if __name__ == "__main__":
    main()
