"""Desktop launcher session — browser heartbeat for start_app.sh shutdown."""

from __future__ import annotations

import os
import time

IDLE_SECONDS = 3
_last_seen: float | None = None
_stopped = False


def enabled() -> bool:
    return os.environ.get("BUNKERING_DESKTOP") == "1"


def record_heartbeat() -> None:
    global _last_seen, _stopped
    _stopped = False
    _last_seen = time.monotonic()


def record_stop() -> None:
    global _last_seen, _stopped
    _stopped = True
    _last_seen = None


def is_alive() -> bool:
    if not enabled() or _stopped or _last_seen is None:
        return False
    return (time.monotonic() - _last_seen) < IDLE_SECONDS
