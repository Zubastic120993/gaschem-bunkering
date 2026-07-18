"""Desktop launcher session — browser heartbeat + idle/Quit shutdown."""

from __future__ import annotations

import os
import signal
import threading
import time

# Missed heartbeats after the UI closes (heartbeat interval is ~1.5s).
IDLE_SECONDS = 12

_last_seen: float | None = None
_stopped = False
_watchdog_started = False
_shutdown_scheduled = False
_lock = threading.Lock()


def enabled() -> bool:
    return os.environ.get("BUNKERING_DESKTOP") == "1"


def record_heartbeat() -> None:
    global _last_seen, _stopped
    with _lock:
        _stopped = False
        _last_seen = time.monotonic()
    ensure_watchdog()


def record_stop() -> None:
    global _last_seen, _stopped
    with _lock:
        _stopped = True
        _last_seen = None


def is_alive() -> bool:
    """True while the desktop UI has sent a recent heartbeat."""
    if not enabled():
        return False
    with _lock:
        if _stopped or _last_seen is None:
            return False
        age = time.monotonic() - _last_seen
    return age < IDLE_SECONDS


def should_shut_down() -> bool:
    """Stop after Quit, or after heartbeats go idle once the UI has connected."""
    if not enabled():
        return False
    with _lock:
        if _stopped:
            return True
        if _last_seen is None:
            return False
        age = time.monotonic() - _last_seen
    return age >= IDLE_SECONDS


def schedule_shutdown(delay: float = 0.35) -> None:
    """Terminate this process after the HTTP response can flush."""
    global _shutdown_scheduled
    if not enabled():
        return
    with _lock:
        if _shutdown_scheduled:
            return
        _shutdown_scheduled = True

    def _die() -> None:
        time.sleep(delay)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_die, name="desktop-shutdown", daemon=True).start()


def ensure_watchdog() -> None:
    """Background idle/Quit watcher (no-op unless BUNKERING_DESKTOP=1)."""
    global _watchdog_started
    if not enabled():
        return
    with _lock:
        if _watchdog_started:
            return
        _watchdog_started = True

    def _loop() -> None:
        while True:
            if should_shut_down():
                schedule_shutdown(0.2)
                return
            time.sleep(0.4)

    threading.Thread(target=_loop, name="desktop-watchdog", daemon=True).start()


def reset_for_tests() -> None:
    """Reset module state between unit tests (does not stop threads)."""
    global _last_seen, _stopped, _watchdog_started, _shutdown_scheduled
    with _lock:
        _last_seen = None
        _stopped = False
        _watchdog_started = False
        _shutdown_scheduled = False
