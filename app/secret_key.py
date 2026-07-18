"""Resolve Flask SECRET_KEY from env or a persisted local file."""

from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path


def _default_secret_path() -> Path:
    if sys.platform == "darwin":
        support = Path.home() / "Library" / "Application Support" / "Bunkering Monitor"
        support.mkdir(parents=True, exist_ok=True)
        return support / "secret_key"
    from app.db import DATA_DIR

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / ".secret_key"


def load_or_create_secret_key() -> str:
    """Prefer BUNKERING_SECRET_KEY / FLASK_SECRET_KEY; else reuse or create a local key."""
    for name in ("BUNKERING_SECRET_KEY", "FLASK_SECRET_KEY"):
        value = (os.environ.get(name) or "").strip()
        if value:
            return value

    path = _default_secret_path()
    if path.is_file():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing

    key = secrets.token_hex(32)
    path.write_text(key + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return key
