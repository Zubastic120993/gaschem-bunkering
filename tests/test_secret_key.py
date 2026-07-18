"""SECRET_KEY resolution."""

from app.secret_key import load_or_create_secret_key


def test_env_secret_key_preferred(monkeypatch, tmp_path):
    monkeypatch.setenv("BUNKERING_SECRET_KEY", "from-env-key")
    monkeypatch.setattr(
        "app.secret_key._default_secret_path", lambda: tmp_path / "secret_key"
    )
    assert load_or_create_secret_key() == "from-env-key"


def test_persists_generated_key(monkeypatch, tmp_path):
    path = tmp_path / "secret_key"
    monkeypatch.delenv("BUNKERING_SECRET_KEY", raising=False)
    monkeypatch.delenv("FLASK_SECRET_KEY", raising=False)
    monkeypatch.setattr("app.secret_key._default_secret_path", lambda: path)
    first = load_or_create_secret_key()
    second = load_or_create_secret_key()
    assert first == second
    assert len(first) >= 32
    assert path.read_text(encoding="utf-8").strip() == first
