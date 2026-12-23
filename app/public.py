"""Customer-facing pages and the two small JSON endpoints used by the cart."""
import os
import re
import secrets
from urllib.parse import urlsplit

from flask import (Blueprint, Response, abort, current_app, g, jsonify, redirect,
                   render_template, request, send_from_directory, url_for, send_file)

from . import catalog, db, pricing, security, whatsapp, media
from .i18n import money, t, tr
from .media import url_for_image

bp = Blueprint("public", __name__)
PAGES = ("about", "faq", "shipping", "returns", "privacy", "terms")


def _whatsapp_number():
    """Prefer the saved dashboard number, with Render env as a reliable fallback."""
    saved = db.settings().get("whatsapp_number", "")
    raw = saved or os.environ.get("HAIBA_WHATSAPP_NUMBER", "")
    return whatsapp.normalize_number(raw)


@bp.app_context_processor
def shared():
    if request.blueprint == "admin":
        return {"image_url": url_for_image}
    s = db.settings()
    return {
        "image_url": url_for_image,
        "nav_collections": catalog.collections(),
        "wa_link": whatsapp.chat_url(_whatsapp_number()),
        "page_url": page_url,
        "absolute": absolute,
    }


def absolute(path):
    return (current_app.config["SITE_URL"] or request.url_root.rstrip("/")) + path


def page_url(code=None):
    path = request.path if not code else f"{request.path}?lang={code}"
    return absolute(path)


@bp.get("/")
def home():
    s = db.settings()
    best = catalog.products("best-sellers", limit=4)
    return render_template(
        "public/home.html",
        featured=catalog.products(featured=True, limit=8),
        best=best or catalog.products(limit=4),
        tiles=catalog.collections(featured_only=True),
        looks=catalog.looks("look")[:5],
        campaign=next(iter(catalog.looks("campaign")), None),
        hero_left=url_for_image(s.get("hero_left", "")),
        hero_right=url_for_image(s.get("hero_right", "")),
        intro_image=url_for_image(s.get("intro_image", "")),
        hero_background_image=url_for_image(s.get("hero_background_image", "")) if s.get("hero_background_mode", "image") == "image" else "",
        hero_background_mode=s.get("hero_background_mode", "image"),
        hero_background_color=s.get("hero_background_color", "#e9edf3"),
        hero_overlay_color=s.get("hero_overlay_color", "#101e35"),
        hero_overlay_opacity=s.get("hero_overlay_opacity", "0.60"),
    )


@bp.get("/shop")
@bp.get("/shop/<slug>")
def shop(slug=None):
    current = None
    if slug and slug not in catalog.VIRTUAL:
        current = next((c for c in catalog.collections() if c["slug"] == slug), None)
        if current is None:
            abort(404)
    size = request.args.get("size", "")[:12]
    sort = request.args.get("sort", "")
    search = request.args.get("q", "").strip()[:60]
    everything = catalog.products(slug)
    sizes = sorted({s for p in everything for s in p["sizes"]},
                   key=lambda s: (not s.isdigit(), int(s) if s.isdigit() else
                                  ["XS", "S", "M", "L", "XL", "XXL", "3XL"].index(s)
                                  if s in ("XS", "S", "M", "L", "XL", "XXL", "3XL") else 99))
    items = catalog.products(slug, size=size, sort=sort, search=search)
    title = current["name"] if current else t(f"nav.{slug.replace('-', '_')}" if slug else "nav.shop_all")
    return render_template("public/shop.html", items=items, title=title, current=current,
                           slug=slug, sizes=sizes, size=size, sort=sort, search=search)


@bp.get("/product/<slug>")
def product(slug):
    item = catalog.product(slug)
    if item is None:
        abort(404)
    if request.args.get("partial") == "1":
        return render_template("public/_product.html", p=item, modal=True)
    related = [p for p in catalog.products() if p["id"] != item["id"]][:4]
    return render_template("public/product.html", p=item, related=related)


