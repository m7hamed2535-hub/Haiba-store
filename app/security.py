"""Authentication, authorisation, CSRF, throttling and response headers."""
import hmac
import secrets
import time
from functools import wraps

from flask import abort, current_app, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import db

HASH_METHOD = "pbkdf2:sha256:600000"  # available on every Python build, including Pydroid
MIN_PASSWORD = 10
SESSION_IDLE_SECONDS = 14 * 24 * 60 * 60
_DUMMY_HASH = None


def hash_password(password: str) -> str:
    return generate_password_hash(password, method=HASH_METHOD)


def create_admin(username: str, password: str, role: str = "owner"):
    username = username.strip().lower()
    if len(username) < 3:
        raise ValueError("Username needs at least 3 characters.")
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Password needs at least {MIN_PASSWORD} characters.")
    db.execute(
        "INSERT INTO admins (username, password_hash, role, created_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(username) DO UPDATE SET password_hash = excluded.password_hash, "
        "role = excluded.role, session_version = admins.session_version + 1",
        (username, hash_password(password), role, db.now()),
    )


def throttled(key: str, limit: int, window: int) -> bool:
    db.execute("DELETE FROM throttle WHERE ts < ?", (time.time() - 86400,))
    row = db.one("SELECT COUNT(*) AS n FROM throttle WHERE key = ? AND ts > ?", (key, time.time() - window))
    return row["n"] >= limit


def record_attempt(key: str):
    db.execute("INSERT INTO throttle (key, ts) VALUES (?, ?)", (key, time.time()))


def authenticate_owner(password: str):
    """Authenticate the single owner account using its password only."""
    global _DUMMY_HASH
    admin = db.one("SELECT * FROM admins WHERE role = 'owner' ORDER BY id LIMIT 1")
    if admin is None:
        # Keep response timing similar even when no owner account exists.
        _DUMMY_HASH = _DUMMY_HASH or hash_password(secrets.token_hex(8))
        check_password_hash(_DUMMY_HASH, password)
        return None
    return admin if check_password_hash(admin["password_hash"], password) else None


def log_in(admin):
    session.clear()
    session.permanent = True
    session["admin_id"] = admin["id"]
    session["version"] = admin["session_version"]
    session["seen"] = time.time()


def current_admin():
    if "admin" not in g:
        g.admin = None
        admin_id = session.get("admin_id")
        if admin_id:
            row = db.one("SELECT * FROM admins WHERE id = ?", (admin_id,))
            fresh = time.time() - session.get("seen", 0) < SESSION_IDLE_SECONDS
            if row and fresh and row["session_version"] == session.get("version"):
                session["seen"] = time.time()
                g.admin = row
            else:
                session.clear()
    return g.admin


def owner_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        admin = current_admin()
        if admin is None:
            return redirect(url_for("admin.login"))
        if admin["role"] != "owner":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def protect_admin_posts():
        if request.method == "POST" and request.blueprint == "admin":
            sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
                abort(400)

    @app.after_request
    def headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )
        if current_app.config["SESSION_COOKIE_SECURE"]:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.blueprint == "admin":
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response
