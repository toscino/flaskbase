# flask-base Agent Primer

Minimal API reference for apps built on `flask_base` (`from flask_base import FlaskApp`).

## App Setup & CLI
- `app_manager = FlaskApp(app_name, demo_user="demo")`
- `app = app_manager.app` (expose WSGI `app` at module level for App Engine / gunicorn)
- `app_manager.run()` supports:
  - `python app.py --run` — local dev server (`GOOGLE_CLOUD_PROJECT` is optional unless using Firestore/LLM)
  - `python app.py --deploy [--yaml app.yaml] [--allow-default]` — App Engine deploy (defaults to `app.production.yaml` if present, else `app.yaml`). Reads `service:` and `GOOGLE_CLOUD_PROJECT` from the deploy yaml (falls back to `.env` for project). Refuses to deploy to `default` unless `--allow-default` is passed; named services deploy to `https://<service>-dot-<project>.appspot.com`.

## Pages & Routes
- `app_manager.page(template, permission=None, auth=False, root=False, layout="card")`
  - Route is inferred from filename (`my_page.html` → `/my-page`), or `/` when `root=True`. There is **no** `route=` parameter.
  - `permission`: `None` (public), `True` (any auth), or `"perm_name"` (specific permission; `"admin"` satisfies all).
  - `layout`: `"card"` (default 640px centered), `"wide"` (full-width with nav bar), or `"fullscreen"` / `"canvas"` (full-bleed, nav hidden).
- `@app_manager.route(path, methods=None, auth=None, limit=None)`
  - `methods` defaults to `["GET"]`; `auth` is `None | True | "perm_name"`; `limit` is a Flask-Limiter string (defaults to `"20 per minute"`, e.g. `"60 per minute"`).
- Helpers: `app_manager.current_user`, `app_manager.get_json()`, `app_manager.jsonify(...)`, `app_manager.logger`, `app_manager.db` (lazy Firestore), `app_manager.llm` (lazy Gen AI).

## Templates (`{% extends "base.html" %}`)
- Blocks: `title`, `favicon`, `head`, `styles` (raw CSS inside `<style>`), `layout`, `body_class`, `nav_title`, `nav_subtitle`, `nav_trailing`, `content`, `scripts`.
- Set layout either in Python (`page("game.html", root=True, layout="fullscreen")`) or in the template (`{% block layout %}fullscreen{% endblock %}`).
- Override favicon with `{% block favicon %}` (a default inline SVG favicon is built in).

## Environment Variables (`.env` / `app.yaml`)
- Required: `FLASK_SECRET`, `ADMIN_KEY`, `FLASK_BASE_KEY_PREFIX` (e.g. `APP_KEY_`).
- Optional user keys: `<PREFIX><USER>=<key>:<perm1>,<perm2>` (auth via `?key=<key>`).
- Optional in `.env` locally (only needed for local Firestore/LLM); for `--deploy`, set `GOOGLE_CLOUD_PROJECT` (and `service: <name>`) in `app.production.yaml`.

## Pinning in `requirements.txt`
- Pattern: `flask-base @ https://github.com/toscino/flaskbase/releases/download/v<VER>/flask_base-<VER>-py3-none-any.whl` (current version in `flask_base/pyproject.toml`, e.g. `0.5.0`; see `docs/PUBLISHING.md`).
