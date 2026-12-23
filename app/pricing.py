"""The only place totals are calculated:  total = subtotal + delivery - discount.

Prices, stock, fees and discounts always come from the database, never from
the browser. All arithmetic is in integer minor units.
"""
from datetime import date

from . import db
from .i18n import t, tr
from .media import url_for_image

MAX_QTY = 20
MAX_LINES = 40


def _clean_items(items):
    merged = {}
    for item in (items or [])[:MAX_LINES]:
        try:
            variant, qty = int(item["v"]), int(item["q"])
        except (KeyError, TypeError, ValueError):
            continue
        if qty > 0 and 0 < variant < 2 ** 62:
            merged[variant] = min(MAX_QTY, merged.get(variant, 0) + min(qty, MAX_QTY))
    return merged


def discount_amount(row, subtotal):
    if subtotal < row["min_subtotal"]:
        return 0
    today = date.today().isoformat()
    if (row["starts"] and today < row["starts"]) or (row["ends"] and today > row["ends"]):
        return 0
    if row["kind"] == "percent":
        return (subtotal * min(row["value"], 100) + 50) // 100
    return min(row["value"], subtotal)


def quote(items, lang, code="", zone_id=None):
    lines, notices = [], []
    for variant_id, qty in _clean_items(items).items():
        row = db.one(
            "SELECT v.id AS variant_id, v.size, v.stock, v.color_id, p.id AS product_id, p.slug, p.price, "
            "p.i18n, c.i18n AS color_i18n, c.hex FROM variants v "
            "JOIN products p ON p.id = v.product_id JOIN colors c ON c.id = v.color_id "
            "WHERE v.id = ? AND p.active = 1", (variant_id,))
        if row is None:
            notices.append(t("cart.gone", lang))
            continue
        name = tr(row["i18n"], "name", lang)
        if row["stock"] <= 0:
            notices.append(t("cart.sold_out", lang, name=name, size=row["size"]))
            continue
        if qty > row["stock"]:
            qty = row["stock"]
            notices.append(t("cart.reduced", lang, name=name, count=qty))
        image = db.one(
            "SELECT file FROM images WHERE product_id = ? "
            "ORDER BY CASE WHEN color_id = ? THEN 0 WHEN color_id IS NULL THEN 1 ELSE 2 END, position, id",
            (row["product_id"], row["color_id"]))
        lines.append({
            "v": variant_id, "q": qty, "product_id": row["product_id"], "slug": row["slug"],
            "name": name, "size": row["size"], "color": tr(row["color_i18n"], "name", lang),
            "hex": row["hex"], "unit_price": row["price"], "line_total": row["price"] * qty,
            "max": min(row["stock"], MAX_QTY), "image": url_for_image(image["file"] if image else ""),
        })

    subtotal = sum(line["line_total"] for line in lines)

    zones = db.query("SELECT * FROM zones WHERE active = 1 ORDER BY position, id")
    zone = next((z for z in zones if str(z["id"]) == str(zone_id)), None)
    if zone is None and len(zones) == 1:
        zone = zones[0]
    delivery, delivery_label = None, ""  # None: not configured or not chosen yet
    if zone is not None:
        delivery_label = tr(zone["i18n"], "name", lang)
        free = zone["free_over"] is not None and subtotal >= zone["free_over"]
        delivery = 0 if free or not lines else zone["fee"]

    # The customer gets the single best offer; discounts do not stack.
    code = (code or "").strip().upper()[:32]
    discount, discount_label, code_state = 0, "", ""
    code_rows = db.query("SELECT * FROM discounts WHERE active = 1 AND code = ?", (code,)) if code else []
    for row in [*db.query("SELECT * FROM discounts WHERE active = 1 AND code = ''"), *code_rows]:
        amount = discount_amount(row, subtotal)
        if amount > discount:
            discount = amount
            discount_label = tr(row["i18n"], "name", lang) or row["code"]
    if code:
        usable = any(discount_amount(r, subtotal) for r in code_rows)
        code_state = "ok" if usable else "invalid"

    total = subtotal + (delivery or 0) - discount
    return {
        "lines": lines,
        "count": sum(line["q"] for line in lines),
        "subtotal": subtotal,
        "delivery": delivery,
        "delivery_label": delivery_label,
        "zone": zone["id"] if zone is not None else None,
        "zones": [{"id": z["id"], "name": tr(z["i18n"], "name", lang), "fee": z["fee"],
                   "free_over": z["free_over"]} for z in zones],
        "discount": discount,
        "discount_label": discount_label,
        "code_state": code_state,
        "total": total,
        "notices": notices,
    }