@bp.get("/lookbook")
def lookbook():
    return render_template("public/lookbook.html", looks=catalog.looks("look"),
                           campaigns=catalog.looks("campaign"))


@bp.get("/cart")
def cart():
    return render_template("public/cart.html")


@bp.get("/checkout")
def checkout():
    return render_template("public/checkout.html", client_key=secrets.token_urlsafe(18),
                           whatsapp_ready=bool(_whatsapp_number()))


@bp.get("/order/<token>")
def order(token):
    row = db.one("SELECT * FROM orders WHERE token = ?", (token,))
    if row is None:
        abort(404)
    items = db.query("SELECT * FROM order_items WHERE order_id = ?", (row["id"],))
    url = whatsapp.chat_url(_whatsapp_number(), row["message"])
    response = Response(render_template("public/order.html", order=row, items=items, url=url))
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return response


@bp.get("/contact")
def contact():
    return render_template("public/contact.html")


@bp.get(f"/<any({','.join(PAGES)}):slug>")
def page(slug):
    row = db.one("SELECT * FROM pages WHERE slug = ?", (slug,))
    content = db.loads(row["i18n"]) if row else {}
    return render_template("public/page.html", slug=slug, title=tr(content, "title") or slug.title(),
                           body=tr(content, "body"))


@bp.get("/lang/<code>")
def set_language(code):
    if code not in current_app.extensions["locales"]:
        abort(404)
    back = urlsplit(request.referrer or "")
    target = url_for("public.home")
    if back.netloc == request.host and back.path.startswith("/") and not back.path.startswith("//"):
        query = re.sub(r"(^|&)lang=[^&]*", "", back.query).strip("&")
        target = back.path + (f"?{query}" if query else "")
    response = redirect(target)
    response.set_cookie("lang", code, max_age=31536000, samesite="Lax")
    return response


@bp.get("/media/<name>")
def media_file(name):
    try:
        data, content_type = media.read_upload(name)
    except FileNotFoundError:
        abort(404)
    response = Response(data, mimetype=content_type)
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.get("/robots.txt")
def robots():
    body = f"User-agent: *\nDisallow: /order/\nDisallow: /cart\nDisallow: /checkout\nSitemap: {absolute('/sitemap.xml')}\n"
    return Response(body, mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    paths = ["/", "/shop", "/lookbook", "/contact", *[f"/{p}" for p in PAGES],
             *[f"/shop/{c['slug']}" for c in catalog.collections()],
             *[f"/product/{p['slug']}" for p in catalog.products()]]
    return Response(render_template("public/sitemap.xml", urls=[absolute(p) for p in paths]),
                    mimetype="application/xml")


# ----- JSON -----------------------------------------------------------------
def _payload():
    """JSON bodies only: a form on another website cannot send these."""
    if not request.is_json:
        abort(400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("items", []), list):
        abort(400)
    return data


def _public_quote(q):
    q = dict(q)
    for line in q["lines"]:
        line["unit_text"] = money(line["unit_price"])
        line["total_text"] = money(line["line_total"])
    for zone in q["zones"]:
        zone["fee_text"] = money(zone["fee"])
    q["text"] = {
        "subtotal": money(q["subtotal"]),
        "delivery": t("cart.tbc") if q["delivery"] is None else
                    (t("cart.free") if q["delivery"] == 0 else money(q["delivery"])),
        "discount": ("−" if q["discount"] else "") + money(q["discount"]),
        "total": money(q["total"]),
    }
    return q


@bp.post("/api/cart/quote")
def api_quote():
    data = _payload()
    q = pricing.quote(data.get("items"), g.lang, str(data.get("code", "")), data.get("zone"))
    return jsonify(_public_quote(q))


def _text(data, key, limit):
    value = str(data.get(key, "") or "")
    value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f‪-‮⁦-⁩]", "", value)
    return value.strip()[:limit]


