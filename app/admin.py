"""Owner-only dashboard. Every view except login needs the 'owner' role."""
import hmac
import hashlib
import smtplib
import ssl
from email.message import EmailMessage
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from . import catalog, db, media, security, whatsapp
from .i18n import languages, money, tr
from .security import owner_required

bp = Blueprint("admin", __name__)

STATUSES = {
    "submitted": "Sent from website (not confirmed)",
    "confirmed": "Confirmed on WhatsApp",
    "preparing": "Preparing",
    "shipped": "Shipped",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}


@bp.app_context_processor
def shared():
    if request.blueprint != "admin":
        return {}
    pending = 0
    if security.current_admin():
        pending = db.one("SELECT COUNT(*) AS n FROM orders WHERE status = 'submitted'")["n"]
    return {"admin": g.get("admin"), "STATUSES": STATUSES, "langs": languages(), "pending_count": pending,
            "amount": to_text, "content": db.loads}


# ----- form helpers ----------------------------------------------------------

def decimals() -> int:
    return int(db.settings().get("currency_decimals", 2))


def to_minor(text, required=False):
    text = (text or "").strip().replace(",", "")
    if not text:
        if required:
            raise ValueError("Enter a price.")
        return None
    if not re.fullmatch(r"\d{1,10}(\.\d{1,3})?", text):
        raise ValueError(f"“{text}” is not a valid amount. Use digits, e.g. 120 or 120.50.")
    return round(float(text) * 10 ** decimals())


def to_text(minor):
    if minor is None:
        return ""
    value = f"{minor / 10 ** decimals():.{decimals()}f}"
    return value[:-3] if value.endswith(".00") else value


def translations(prefix, fields):
    """Read inputs named <prefix><lang>_<field> into {lang: {field: value}}."""
    return {code: {f: request.form.get(f"{prefix}{code}_{f}", "").replace("\r\n", "\n").strip()
                   for f in fields} for code, _ in languages()}


def slugify(text, table, current_id=None):
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or secrets.token_hex(4)
    slug, n = base, 2
    reserved = catalog.VIRTUAL if table == "collections" else ()
    while slug in reserved or db.one(f"SELECT 1 FROM {table} WHERE slug = ? AND id IS NOT ?", (slug, current_id)):
        slug, n = f"{base}-{n}", n + 1
    return slug


def to_int(text, default=0):
    try:
        return max(-10 ** 9, min(10 ** 9, int(str(text).strip())))
    except ValueError:
        return default


def replace_image(field, current):
    upload = request.files.get(field)
    if upload and upload.filename:
        name = media.save_upload(upload)
        media.delete_upload(current)
        return name
    if request.form.get(f"remove_{field}"):
        media.delete_upload(current)
        return ""
    return current



def _send_owner_reset_email(recipient, reset_url):
    """Send a short-lived owner password reset link using Gmail SMTP."""
    host = os.environ.get("HAIBA_SMTP_HOST", "smtp.gmail.com")
    port = int(os.environ.get("HAIBA_SMTP_PORT", "587"))
    username = os.environ.get("HAIBA_SMTP_USER", "")
    password = os.environ.get("HAIBA_SMTP_PASSWORD", "")
    sender = os.environ.get("HAIBA_EMAIL_FROM", username)
    if not all((username, password, sender)):
        current_app.logger.error("Owner reset email is not configured (SMTP credentials missing).")
        return False
    message = EmailMessage()
    message["Subject"] = "Reset your HAIBA owner password"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        "A password reset was requested for your HAIBA owner account.\\n\\n"
        f"Use this one-time link within 30 minutes:\\n{reset_url}\\n\\n"
        "If you did not request this, ignore this email."
    )
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)
        return True
    except Exception:
        current_app.logger.exception("Could not send HAIBA owner password reset email.")
        return False


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        supplied = request.form.get("email", "").strip().lower()
        configured = os.environ.get("HAIBA_OWNER_EMAIL", "").strip().lower()
        owner = db.one("SELECT id FROM admins WHERE role = 'owner' ORDER BY id LIMIT 1")
        # Always show the same response, whether or not the address matches.
        if owner and configured and supplied == configured:
            db.execute("DELETE FROM owner_reset_tokens WHERE expires_at < ? OR used_at <> ''",
                       (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),))
            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
            expires = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("INSERT INTO owner_reset_tokens (admin_id, token_hash, expires_at, used_at) VALUES (?,?,?, '')",
                       (owner["id"], token_hash, expires))
            reset_url = url_for("admin.reset_password", token=token, _external=True)
            _send_owner_reset_email(configured, reset_url)
        flash("If the address matches the HAIBA owner account, a reset link will be sent.", "ok")
        return redirect(url_for("admin.forgot_password"))
    return render_template("admin/forgot_password.html")


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    row = db.one(
        "SELECT t.id AS token_id, t.admin_id FROM owner_reset_tokens t "
        "JOIN admins a ON a.id = t.admin_id WHERE t.token_hash = ? AND t.used_at = '' "
        "AND t.expires_at > ? AND a.role = 'owner' LIMIT 1",
        (token_hash, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
    )
    if not row:
        return render_template("admin/reset_password.html", invalid=True), 400
    if request.method == "POST":
        password = request.form.get("password", "")
        repeated = request.form.get("repeat", "")
        if len(password) < security.MIN_PASSWORD:
            flash(f"The new password needs at least {security.MIN_PASSWORD} characters.", "error")
        elif len(password) > 200:
            flash("The password is too long.", "error")
        elif password != repeated:
            flash("The two passwords do not match.", "error")
        else:
            db.execute("UPDATE admins SET password_hash = ?, session_version = session_version + 1 WHERE id = ?",
                       (security.hash_password(password), row["admin_id"]))
            db.execute("UPDATE owner_reset_tokens SET used_at = ? WHERE id = ?",
                       (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), row["token_id"]))
            db.execute("DELETE FROM owner_reset_tokens WHERE admin_id = ?", (row["admin_id"],))
            flash("Password reset successfully. Sign in with your new password.", "ok")
            return redirect(url_for("admin.login"))
    return render_template("admin/reset_password.html", invalid=False)


