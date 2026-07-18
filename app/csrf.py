"""Lightweight session CSRF for POST forms and AJAX (no Flask-WTF dependency)."""

from __future__ import annotations

import hmac
import secrets

from flask import Flask, abort, request, session

_SESSION_KEY = "_csrf_token"
_FORM_FIELD = "csrf_token"
_HEADER = "X-CSRFToken"
# Identity / health probes have no session cookie from the launcher.
_EXEMPT_ENDPOINTS = frozenset(
    {
        "main.api_ping",
        "main.api_identify",
        "main.desktop_alive",
    }
)


def generate_csrf_token() -> str:
    token = session.get(_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[_SESSION_KEY] = token
    return token


def _request_token() -> str | None:
    header = request.headers.get(_HEADER)
    if header:
        return header
    form_token = request.form.get(_FORM_FIELD)
    if form_token:
        return form_token
    data = request.get_json(silent=True)
    if isinstance(data, dict):
        return data.get(_FORM_FIELD)
    return None


def validate_csrf() -> None:
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return
    from flask import current_app

    if current_app.config.get("TESTING") or not current_app.config.get(
        "CSRF_ENABLED", True
    ):
        return
    if request.endpoint in _EXEMPT_ENDPOINTS:
        return
    expected = session.get(_SESSION_KEY)
    provided = _request_token()
    if not expected or not provided or not hmac.compare_digest(expected, provided):
        abort(400, description="CSRF validation failed")


def init_csrf(app: Flask) -> None:
    app.config.setdefault("CSRF_ENABLED", True)

    @app.before_request
    def _csrf_protect():
        validate_csrf()

    @app.context_processor
    def _inject_csrf():
        return {"csrf_token": generate_csrf_token}
