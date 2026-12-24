"""HAIBA BRAND store: Flask application factory."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, render_template, request

ROOT = Path(__file__).resolve().parent.parent


def _secret_key(instance: Path) -> str:
    """Server-side secret: from the environment, else generated once on disk."""
    env = os.environ.get("HAIBA_SECRET_KEY")
    if env:
        return env
    path = instance / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip()


def create_app(config=None):
    config = dict(config or {})
    instance = Path(config.get("INSTANCE_DIR") or os.environ.get("HAIBA_DATA_DIR") or ROOT / "instance")
    app = Flask(__name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static"))
    instance.mkdir(parents=True, exist_ok=True)
    (instance / "uploads").mkdir(exist_ok=True)

    app.config.update(
        SECRET_KEY=_secret_key(instance),
        DATABASE=str(instance / "haiba.db"),
        DATABASE_URL=os.environ.get("DATABASE_URL", "").strip(),
        UPLOAD_DIR=str(instance / "uploads"),
        PERMANENT_SESSION_LIFETIME=timedelta(days=90),
        MAX_CONTENT_LENGTH=40 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HAIBA_SECURE_COOKIES") == "1",
        SESSION_COOKIE_NAME="haiba_session",
        ADMIN_PATH="/" + os.environ.get("HAIBA_ADMIN_PATH", "admin").strip("/"),
        SITE_URL=os.environ.get("HAIBA_SITE_URL", "").rstrip("/"),
        SEED_SAMPLE_DATA=True,
    )
    app.config.update(config)

    if os.environ.get("HAIBA_TRUST_PROXY") == "1":
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from . import admin, db, i18n, public, security, seed

    db.init_app(app)
    i18n.init_app(app)
    security.init_app(app)
    app.register_blueprint(public.bp)
    app.register_blueprint(admin.bp, url_prefix=app.config["ADMIN_PATH"])

    with app.app_context():
        db.create_schema()
        if app.config["SEED_SAMPLE_DATA"]:
            seed.seed_if_empty()

    def error_page(code):
        def handler(error):
            return render_template("public/error.html", code=code), code
        return handler

    for code in (400, 403, 404, 413, 429, 500):
        app.register_error_handler(code, error_page(code))

    return app