# ----- login -----------------------------------------------------------------

@bp.route("/login", methods=["GET", "POST"])
def login():
    if security.current_admin():
        return redirect(url_for("admin.dashboard"))
    error = None
    no_admin = db.one("SELECT 1 FROM admins WHERE role = 'owner' LIMIT 1") is None
    if request.method == "POST":
        ip_key = f"login-ip:{request.remote_addr}"
        if security.throttled(ip_key, 5, 900):
            error = "Too many attempts. Wait 15 minutes and try again."
        else:
            admin = security.authenticate_owner(request.form.get("password", "")[:200])
            if admin:
                security.log_in(admin)
                return redirect(url_for("admin.dashboard"))
            security.record_attempt(ip_key)
            error = "Wrong password."
    can_setup = bool(os.environ.get("HAIBA_OWNER_SETUP_TOKEN")) and no_admin
    return render_template("admin/login.html", error=error, no_admin=no_admin, can_setup=can_setup), 401 if error else 200


@bp.route("/first-owner", methods=["GET", "POST"])
def first_owner():
    """One-time owner setup, enabled only by a server-side token and an empty admin table."""
    if db.one("SELECT 1 FROM admins WHERE role = 'owner' LIMIT 1"):
        abort(404)
    expected = os.environ.get("HAIBA_OWNER_SETUP_TOKEN", "")
    if not expected:
        abort(404)

    error = None
    if request.method == "POST":
        supplied = request.form.get("setup_token", "")
        if not hmac.compare_digest(supplied, expected):
            error = "The setup code is not correct."
        else:
            password = request.form.get("password", "")
            repeated = request.form.get("repeat", "")
            if password != repeated:
                error = "The two passwords do not match."
            elif len(password) > 200:
                error = "The password is too long."
            else:
                try:
                    # Keep the legacy username column internally for database compatibility;
                    # the owner no longer needs to enter or remember a username.
                    security.create_admin("owner", password, role="owner")
                    admin = db.one("SELECT * FROM admins WHERE role = 'owner' ORDER BY id LIMIT 1")
                    security.log_in(admin)
                    return redirect(url_for("admin.dashboard"))
                except ValueError as exc:
                    error = str(exc)
    return render_template("admin/first_owner.html", error=error), 200 if not error else 400


@bp.post("/logout")
@owner_required
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


@bp.route("/account", methods=["GET", "POST"])
@owner_required
def account():
    if request.method == "POST":
        new = request.form.get("new", "")
        if not check_password_hash(g.admin["password_hash"], request.form.get("current", "")):
            flash("The current password is wrong.", "error")
        elif len(new) < security.MIN_PASSWORD:
            flash(f"The new password needs at least {security.MIN_PASSWORD} characters.", "error")
        elif new != request.form.get("repeat"):
            flash("The two new passwords do not match.", "error")
        else:
            db.execute("UPDATE admins SET password_hash = ?, session_version = session_version + 1 WHERE id = ?",
                       (security.hash_password(new), g.admin["id"]))
            security.log_in(db.one("SELECT * FROM admins WHERE id = ?", (g.admin["id"],)))
            flash("Password changed. Other devices have been signed out.", "ok")
        return redirect(url_for("admin.account"))
    return render_template("admin/account.html")