@bp.post("/api/orders")
def api_order():
    data = _payload()
    number = _whatsapp_number()
    if not number:
        return jsonify(error=t("checkout.no_number")), 503
    name = " ".join(_text(data, "name", 80).split())
    phone = _text(data, "phone", 24)
    notes = _text(data, "notes", 500)
    client_key = _text(data, "key", 40)
    if len(name) < 2:
        return jsonify(error=t("checkout.need_name"), field="name"), 400
    if phone and not re.fullmatch(r"[+\d\s\-()]{6,24}", phone):
        return jsonify(error=t("checkout.bad_phone"), field="phone"), 400
    if len(client_key) < 12:
        abort(400)

    existing = db.one("SELECT * FROM orders WHERE client_key = ?", (client_key,))
    q = pricing.quote(data.get("items"), g.lang, str(data.get("code", "")), data.get("zone"))
    if not q["lines"]:
        return jsonify(error=t("cart.empty")), 400
    if q["notices"]:
        return jsonify(error=" ".join(q["notices"]), quote=_public_quote(q)), 409
    if len(q["zones"]) > 1 and q["zone"] is None:
        return jsonify(error=t("checkout.need_zone"), field="zone"), 400
    if data.get("expected_total") != q["total"]:
        return jsonify(error=t("checkout.total_changed"), quote=_public_quote(q)), 409

    ip_key = f"order:{request.remote_addr}"
    if existing is None and security.throttled(ip_key, 12, 3600):
        return jsonify(error=t("checkout.too_many")), 429

    wa_lang = db.settings().get("wa_message_lang") or "customer"
    wa_lang = g.lang if wa_lang not in current_app.extensions["locales"] else wa_lang
    message_quote = q if wa_lang == g.lang else pricing.quote(
        data.get("items"), wa_lang, str(data.get("code", "")), data.get("zone"))

    order_row = {
        "ref": existing["ref"] if existing else f"HB-{db.now()[2:10].replace('-', '')}-{secrets.token_hex(2).upper()}",
        "customer_name": name, "phone": phone, "notes": notes,
    }
    message = whatsapp.build_message(order_row, message_quote, wa_lang)
    values = (name, phone, notes, g.lang, q["subtotal"], q["delivery"], q["delivery_label"],
              q["discount"], q["discount_label"], q["total"], message, db.now())
    conn = db.get_db()
    with conn:
        if existing is None:
            token = secrets.token_urlsafe(24)
            cur = conn.execute(
                "INSERT INTO orders (customer_name, phone, notes, lang, subtotal, delivery_fee, "
                "delivery_label, discount, discount_label, total, message, updated_at, ref, token, "
                "client_key, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (*values, order_row["ref"], token, client_key, db.now()))
            order_id = cur.lastrowid
        elif existing["status"] == "submitted":
            token, order_id = existing["token"], existing["id"]
            conn.execute(
                "UPDATE orders SET customer_name=?, phone=?, notes=?, lang=?, subtotal=?, delivery_fee=?, "
                "delivery_label=?, discount=?, discount_label=?, total=?, message=?, updated_at=? WHERE id=?",
                (*values, order_id))
            conn.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        else:
            return jsonify(error=t("checkout.already")), 409
        conn.executemany(
            "INSERT INTO order_items (order_id, product_id, variant_id, name, size, color, qty, unit_price, "
            "line_total) VALUES (?,?,?,?,?,?,?,?,?)",
            [(order_id, l["product_id"], l["v"], l["name"], l["size"], l["color"], l["q"],
              l["unit_price"], l["line_total"]) for l in q["lines"]])
    if existing is None:
        security.record_attempt(ip_key)
    return jsonify(ref=order_row["ref"], whatsapp_url=whatsapp.chat_url(number, message),
                   order_url=url_for("public.order", token=token))


@bp.post("/api/orders/<token>/opened")
def api_opened(token):
    """Records only that the WhatsApp link was pressed - not that a message was sent."""
    db.execute("UPDATE orders SET whatsapp_opened_at = ? WHERE token = ? AND whatsapp_opened_at = ''",
               (db.now(), token))
    return "", 204
