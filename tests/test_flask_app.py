"""Smoke tests for the flask-base package."""

import pytest
from flask_base import FlaskApp
from flask_base.flask_base.deploy import set_gcloud_project


def test_import_flask_app():
    assert FlaskApp is not None


def test_flask_app_version():
    from flask_base.flask_base import __version__

    assert __version__ == "0.4.0"


def test_flask_app_creates_app():
    manager = FlaskApp("Test App", demo_user="demo")
    assert manager.app is not None
    assert manager.app_name == "Test App"


def test_set_gcloud_project_optional_when_not_required(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    # Should return silently without exiting when required=False (--run)
    set_gcloud_project(required=False)


def test_set_gcloud_project_required_exits_when_missing(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    with pytest.raises(SystemExit) as exc:
        set_gcloud_project(required=True)
    assert exc.value.code == 1


def test_startup_links_shows_root_first_and_omits_admin_without_route():
    manager = FlaskApp("No Admin App")
    lines = manager._format_startup_links("http://127.0.0.1:8080")
    assert lines[0] == "Server running on http://127.0.0.1:8080/"
    assert not any("/admin" in line for line in lines)
    assert any("Alice: http://127.0.0.1:8080/?key=alice-test-key" in line for line in lines)


def test_startup_links_includes_admin_when_admin_route_exists():
    manager = FlaskApp("With Admin App")

    @manager.route("/admin", auth="admin")
    def admin_page():
        return "admin"

    lines = manager._format_startup_links("http://127.0.0.1:8080")
    assert lines[0] == "Server running on http://127.0.0.1:8080/"
    assert lines[1] == "Admin: http://127.0.0.1:8080/admin?key=test-admin-key"


def test_page_layout_modes_and_default_favicon(tmp_path, monkeypatch):
    templates_dir = tmp_path / "templates"
    templates_dir.mkdir()
    (templates_dir / "card_page.html").write_text(
        '{% extends "base.html" %}{% block content %}card{% endblock %}',
        encoding="utf-8",
    )
    (templates_dir / "game.html").write_text(
        '{% extends "base.html" %}{% block head %}<link rel="stylesheet" href="/static/game.css">{% endblock %}{% block content %}<canvas></canvas>{% endblock %}',
        encoding="utf-8",
    )
    (templates_dir / "block_override.html").write_text(
        '{% extends "base.html" %}{% block layout %}wide{% endblock %}{% block content %}dash{% endblock %}',
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)
    manager = FlaskApp("Layout App")
    manager.page("card_page.html", root=True)
    manager.page("game.html", layout="fullscreen")
    manager.page("block_override.html")

    client = manager.app.test_client()

    res_card = client.get("/")
    assert res_card.status_code == 200
    assert b'class="layout-card ' in res_card.data
    assert b'rel="icon" type="image/svg+xml"' in res_card.data

    res_game = client.get("/game")
    assert res_game.status_code == 200
    assert b'class="layout-fullscreen ' in res_game.data
    assert res_game.data.index(b"</style>") < res_game.data.index(b'/static/game.css')
    assert b"min-height: 100dvh;" in res_game.data
    assert b":where(body:not(.layout-fullscreen):not(.layout-canvas)) button:hover" in res_game.data

    res_wide = client.get("/block-override")
    assert res_wide.status_code == 200
    assert b'class="layout-wide ' in res_wide.data