# ----- overview --------------------------------------------------------------

@bp.get("/")
@owner_required
def dashboard():
    marks = ",".join("?" * len(catalog.SOLD_STATUSES))
    totals = db.one(f"SELECT COUNT(*) AS n, COALESCE(SUM(total),0) AS s FROM orders WHERE status IN ({marks})",
                    catalog.SOLD_STATUSES)
    since = (datetime.now(timezone.utc) - timedelta(days=13)).strftime("%Y-%m-%d")
    by_day = {r["day"]: r for r in db.query(
        f"SELECT substr(created_at,1,10) AS day, COUNT(*) AS n, SUM(total) AS s FROM orders "
        f"WHERE status IN ({marks}) AND created_at >= ? GROUP BY day", (*catalog.SOLD_STATUSES, since))}
    days = []
    for offset in range(13, -1, -1):
        day = (datetime.now(timezone.utc).date() - timedelta(days=offset)).isoformat()
        row = by_day.get(day)
        days.append({"day": day, "total": row["s"] if row else 0, "count": row["n"] if row else 0})
    top = db.query(
        f"SELECT i.name, SUM(i.qty) AS units, SUM(i.line_total) AS s FROM order_items i "
        f"JOIN orders o ON o.id = i.order_id WHERE o.status IN ({marks}) "
        f"GROUP BY i.product_id, i.name ORDER BY units DESC LIMIT 6", catalog.SOLD_STATUSES)
    low = db.query(
        "SELECT p.id, p.i18n, v.size, c.i18n AS color, v.stock FROM variants v JOIN products p ON p.id=v.product_id "
        "JOIN colors c ON c.id=v.color_id WHERE p.active=1 AND v.stock <= 2 ORDER BY v.stock, p.id LIMIT 12")
    s = db.settings()
    todo = []
    if not whatsapp.normalize_number(s.get("whatsapp_number", "")):
        todo.append(("Add your WhatsApp number. Customers cannot order until you do.", url_for("admin.settings")))
    if db.one("SELECT 1 FROM products WHERE sample = 1"):
        todo.append(("The store still shows sample products and artwork. Replace or remove them.",
                     url_for("admin.products")))
    if not db.one("SELECT 1 FROM zones WHERE active = 1"):
        todo.append(("No delivery fee is set. Orders say “to be confirmed”.", url_for("admin.delivery")))
    if any("[" in (r["i18n"] or "") for r in db.query("SELECT i18n FROM pages")):
        todo.append(("Policy pages still contain [placeholders].", url_for("admin.pages")))
    return render_template("admin/dashboard.html", totals=totals, days=days,
                           peak=max([d["total"] for d in days] + [1]), top=top, low=low, todo=todo,
                           recent=db.query("SELECT * FROM orders ORDER BY id DESC LIMIT 6"))


# ----- products --------------------------------------------------------------

@bp.get("/products")
@owner_required
def products():
    search = request.args.get("q", "").strip().casefold()
    rows = catalog.decorate(db.query("SELECT * FROM products ORDER BY position, id DESC"))
    if search:
        rows = [p for p in rows if search in (p["i18n"] + p["sku"]).casefold()]
    return render_template("admin/products.html", products=rows, search=search,
                           has_samples=any(p["sample"] for p in rows))


