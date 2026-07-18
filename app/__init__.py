import os
from pathlib import Path

from flask import Flask

from app.csrf import init_csrf
from app.db import close_session, init_db
from app.secret_key import load_or_create_secret_key


def create_app(*, testing: bool = False):
    app = Flask(__name__)
    app.config["TESTING"] = testing
    app.config["SECRET_KEY"] = load_or_create_secret_key()
    app.config["JSON_SORT_KEYS"] = False
    # Desktop mode runs without debug/reloader — keep templates/static fresh.
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    if testing:
        app.config["CSRF_ENABLED"] = False

    init_db()

    from app.desktop_session import ensure_watchdog
    from app.routes import bp

    app.register_blueprint(bp)
    init_csrf(app)
    ensure_watchdog()

    @app.teardown_appcontext
    def _teardown_db(exception=None):
        close_session(exception)

    @app.context_processor
    def inject_globals():
        from flask import request

        from app.bunker_fuel import fuel_grades_active
        from app.db import get_session
        from app.models import VesselDefault
        from app.operations import resolve_nav_operation
        from core.sounding import tank_supports_ullage

        session = get_session()
        view_args = request.view_args or {}
        route_op_id = view_args.get("op_id")
        op = resolve_nav_operation(
            session, int(route_op_id) if route_op_id is not None else None
        )
        vessel = session.query(VesselDefault).first()
        fuel_active = None
        if op and op.bunker_info:
            fuel_active = fuel_grades_active(op.bunker_info)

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

    return app
