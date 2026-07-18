import time

import app.desktop_session as ds


def test_should_not_shut_down_before_first_heartbeat(monkeypatch):
    monkeypatch.setenv("BUNKERING_DESKTOP", "1")
    ds.reset_for_tests()
    monkeypatch.setattr(ds, "ensure_watchdog", lambda: None)
    assert ds.should_shut_down() is False
    assert ds.is_alive() is False


def test_heartbeat_keeps_alive(monkeypatch):
    monkeypatch.setenv("BUNKERING_DESKTOP", "1")
    ds.reset_for_tests()
    monkeypatch.setattr(ds, "ensure_watchdog", lambda: None)
    ds.record_heartbeat()
    assert ds.is_alive() is True
    assert ds.should_shut_down() is False


def test_stop_requests_shutdown(monkeypatch):
    monkeypatch.setenv("BUNKERING_DESKTOP", "1")
    ds.reset_for_tests()
    monkeypatch.setattr(ds, "ensure_watchdog", lambda: None)
    ds.record_heartbeat()
    ds.record_stop()
    assert ds.is_alive() is False
    assert ds.should_shut_down() is True


def test_idle_after_heartbeat(monkeypatch):
    monkeypatch.setenv("BUNKERING_DESKTOP", "1")
    ds.reset_for_tests()
    monkeypatch.setattr(ds, "ensure_watchdog", lambda: None)
    monkeypatch.setattr(ds, "IDLE_SECONDS", 0.05)
    ds.record_heartbeat()
    time.sleep(0.08)
    assert ds.is_alive() is False
    assert ds.should_shut_down() is True


def test_desktop_stop_route_schedules_shutdown(monkeypatch):
    monkeypatch.setenv("BUNKERING_DESKTOP", "1")
    ds.reset_for_tests()
    monkeypatch.setattr(ds, "ensure_watchdog", lambda: None)
    called = []

    def _mark(delay=0.35):
        called.append(delay)

    monkeypatch.setattr(ds, "schedule_shutdown", _mark)
    monkeypatch.setattr("app.routes.schedule_shutdown", _mark)

    from app import create_app

    app = create_app(testing=True)
    client = app.test_client()
    res = client.post("/api/desktop-stop")
    assert res.status_code == 204
    assert called
    assert ds.should_shut_down() is True


def test_desktop_apis_404_when_not_desktop(monkeypatch):
    monkeypatch.delenv("BUNKERING_DESKTOP", raising=False)
    ds.reset_for_tests()

    from app import create_app

    app = create_app(testing=True)
    client = app.test_client()
    assert client.post("/api/desktop-heartbeat").status_code == 404
    assert client.post("/api/desktop-stop").status_code == 404