def _product_form(product_id):
    """Validate and save the whole product form in one transaction."""
    form = request.form
    content = translations("", ("name", "description", "specs"))
    name = content["en"]["name"] or next((c["name"] for c in content.values() if c["name"]), "")
    if not name:
        raise ValueError("Give the product a name.")
    price = to_minor(form.get("price"), required=True)
    sizes = list(dict.fromkeys(s.strip()[:12] for s in form.get("sizes", "").split(",") if s.strip()))[:20]
    if not sizes:
        raise ValueError("Add at least one size (for example: 30, 32, 34).")
    if any(set(s) & set('|[]"<>') for s in sizes):
        raise ValueError("Sizes cannot contain | [ ] \" < >.")
    colors = []
    for key in form.getlist("color_key")[:12]:
        if not re.fullmatch(r"n?\d{1,12}", key):
            abort(400)
        names = translations(f"color_{key}_", ("name",))
        hexa = form.get(f"color_{key}_hex", "")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", hexa):
            raise ValueError("Pick a colour swatch for every colour.")
        if not any(n["name"] for n in names.values()):
            raise ValueError("Give every colour a name.")
        colors.append((key, hexa, names))
    if not colors:
        raise ValueError("Add at least one colour.")

    uploads = [f for f in request.files.getlist("photos") if f and f.filename][:12]
    saved = []
    try:
        for upload in uploads:
            saved.append(media.save_upload(upload))
    except ValueError:
        for filename in saved:
            media.delete_upload(filename)
        raise

    conn = db.get_db()
    removed_files = []
    with conn:
        fields = (slugify(form.get("slug") or content["en"]["name"] or name, "products", product_id),
                  form.get("sku", "").strip()[:40], price, int("active" in form), int("featured" in form),
                  int("is_new" in form), int("bestseller" in form), to_int(form.get("position")),
                  db.dumps(content))
        if product_id is None:
            product_id = conn.execute(
                "INSERT INTO products (slug, sku, price, active, featured, is_new, bestseller, position, "
                "i18n, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)", (*fields, db.now())).lastrowid
        else:
            conn.execute(
                "UPDATE products SET slug=?, sku=?, price=?, active=?, featured=?, is_new=?, bestseller=?, "
                "position=?, i18n=?, sample=? WHERE id=?",
                (*fields, int("sample" in form), product_id))
        conn.execute("DELETE FROM product_collections WHERE product_id = ?", (product_id,))
        for cid in form.getlist("collections"):
            conn.execute("INSERT OR IGNORE INTO product_collections SELECT ?, id FROM collections WHERE id = ?",
                         (product_id, to_int(cid)))

        existing = {str(r["id"]) for r in conn.execute("SELECT id FROM colors WHERE product_id = ?", (product_id,))}
        color_ids = {}
        for position, (key, hexa, names) in enumerate(colors):
            if key in existing:
                conn.execute("UPDATE colors SET hex=?, position=?, i18n=? WHERE id=?",
                             (hexa, position, db.dumps(names), int(key)))
                color_ids[key] = int(key)
            else:
                color_ids[key] = conn.execute(
                    "INSERT INTO colors (product_id, hex, position, i18n) VALUES (?,?,?,?)",
                    (product_id, hexa, position, db.dumps(names))).lastrowid
        for old in existing - set(color_ids):
            conn.execute("DELETE FROM colors WHERE id = ?", (int(old),))

        keep = []
        for c_index, (key, _, _) in enumerate(colors):
            for s_index, size in enumerate(sizes):
                stock = max(0, min(100000, to_int(form.get(f"stock[{key}|{size}]"))))
                conn.execute(
                    "INSERT INTO variants (product_id, color_id, size, position, stock) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(product_id, color_id, size) DO UPDATE SET stock=excluded.stock, "
                    "position=excluded.position",
                    (product_id, color_ids[key], size, c_index * 100 + s_index, stock))
                keep.append(conn.execute("SELECT id FROM variants WHERE product_id=? AND color_id=? AND size=?",
                                         (product_id, color_ids[key], size)).fetchone()["id"])
        conn.execute(f"DELETE FROM variants WHERE product_id = ? AND id NOT IN ({','.join('?' * len(keep))})",
                     (product_id, *keep))

        for image in conn.execute("SELECT * FROM images WHERE product_id = ?", (product_id,)).fetchall():
            iid = image["id"]
            if form.get(f"image_{iid}_delete"):
                conn.execute("DELETE FROM images WHERE id = ?", (iid,))
                removed_files.append(image["file"])
                continue
            color_key = form.get(f"image_{iid}_color", "")
            conn.execute("UPDATE images SET position=?, color_id=? WHERE id=?",
                         (to_int(form.get(f"image_{iid}_position")), color_ids.get(color_key), iid))
        position = conn.execute("SELECT COALESCE(MAX(position),0) AS p FROM images WHERE product_id=?",
                                (product_id,)).fetchone()["p"]
        for offset, filename in enumerate(saved, 1):
            conn.execute("INSERT INTO images (product_id, file, position) VALUES (?,?,?)",
                         (product_id, filename, position + offset))
    for filename in removed_files:
        media.delete_upload(filename)
    return product_id


