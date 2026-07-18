"""CSRF protection and launcher identity probe."""


def test_api_identify_returns_app_name():
    from app import create_app

    app = create_app(testing=True)
    client = app.test_client()
    res = client.get("/api/identify")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert data["app"] == "gaschem-bunkering"


def test_desktop_alive_includes_identity():
    from app import create_app

    app = create_app(testing=True)
    client = app.test_client()
    res = client.get("/api/desktop-alive")
    assert res.status_code == 200
    data = res.get_json()
    assert data["app"] == "gaschem-bunkering"
    assert "alive" in data


def test_csrf_rejects_post_without_token():
    from app import create_app

    app = create_app(testing=False)
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()
    # Establish session + CSRF cookie/token via a GET page load.
    client.get("/operations")
    res = client.post("/operation/1/activate")
    assert res.status_code == 400


def test_csrf_accepts_post_with_token():
    from app import create_app

    app = create_app(testing=False)
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()
    page = client.get("/operations")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    marker = 'name="csrf-token" content="'
    assert marker in html
    token = html.split(marker, 1)[1].split('"', 1)[0]
    assert token
    res = client.post(
        "/operation/99999/activate",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    # Token valid — route runs (op missing → redirect), not CSRF 400.
    assert res.status_code in (302, 404)
    assert res.status_code != 400
