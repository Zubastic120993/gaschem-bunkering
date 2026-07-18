import tempfile
from datetime import date, time
from pathlib import Path

from flask import Blueprint, flash, jsonify, redirect, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from app.db import SessionLocal
from app.operations import (
    backup_filename,
    database_path,
    operation_list_item,
    replace_database,
    ensure_bunker_info,
    ensure_single_active_operation,
    set_active_operation,
)
from app.models import (
    BunkerInfo,
    BunkeringOperation,
    SoundingTableRow,
    TankCapacity,
    VesselDefault,
)
from app.services import (
    apply_bunker_info_form,
    apply_bunker_plan_form,
    apply_monitoring_form,
    build_monitoring_state,
    build_sidebar_stats,
    compute_operation_plan,
    monitoring_state_json,
    plan_rows_json,
)
from app.desktop_session import (
    enabled as desktop_enabled,
    is_alive as desktop_is_alive,
    record_heartbeat,
    record_stop,
)
from app.tanks import (
    ensure_monitoring_scaffold,
    get_bunkerable_tanks,
    sync_monitoring_slots,
    sync_plan_rows,
)
from core.excel_export import EXPORT_VERSION, export_operation_to_xlsx
from core.trends import build_trends_data
from app.bunker_fuel import (
    fuel_grade_view,
    fuel_grades_active,
    fuel_metrics_from_form,
    grade_is_ordered,
    vol_at_load_for_grade,
)

bp = Blueprint("main", __name__)


@bp.route("/api/ping")
def api_ping():
    """Tiny health check for the desktop launcher (no DB)."""
    return "", 204


@bp.route("/api/desktop-heartbeat", methods=["POST"])
def desktop_heartbeat():
    if not desktop_enabled():
        return "", 404
    record_heartbeat()
    return "", 204


@bp.route("/api/desktop-alive")
def desktop_alive():
    return jsonify({"alive": desktop_is_alive()})


@bp.route("/api/desktop-stop", methods=["POST"])
def desktop_stop():
    if not desktop_enabled():
        return "", 404
    record_stop()
    return "", 204


def _active_operation(session):
    op = (
        session.query(BunkeringOperation)
        .filter_by(status="active")
        .order_by(BunkeringOperation.id.desc())
        .first()
    )
    if not op:
        op = session.query(BunkeringOperation).order_by(BunkeringOperation.id.desc()).first()
    return op


@bp.route("/")
def index():
    session = SessionLocal()
    try:
        op = _active_operation(session)
        if not op:
            return render_template("index.html", operation=None, summary=None)
        ensure_bunker_info(session, op)
        state = build_monitoring_state(session, op)
        return render_template(
            "summary.html",
            operation=op,
            summary=state["summary"],
            slots=state["slots"],
            fuel_active=state["fuel_active"],
            sidebar_stats=build_sidebar_stats(session, op),
        )
    finally:
        session.close()


@bp.route("/trends")
def trends():
    session = SessionLocal()
    try:
        op = _active_operation(session)
        if not op:
            return render_template("trends.html", operation=None, trends=None)
        ensure_bunker_info(session, op)
        state = build_monitoring_state(session, op)
        trends_data = build_trends_data(
            slots=state["slots"],
            readings=state["readings"],
            plan_by_tank=state["plan"],
            fuel_active=state["fuel_active"],
            summary=state["summary"],
        )
        return render_template(
            "trends.html",
            operation=op,
            trends=trends_data,
            fuel_active=state["fuel_active"],
        )
    finally:
        session.close()


@bp.route("/operations")
def operations_list():
    session = SessionLocal()
    try:
        ensure_single_active_operation(session)
        ops = session.query(BunkeringOperation).order_by(BunkeringOperation.id.desc()).all()
        for op in ops:
            op._list_item = operation_list_item(op)
        return render_template(
            "operations.html",
            operations=ops,
            db_path=str(database_path()),
        )
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/open")
def operation_open(op_id):
    session = SessionLocal()
    try:
        if not set_active_operation(session, op_id):
            flash("Operation not found", "error")
            return redirect(url_for("main.operations_list"))
        flash(f"Opened operation #{op_id}", "ok")
        return redirect(url_for("main.bunker_info", op_id=op_id))
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/activate", methods=["POST"])
def operation_activate(op_id):
    session = SessionLocal()
    try:
        if set_active_operation(session, op_id):
            flash(f"Operation #{op_id} is now active", "ok")
        else:
            flash("Operation not found", "error")
    finally:
        session.close()
    return redirect(url_for("main.operations_list"))