@bp.route("/products/new", methods=["GET", "POST"], defaults={"product_id": None})
@bp.route("/products/<int:product_id>", methods=["GET", "POST"])
@owner_required
def product_edit(product_id):
    row = None
    if product_id is not None:
        row = db.one("SELECT * FROM products WHERE id = ?", (product_id,))
        if row is None:
            abort(404)
    if request.method == "POST":
        try:
            saved_id = _product_form(product_id)
            flash("Product saved.", "ok")
            return redirect(url_for("admin.product_edit", product_id=saved_id))
        except ValueError as exc:
            flash(str(exc) + " Nothing was saved.", "error")

    data = {"id": product_id, "i18n": {}, "price": "", "active": 1, "featured": 0, "is_new": 0,
            "bestseller": 0, "sample": 0, "position": 0, "sku": "", "slug": ""}
    colors, sizes, stock, images, chosen = [], [], {}, [], set()
    if row is not None:
        data.update(dict(row), i18n=db.loads(row["i18n"]), price=to_text(row["price"]))
        colors = [{"key": str(c["id"]), "hex": c["hex"], "i18n": db.loads(c["i18n"])} for c in
                  db.query("SELECT * FROM colors WHERE product_id=? ORDER BY position, id", (product_id,))]
        for v in db.query("SELECT * FROM variants WHERE product_id=? ORDER BY position, id", (product_id,)):
            if v["size"] not in sizes:
                sizes.append(v["size"])
            stock[f"{v['color_id']}|{v['size']}"] = v["stock"]
        images = [dict(i, url=media.url_for_image(i["file"])) for i in
                  db.query("SELECT * FROM images WHERE product_id=? ORDER BY position, id", (product_id,))]
        chosen = {r["collection_id"] for r in
                  db.query("SELECT collection_id FROM product_collections WHERE product_id=?", (product_id,))}
    if request.method == "POST":  # keep what was typed after an error
        f = request.form
        data.update(i18n=translations("", ("name", "description", "specs")), price=f.get("price", ""),
                    sku=f.get("sku", ""), slug=f.get("slug", ""), position=f.get("position", 0),
                    **{k: int(k in f) for k in ("active", "featured", "is_new", "bestseller", "sample")})
        sizes = [s.strip() for s in f.get("sizes", "").split(",") if s.strip()]
        colors = [{"key": k, "hex": f.get(f"color_{k}_hex", "#111111"),
                   "i18n": translations(f"color_{k}_", ("name",))} for k in f.getlist("color_key")]
        stock = {key[6:-1]: value for key, value in f.items() if key.startswith("stock[")}
        chosen = {to_int(c) for c in f.getlist("collections")}
    if not colors and request.method == "GET":
        colors = [{"key": "n1", "hex": "#111111", "i18n": {"en": {"name": "Black"}, "ar": {"name": "أسود"}}}]
    all_collections = db.query("SELECT * FROM collections ORDER BY position, id")
    return render_template("admin/product_edit.html", p=data, colors=colors, sizes=sizes, stock=stock,
                           images=images, collections=all_collections, chosen=chosen, tr=tr)


@bp.post("/products/<int:product_id>/delete")
@owner_required
def product_delete(product_id):
    files = [r["file"] for r in db.query("SELECT file FROM images WHERE product_id = ?", (product_id,))]
    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    for filename in files:
        media.delete_upload(filename)
    flash("Product deleted. Past orders keep their details.", "ok")
    return redirect(url_for("admin.products"))


@bp.post("/products/remove-samples")
@owner_required
def remove_samples():
    from .seed import remove_samples as remove
    remove()
    flash("Sample products and sample lookbook entries removed.", "ok")
    return redirect(url_for("admin.products"))


# ----- collections -----------------------------------------------------------

@bp.route("/collections", methods=["GET", "POST"])
@owner_required
def collections():
    if request.method == "POST":
        cid = to_int(request.form.get("id")) or None
        row = db.one("SELECT * FROM collections WHERE id = ?", (cid,)) if cid else None
        if request.form.get("delete") and row:
            db.execute("DELETE FROM collections WHERE id = ?", (cid,))
            media.delete_upload(row["image"])
            flash("Collection deleted. Its products are still in the store.", "ok")
            return redirect(url_for("admin.collections"))
        content = translations("", ("name", "text"))
        name = content["en"]["name"] or next((c["name"] for c in content.values() if c["name"]), "")
        try:
            if not name:
                raise ValueError("Give the collection a name.")
            image = replace_image("image", row["image"] if row else "")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.collections"))
        values = (to_int(request.form.get("position")), int("active" in request.form),
                  int("featured" in request.form), image, db.dumps(content))
        if row:
            db.execute("UPDATE collections SET position=?, active=?, featured=?, image=?, i18n=? WHERE id=?",
                       (*values, cid))
        else:
            db.execute("INSERT INTO collections (position, active, featured, image, i18n, slug) "
                       "VALUES (?,?,?,?,?,?)", (*values, slugify(name, "collections")))
        flash("Collection saved.", "ok")
        return redirect(url_for("admin.collections"))
    rows = db.query("SELECT * FROM collections ORDER BY position, id")
    return render_template("admin/collections.html", rows=rows)


