from flask import Flask

from app.db import init_db


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "dev-bunkering-key"
    app.config["JSON_SORT_KEYS"] = False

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

            return {
                "operation": op,
                "vessel": vessel,
                "fuel_active": fuel_active,
                "tank_supports_ullage": tank_supports_ullage,
            }
        finally:
            session.close()

    return app
