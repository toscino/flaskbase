"""Smoke tests for the flask-base package."""

import pytest
from flask_base import FlaskApp
from flask_base.flask_base import deploy
from flask_base.flask_base.deploy import (
    format_app_url,
    read_service_name,
    read_yaml_project_id,
    set_gcloud_project,
)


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


def test_read_service_name_and_project_from_yaml(tmp_path):
    yaml_file = tmp_path / "app.production.yaml"
    yaml_file.write_text(
        """
# comment
service: "cathero" # inline comment
runtime: python311
env_variables:
  GOOGLE_CLOUD_PROJECT: "webprojects"
  FLASK_SECRET: "secret"
""",
        encoding="utf-8",
    )
    assert read_service_name(yaml_file) == "cathero"
    assert read_yaml_project_id(yaml_file) == "webprojects"
    assert format_app_url("webprojects", "cathero") == "https://cathero-dot-webprojects.appspot.com"
    assert format_app_url("webprojects", "default") == "https://webprojects.appspot.com"
    assert format_app_url("webprojects", None) == "https://webprojects.appspot.com"


def test_read_service_name_ignores_indented_and_missing(tmp_path):
    yaml_file = tmp_path / "app.yaml"
    yaml_file.write_text(
        """
runtime: python311
env_variables:
  service: not-top-level
""",
        encoding="utf-8",
    )
    assert read_service_name(yaml_file) is None
    assert read_yaml_project_id(yaml_file) is None


def test_deploy_refuses_default_without_allow_default(tmp_path, monkeypatch, capsys):
    yaml_file = tmp_path / "app.production.yaml"
    yaml_file.write_text(
        """
runtime: python311
env_variables:
  GOOGLE_CLOUD_PROJECT: "webprojects"
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)

    with pytest.raises(SystemExit) as exc:
        deploy.main()
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "Refusing to deploy to the 'default' App Engine service" in out
    assert "--allow-default" in out


def test_deploy_named_service_uses_yaml_project_and_prints_dot_url(tmp_path, monkeypatch, capsys):
    yaml_file = tmp_path / "app.production.yaml"
    yaml_file.write_text(
        """
service: cathero
runtime: python311
env_variables:
  GOOGLE_CLOUD_PROJECT: "webprojects"
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)

    commands: list[str] = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        class Result:
            returncode = 0
            stderr = ""
        return Result()

    monkeypatch.setattr(deploy.subprocess, "run", fake_run)

    deploy.main()
    assert commands == [
        "gcloud config set project webprojects",
        "gcloud app deploy app.production.yaml --quiet",
    ]
    out = capsys.readouterr().out
    assert "Deploying service 'cathero' to project 'webprojects'" in out
    assert "https://cathero-dot-webprojects.appspot.com" in out