# ----- orders ----------------------------------------------------------------

@bp.get("/orders")
@owner_required
def orders():
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip()[:60]
    since, until = request.args.get("from", ""), request.args.get("to", "")
    sql, args = "SELECT * FROM orders WHERE 1=1", []
    if status in STATUSES:
        sql, args = sql + " AND status = ?", args + [status]
    if search:
        like = f"%{search}%"
        sql += (" AND (ref LIKE ? OR customer_name LIKE ? OR phone LIKE ? OR id IN "
                "(SELECT order_id FROM order_items WHERE name LIKE ?))")
        args += [like] * 4
    if since:
        sql, args = sql + " AND created_at >= ?", args + [since]
    if until:
        sql, args = sql + " AND created_at <= ?", args + [until + " 23:59:59"]
    rows = db.query(sql + " ORDER BY id DESC LIMIT 300", args)
    return render_template("admin/orders.html", rows=rows, status=status, search=search,
                           since=since, until=until)


def _set_status(order, new):
    """Stock leaves when an order is confirmed and returns if it is cancelled
    or moved back to 'submitted'."""
    takes = new in catalog.SOLD_STATUSES
    conn = db.get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        current = conn.execute("SELECT stock_taken FROM orders WHERE id = ?", (order["id"],)).fetchone()
        items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order["id"],)).fetchall()
        if takes and not current["stock_taken"]:
            for item in items:
                done = conn.execute("UPDATE variants SET stock = stock - ? WHERE id = ? AND stock >= ?",
                                    (item["qty"], item["variant_id"], item["qty"])).rowcount
                if not done:
                    raise ValueError(f"Not enough stock for {item['name']} ({item['size']}, {item['color']}). "
                                     "Update the stock first.")
        elif not takes and current["stock_taken"]:
            for item in items:
                conn.execute("UPDATE variants SET stock = stock + ? WHERE id = ?",
                             (item["qty"], item["variant_id"]))
        conn.execute("UPDATE orders SET status = ?, stock_taken = ?, updated_at = ? WHERE id = ?",
                     (new, int(takes), db.now(), order["id"]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


@bp.route("/orders/<int:order_id>", methods=["GET", "POST"])
@owner_required
def order_detail(order_id):
    order = db.one("SELECT * FROM orders WHERE id = ?", (order_id,))
    if order is None:
        abort(404)
    if request.method == "POST":
        db.execute("UPDATE orders SET owner_note = ? WHERE id = ?",
                   (request.form.get("owner_note", "")[:1000], order_id))
        new = request.form.get("status")
        if new in STATUSES and new != order["status"]:
            try:
                _set_status(order, new)
                flash(f"Order marked: {STATUSES[new]}.", "ok")
            except ValueError as exc:
                flash(str(exc), "error")
        else:
            flash("Note saved.", "ok")
        return redirect(url_for("admin.order_detail", order_id=order_id))
    items = db.query("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
    return render_template("admin/order_detail.html", o=order, items=items,
                           chat=whatsapp.chat_url(order["phone"]))


# ----- delivery & discounts --------------------------------------------------

@bp.route("/delivery", methods=["GET", "POST"])
@owner_required
def delivery():
    if request.method == "POST":
        zid = to_int(request.form.get("id")) or None
        if request.form.get("delete"):
            db.execute("DELETE FROM zones WHERE id = ?", (zid,))
            flash("Delivery option deleted.", "ok")
            return redirect(url_for("admin.delivery"))
        try:
            content = translations("", ("name",))
            if not any(c["name"] for c in content.values()):
                raise ValueError("Name the delivery option (for example, the city).")
            fee = to_minor(request.form.get("fee"), required=True)
            free_over = to_minor(request.form.get("free_over"))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.delivery"))
        values = (fee, free_over, int("active" in request.form), to_int(request.form.get("position")),
                  db.dumps(content))
        if zid:
            db.execute("UPDATE zones SET fee=?, free_over=?, active=?, position=?, i18n=? WHERE id=?",
                       (*values, zid))
        else:
            db.execute("INSERT INTO zones (fee, free_over, active, position, i18n) VALUES (?,?,?,?,?)", values)
        flash("Delivery option saved.", "ok")
        return redirect(url_for("admin.delivery"))
    return render_template("admin/delivery.html", rows=db.query("SELECT * FROM zones ORDER BY position, id"))


@bp.route("/discounts", methods=["GET", "POST"])
@owner_required
def discounts():
    if request.method == "POST":
        f = request.form
        did = to_int(f.get("id")) or None
        if f.get("delete"):
            db.execute("DELETE FROM discounts WHERE id = ?", (did,))
            flash("Discount deleted.", "ok")
            return redirect(url_for("admin.discounts"))
        try:
            kind = f.get("kind")
            if kind == "percent":
                value = to_int(f.get("value"))
                if not 1 <= value <= 100:
                    raise ValueError("A percentage must be between 1 and 100.")
            elif kind == "fixed":
                value = to_minor(f.get("value"), required=True)
                if value <= 0:
                    raise ValueError("The discount must be more than zero.")
            else:
                abort(400)
            minimum = to_minor(f.get("min_subtotal")) or 0
            for key in ("starts", "ends"):
                if f.get(key):
                    date.fromisoformat(f[key])
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.discounts"))
        values = (f.get("code", "").strip().upper()[:32], kind, value, minimum, f.get("starts", ""),
                  f.get("ends", ""), int("active" in f), db.dumps(translations("", ("name",))))
        if did:
            db.execute("UPDATE discounts SET code=?, kind=?, value=?, min_subtotal=?, starts=?, ends=?, "
                       "active=?, i18n=? WHERE id=?", (*values, did))
        else:
            db.execute("INSERT INTO discounts (code, kind, value, min_subtotal, starts, ends, active, i18n) "
                       "VALUES (?,?,?,?,?,?,?,?)", values)
        flash("Discount saved.", "ok")
        return redirect(url_for("admin.discounts"))
    return render_template("admin/discounts.html", rows=db.query("SELECT * FROM discounts ORDER BY id"))


# ----- lookbook, homepage, pages, settings -----------------------------------

@bp.route("/lookbook", methods=["GET", "POST"])
@owner_required
def lookbook():
    if request.method == "POST":
        f = request.form
        lid = to_int(f.get("id")) or None
        row = db.one("SELECT * FROM looks WHERE id = ?", (lid,)) if lid else None
        if f.get("delete") and row:
            db.execute("DELETE FROM looks WHERE id = ?", (lid,))
            media.delete_upload(row["image"])
            flash("Lookbook entry deleted.", "ok")
            return redirect(url_for("admin.lookbook"))
        try:
            image = replace_image("image", row["image"] if row else "")
            if not image:
                raise ValueError("Choose a photo.")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.lookbook"))
        product_id = to_int(f.get("product_id")) or None
        if product_id and not db.one("SELECT 1 FROM products WHERE id = ?", (product_id,)):
            product_id = None
        values = ("campaign" if f.get("kind") == "campaign" else "look", image, to_int(f.get("position")),
                  int("active" in f), product_id, db.dumps(translations("", ("title", "text"))))
        if row:
            db.execute("UPDATE looks SET kind=?, image=?, position=?, active=?, product_id=?, i18n=? WHERE id=?",
                       (*values, lid))
        else:
            db.execute("INSERT INTO looks (kind, image, position, active, product_id, i18n) VALUES (?,?,?,?,?,?)",
                       values)
        flash("Lookbook saved.", "ok")
        return redirect(url_for("admin.lookbook"))
    return render_template("admin/lookbook.html",
                           rows=db.query("SELECT * FROM looks ORDER BY position, id"),
                           products=db.query("SELECT id, i18n FROM products ORDER BY position, id"), tr=tr)


HOME_TEXT = {"hero": ("title", "subtitle"), "announcement": ("text",), "intro": ("title", "body")}
HOME_IMAGES = ("hero_left", "hero_right", "intro_image", "hero_background_image")
HERO_COLOR_DEFAULTS = {"hero_background_color": "#e9edf3", "hero_overlay_color": "#101e35"}
HERO_OVERLAY_LEVELS = ("0", "0.15", "0.30", "0.45", "0.60", "0.75", "0.90")


@bp.route("/homepage", methods=["GET", "POST"])
@owner_required
def homepage():
    if request.method == "POST":
        values = {key: translations(f"{key}_", fields) for key, fields in HOME_TEXT.items()}
        values["announcement_on"] = "announcement_on" in request.form
        for field, default in HERO_COLOR_DEFAULTS.items():
            value = request.form.get(field, default).strip()
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                flash("Choose a valid colour for the homepage hero.", "error")
                return redirect(url_for("admin.homepage"))
            values[field] = value.lower()
        opacity = request.form.get("hero_overlay_opacity", "0.60")
        if opacity not in HERO_OVERLAY_LEVELS:
            flash("Choose a valid overlay strength.", "error")
            return redirect(url_for("admin.homepage"))
        values["hero_overlay_opacity"] = opacity
        mode = request.form.get("hero_background_mode", "color")
        if mode not in ("image", "color"):
            flash("Choose a valid homepage background mode.", "error")
            return redirect(url_for("admin.homepage"))
        values["hero_background_mode"] = mode
        try:
            for field in HOME_IMAGES:
                values[field] = replace_image(field, db.settings().get(field, ""))
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.homepage"))
        db.save_settings(values)
        flash("Homepage updated.", "ok")
        return redirect(url_for("admin.homepage"))
    return render_template("admin/homepage.html", s=db.settings(), images=HOME_IMAGES,
                           overlay_levels=HERO_OVERLAY_LEVELS)


@bp.route("/pages", methods=["GET", "POST"])
@owner_required
def pages():
    from .public import PAGES
    if request.method == "POST":
        slug = request.form.get("slug")
        if slug not in PAGES:
            abort(400)
        db.execute("INSERT INTO pages (slug, i18n) VALUES (?, ?) ON CONFLICT(slug) DO UPDATE SET i18n=excluded.i18n",
                   (slug, db.dumps(translations("", ("title", "body")))))
        flash("Page saved.", "ok")
        return redirect(url_for("admin.pages") + f"#{slug}")
    rows = {r["slug"]: db.loads(r["i18n"]) for r in db.query("SELECT * FROM pages")}
    return render_template("admin/pages.html", slugs=PAGES, rows=rows)


SOCIAL = ("instagram", "facebook", "tiktok", "x", "snapchat")


@bp.route("/settings", methods=["GET", "POST"])
@owner_required
def settings():
    if request.method == "POST":
        f = request.form
        raw = f.get("whatsapp_number", "").strip()
        number = whatsapp.normalize_number(raw)
        if raw and not number:
            flash("That WhatsApp number is not valid. Use the international format, e.g. +249 91 234 5678. "
                  "Nothing was saved.", "error")
            return redirect(url_for("admin.settings"))
        links = {}
        for key in SOCIAL:
            value = f.get(key, "").strip()
            if value and not re.match(r"https://[^\s\"'<>]+$", value):
                flash(f"The {key} link must start with https:// — nothing was saved.", "error")
                return redirect(url_for("admin.settings"))
            links[key] = value
        new_decimals = 0 if f.get("currency_decimals") == "0" else 2
        old_decimals = decimals()
        if new_decimals != old_decimals:
            _rescale_money(10 ** new_decimals / 10 ** old_decimals)
        wa_lang = f.get("wa_message_lang")
        db.save_settings({
            "whatsapp_number": number,
            "wa_message_lang": wa_lang if wa_lang in dict(languages()) else "customer",
            "currency": translations("currency_", ("symbol",)),
            "currency_decimals": new_decimals,
            "email": f.get("email", "").strip()[:120],
            "phone": f.get("phone", "").strip()[:40],
            "address": translations("address_", ("text",)),
            **links,
        })
        flash("Settings saved.", "ok")
        return redirect(url_for("admin.settings"))
    return render_template("admin/settings.html", s=db.settings(), social=SOCIAL)


def _rescale_money(factor):
    """Keep every price the same when the number of decimals changes."""
    conn = db.get_db()
    with conn:
        for table, column in (("products", "price"), ("zones", "fee"), ("zones", "free_over"),
                              ("discounts", "min_subtotal")):
            conn.execute(f"UPDATE {table} SET {column} = CAST(ROUND({column} * ?) AS INTEGER) "
                         f"WHERE {column} IS NOT NULL", (factor,))
        conn.execute("UPDATE discounts SET value = GREATEST(1, CAST(ROUND(value * ?) AS INTEGER)) WHERE kind='fixed'",
                     (factor,))
        for column in ("subtotal", "delivery_fee", "discount", "total"):
            conn.execute(f"UPDATE orders SET {column} = CAST(ROUND({column} * ?) AS INTEGER) "
                         f"WHERE {column} IS NOT NULL", (factor,))
        for column in ("unit_price", "line_total"):
            conn.execute(f"UPDATE order_items SET {column} = CAST(ROUND({column} * ?) AS INTEGER)", (factor,))