@bp.route("/operation/<int:op_id>/rename", methods=["POST"])
def operation_rename(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            flash("Operation not found", "error")
        else:
            name = (request.form.get("name") or "").strip()
            if name:
                op.name = name
                session.commit()
                flash("Name updated", "ok")
    finally:
        session.close()
    return redirect(url_for("main.operations_list"))


@bp.route("/operation/<int:op_id>/delete", methods=["POST"])
def operation_delete(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            flash("Operation not found", "error")
            return redirect(url_for("main.operations_list"))
        was_active = op.status == "active"
        session.delete(op)
        session.commit()
        if was_active:
            next_op = (
                session.query(BunkeringOperation)
                .order_by(BunkeringOperation.id.desc())
                .first()
            )
            if next_op:
                set_active_operation(session, next_op.id)
        flash(f"Deleted operation #{op_id}", "ok")
    finally:
        session.close()
    return redirect(url_for("main.operations_list"))


@bp.route("/data/backup")
def data_backup():
    path = database_path()
    if not path.is_file():
        flash("Database file not found", "error")
        return redirect(url_for("main.operations_list"))
    return send_file(path, as_attachment=True, download_name=backup_filename())


@bp.route("/data/restore", methods=["POST"])
def data_restore():
    upload = request.files.get("database")
    if not upload or not upload.filename:
        flash("Choose a .db backup file", "error")
        return redirect(url_for("main.operations_list"))
    suffix = Path(secure_filename(upload.filename)).suffix.lower()
    if suffix not in (".db", ".sqlite", ".sqlite3"):
        flash("File must be .db, .sqlite, or .sqlite3", "error")
        return redirect(url_for("main.operations_list"))
    tmp = Path(tempfile.mkdtemp()) / "restore.db"
    try:
        upload.save(tmp)
        replace_database(tmp)
        flash(
            "Database restored. Quit and reopen the app (or restart the server) to load the backup.",
            "ok",
        )
    except ValueError as e:
        flash(f"Restore rejected: {e}", "error")
    except OSError as e:
        flash(f"Restore failed: {e}", "error")
    finally:
        tmp.unlink(missing_ok=True)
        try:
            tmp.parent.rmdir()
        except OSError:
            pass
    return redirect(url_for("main.operations_list"))


@bp.route("/operation/<int:op_id>/info", methods=["GET", "POST"])
def bunker_info(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            flash("Operation not found", "error")
            return redirect(url_for("main.index"))
        info = op.bunker_info
        vessel = session.query(VesselDefault).first()

        if request.method == "POST":
            apply_bunker_info_form(session, op, request.form)
            session.commit()
            flash("Bunker info saved", "ok")
            return redirect(url_for("main.bunker_info", op_id=op_id))

        hfo_fuel = fuel_grade_view(
            info.hfo_ordered_mt, info.hfo_density, info.hfo_load_temp
        )
        mgo_fuel = fuel_grade_view(
            info.mgo_ordered_mt, info.mgo_density, info.mgo_load_temp
        )
        return render_template(
            "bunker_info.html",
            operation=op,
            info=info,
            vessel=vessel,
            hfo_fuel=hfo_fuel,
            mgo_fuel=mgo_fuel,
            sidebar_stats=build_sidebar_stats(session, op),
        )
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/plan", methods=["GET", "POST"])
def bunker_plan(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return redirect(url_for("main.index"))

        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.commit()

        if request.method == "POST":
            apply_bunker_plan_form(session, op, request.form)
            session.commit()
            flash("Bunker plan saved", "ok")
            return redirect(url_for("main.bunker_plan", op_id=op_id))

        info = op.bunker_info
        active = fuel_grades_active(info)
        plan = compute_operation_plan(session, op)
        bunkerable = get_bunkerable_tanks(session, info)
        return render_template(
            "bunker_plan.html",
            operation=op,
            plan_rows=plan,
            bunkerable_tanks=bunkerable,
            fuel_active=active,
            hfo_vol=vol_at_load_for_grade(info, "hfo", active),
            mgo_vol=vol_at_load_for_grade(info, "mgo", active),
            sidebar_stats=build_sidebar_stats(session, op),
        )
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/monitoring", methods=["GET", "POST"])
def monitoring(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return redirect(url_for("main.index"))

        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        session.commit()

        if request.method == "POST":
            apply_monitoring_form(session, op, request.form)
            session.commit()
            flash("Monitoring log saved", "ok")
            return redirect(url_for("main.monitoring", op_id=op_id))

        state = build_monitoring_state(session, op)
        val_by_reading = {}
        for reading in op.readings:
            val_by_reading[reading.id] = {v.slot_index: v for v in reading.values}
        info = op.bunker_info
        return render_template(
            "monitoring.html",
            operation=op,
            info=info,
            slots=state["slots"],
            fuel_active=state["fuel_active"],
            modes_effective=state["modes_effective"],
            temps_effective=state["temps_effective"],
            readings=sorted(op.readings, key=lambda r: r.reading_no),
            computed=state,
            val_by_reading=val_by_reading,
        )
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/info/save", methods=["POST"])
def bunker_info_save(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return jsonify({"error": "not found"}), 404
        apply_bunker_info_form(session, op, request.form)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/plan/save", methods=["POST"])
def bunker_plan_save(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return jsonify({"error": "not found"}), 404
        sync_plan_rows(session, op)
        apply_bunker_plan_form(session, op, request.form)
        session.commit()
        plan = compute_operation_plan(session, op)
        return jsonify({"ok": True, "rows": plan_rows_json(plan)})
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/monitoring/calc", methods=["POST"])
def monitoring_calc(op_id):
    """Live recalc from current form values (does not persist)."""
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return jsonify({"error": "not found"}), 404
        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        apply_monitoring_form(session, op, request.form)
        state = build_monitoring_state(session, op)
        payload = monitoring_state_json(state, op)
        session.rollback()
        return jsonify(payload)
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/monitoring/save", methods=["POST"])
def monitoring_save(op_id):
    """Autosave monitoring form without full page reload."""
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return jsonify({"error": "not found"}), 404
        sync_plan_rows(session, op)
        ensure_monitoring_scaffold(session, op)
        sync_monitoring_slots(session, op)
        apply_monitoring_form(session, op, request.form)
        session.commit()
        return jsonify({"ok": True})
    finally:
        session.close()


@bp.route("/operation/<int:op_id>/export")
def export_excel(op_id):
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        path = export_operation_to_xlsx(session, op)
        return send_file(
            path,
            as_attachment=True,
            download_name=f"bunkering_{EXPORT_VERSION}_{op_id}.xlsx",
        )
    finally:
        session.close()


@bp.route("/settings/vessel", methods=["GET", "POST"])
def settings_vessel():
    session = SessionLocal()
    try:
        vd = session.query(VesselDefault).first()
        if not vd:
            vd = VesselDefault()
            session.add(vd)
            session.commit()
        if request.method == "POST":
            vd.vessel_name = request.form.get("vessel_name", "")
            vd.imo_number = request.form.get("imo_number", "")
            vd.call_sign = request.form.get("call_sign", "")
            vd.flag = request.form.get("flag", "")
            vd.master_oow = request.form.get("master_oow", "")
            vd.chief_engineer = request.form.get("chief_engineer", "")
            session.commit()
            flash("Vessel defaults saved", "ok")
        return render_template("vessel.html", vessel=vd)
    finally:
        session.close()


@bp.route("/settings/tanks", methods=["GET", "POST"])
def settings_tanks():
    session = SessionLocal()
    try:
        tanks = session.query(TankCapacity).order_by(TankCapacity.tank_id).all()
        if request.method == "POST":
            for t in tanks:
                prefix = f"t_{t.tank_id}_"
                t.vnet_m3 = float(request.form.get(prefix + "vnet") or 0)
                t.fill_pct = float(request.form.get(prefix + "fill") or 0.95)
                t.density_tm3 = float(request.form.get(prefix + "density") or 0.991)
                t.can_bunker = request.form.get(prefix + "can_bunker") == "1"
            bunker_count = sum(1 for t in tanks if t.can_bunker)
            session.commit()
            if bunker_count == 0:
                flash("Select at least one tank for bunkering.", "error")
            elif bunker_count > 5:
                flash(
                    f"Saved. {bunker_count} tanks selected; monitoring uses the first 5 in plan order.",
                    "ok",
                )
            else:
                flash("Tank capacities saved", "ok")
            return redirect(url_for("main.settings_tanks"))
        return render_template("tank_capacities.html", tanks=tanks)
    finally:
        session.close()


@bp.route("/settings/sounding")
def settings_sounding():
    session = SessionLocal()
    try:
        tank_id = request.args.get("tank", "FO3C")
        rows = (
            session.query(SoundingTableRow)
            .filter_by(tank_id=tank_id)
            .order_by(SoundingTableRow.snd_cm)
            .limit(50)
            .all()
        )
        tanks = ["FO3C", "FO1P", "FO1S", "GO2C", "GOV1"]
        return render_template(
            "sounding.html", rows=rows, tank_id=tank_id, tanks=tanks
        )
    finally:
        session.close()


@bp.route("/api/vol-at-load", methods=["POST"])
def api_vol_at_load():
    from app.bunker_fuel import parse_ordered_mt

    data = request.get_json(force=True) or {}
    hfo_vcf, hfo_vol = fuel_metrics_from_form(data, "hfo")
    mgo_vcf, mgo_vol = fuel_metrics_from_form(data, "mgo")
    hfo_mt = parse_ordered_mt(data.get("hfo_ordered_mt"))
    mgo_mt = parse_ordered_mt(data.get("mgo_ordered_mt"))
    total_vol = (hfo_vol or 0) + (mgo_vol or 0)
    return jsonify(
        {
            "hfo_vcf": round(hfo_vcf, 6) if hfo_vcf is not None else None,
            "mgo_vcf": round(mgo_vcf, 6) if mgo_vcf is not None else None,
            "hfo_vol_at_load": round(hfo_vol, 3) if hfo_vol is not None else None,
            "mgo_vol_at_load": round(mgo_vol, 3) if mgo_vol is not None else None,
            "total_vol_at_load": round(total_vol, 3)
            if grade_is_ordered(hfo_mt) or grade_is_ordered(mgo_mt)
            else None,
            "total_ordered_mt": hfo_mt + mgo_mt,
            "hfo_active": grade_is_ordered(hfo_mt),
            "mgo_active": grade_is_ordered(mgo_mt),
        }
    )


@bp.route("/api/recalc", methods=["POST"])
def api_recalc():
    data = request.get_json(force=True)
    op_id = data.get("operation_id")
    session = SessionLocal()
    try:
        op = session.get(BunkeringOperation, op_id)
        if not op:
            return jsonify({"error": "not found"}), 404
        state = build_monitoring_state(session, op)
        plan = compute_operation_plan(session, op)
        return jsonify(
            {
                "summary": {
                    "by_volume": [
                        {
                            "grade": gt.grade,
                            "rows": [r.__dict__ for r in gt.rows],
                            "totals": gt.totals.__dict__ if gt.totals else None,
                        }
                        for gt in state["summary"].by_volume
                    ],
                    "by_soundings": [
                        {
                            "grade": gt.grade,
                            "rows": [r.__dict__ for r in gt.rows],
                            "totals": gt.totals.__dict__ if gt.totals else None,
                        }
                        for gt in state["summary"].by_soundings
                    ],
                    "by_grade": [s.__dict__ for s in state["summary"].by_grade],
                },
                "latest": state["latest"],
                "plan": [
                    {
                        "tank_id": p.tank_id,
                        "planned_m3": p.planned_m3,
                        "vol_at_max_m3": p.vol_at_max_m3,
                    }
                    for p in plan
                ],
            }
        )
    finally:
        session.close()


@bp.route("/operation/new")
def operation_new():
    session = SessionLocal()
    try:
        for other in session.query(BunkeringOperation).filter_by(status="active").all():
            other.status = "archived"
        op = BunkeringOperation(name="Draft", status="active")
        session.add(op)
        session.flush()
        session.add(BunkerInfo(operation_id=op.id))
        session.flush()
        ensure_monitoring_scaffold(session, op)
        sync_plan_rows(session, op)
        sync_monitoring_slots(session, op)
        session.commit()
        return redirect(url_for("main.bunker_info", op_id=op.id))
    finally:
        session.close()
