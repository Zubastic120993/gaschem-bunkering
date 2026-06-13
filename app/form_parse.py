"""Parse user-entered form values (supports comma decimals)."""
from __future__ import annotations

from datetime import time


def parse_float(v) -> float | None:
    if v is None or v == "":
        return None
    s = str(v).strip().replace("\u00a0", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        if "." in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        else:
            s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def parse_time(v) -> time | None:
    if not v or not str(v).strip():
        return None
    parts = str(v).strip().split(":")
    try:
        return time(int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)
    except (ValueError, IndexError):
        return None
