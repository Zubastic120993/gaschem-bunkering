import os
from pathlib import Path

from flask import Flask

from app.db import init_db
from app.secret_key import load_or_create_secret_key


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = load_or_create_secret_key()
    app.config["JSON_SORT_KEYS"] = False
    # Desktop mode runs without debug/reloader — keep templates/static fresh.
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    init_db()

    from app.routes import bp

    app.register_blueprint(bp)

    @app.context_processor
    def inject_globals():
        from app.db import SessionLocal
        from app.models import BunkeringOperation, VesselDefault

        from flask import request

        session = SessionLocal()
        try:
            op = None
            view_args = request.view_args or {}
            route_op_id = view_args.get("op_id")
            if route_op_id is not None:
                op = session.get(BunkeringOperation, int(route_op_id))
            if not op:
                op = (
                    session.query(BunkeringOperation)
                    .filter_by(status="active")
                    .order_by(BunkeringOperation.id.desc())
                    .first()
                )
            if not op:
                op = (
                    session.query(BunkeringOperation)
                    .order_by(BunkeringOperation.id.desc())
                    .first()
                )
            vessel = session.query(VesselDefault).first()
            fuel_active = None
            if op and op.bunker_info:
                from app.bunker_fuel import fuel_grades_active

                fuel_active = fuel_grades_active(op.bunker_info)
            from core.sounding import tank_supports_ullage

            static_dir = Path(__file__).resolve().parent / "static"
            css_ver = int((static_dir / "style.css").stat().st_mtime)
            js_ver = int((static_dir / "app.js").stat().st_mtime)

            return {
                "operation": op,
                "vessel": vessel,
                "fuel_active": fuel_active,
                "tank_supports_ullage": tank_supports_ullage,
                "desktop_mode": os.environ.get("BUNKERING_DESKTOP") == "1",
                "static_css_ver": css_ver,
                "static_js_ver": js_ver,
            }
        finally:
            session.close()

    return app
