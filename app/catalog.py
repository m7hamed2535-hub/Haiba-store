"""Read models for products and collections."""
from flask import g

from . import db
from .i18n import tr
from .media import url_for_image

SOLD_STATUSES = ("confirmed", "preparing", "shipped", "delivered")
VIRTUAL = ("new-arrivals", "best-sellers")


def _marks(values):
    return ",".join("?" * len(values))


def units_sold() -> dict:
    rows = db.query(
        f"SELECT i.product_id, SUM(i.qty) AS n FROM order_items i JOIN orders o ON o.id = i.order_id "
        f"WHERE o.status IN ({_marks(SOLD_STATUSES)}) GROUP BY i.product_id",
        SOLD_STATUSES,
    )
    return {r["product_id"]: r["n"] for r in rows}


def decorate(rows):
    """Turn product rows into dicts with images, colours, sizes and stock."""
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    images, colors, variants = {}, {}, {}
    for r in db.query(f"SELECT * FROM images WHERE product_id IN ({_marks(ids)}) ORDER BY position, id", ids):
        images.setdefault(r["product_id"], []).append(
            {"id": r["id"], "url": url_for_image(r["file"]), "color_id": r["color_id"]})
    for r in db.query(f"SELECT * FROM colors WHERE product_id IN ({_marks(ids)}) ORDER BY position, id", ids):
        colors.setdefault(r["product_id"], []).append(
            {"id": r["id"], "hex": r["hex"], "name": tr(r["i18n"], "name")})
    for r in db.query(f"SELECT * FROM variants WHERE product_id IN ({_marks(ids)}) ORDER BY position, id", ids):
        variants.setdefault(r["product_id"], []).append(
            {"id": r["id"], "color_id": r["color_id"], "size": r["size"], "stock": r["stock"]})
    out = []
    for r in rows:
        p = dict(r)
        content = db.loads(p["i18n"])
        p["name"] = tr(content, "name")
        p["description"] = tr(content, "description")
        p["specs"] = [line.split(":", 1) if ":" in line else [line, ""]
                      for line in tr(content, "specs").splitlines() if line.strip()]
        p["images"] = images.get(p["id"]) or [{"id": 0, "url": url_for_image(""), "color_id": None}]
        p["colors"] = colors.get(p["id"], [])
        p["variants"] = variants.get(p["id"], [])
        p["sizes"] = list(dict.fromkeys(v["size"] for v in p["variants"]))
        p["stock"] = sum(v["stock"] for v in p["variants"])
        out.append(p)
    return out


def products(collection=None, size=None, sort="", featured=False, limit=None, search=""):
    rows = db.query("SELECT * FROM products WHERE active = 1 ORDER BY position, id DESC")
    if collection == "new-arrivals":
        rows = [r for r in rows if r["is_new"]]
        rows.sort(key=lambda r: r["created_at"], reverse=True)
    elif collection == "best-sellers":
        sold = units_sold()
        rows = [r for r in rows if r["bestseller"] or sold.get(r["id"])]
        rows.sort(key=lambda r: (-sold.get(r["id"], 0), r["position"]))
    elif collection:
        ids = {r["product_id"] for r in db.query(
            "SELECT pc.product_id FROM product_collections pc JOIN collections c ON c.id = pc.collection_id "
            "WHERE c.slug = ? AND c.active = 1", (collection,))}
        rows = [r for r in rows if r["id"] in ids]
    if featured:
        rows = [r for r in rows if r["featured"]]
    items = decorate(rows)
    if search:
        needle = search.casefold()
        items = [p for p in items if needle in (p["i18n"] + p["sku"]).casefold()]
    if size:
        items = [p for p in items if any(v["size"] == size and v["stock"] > 0 for v in p["variants"])]
    if sort == "price-asc":
        items.sort(key=lambda p: p["price"])
    elif sort == "price-desc":
        items.sort(key=lambda p: -p["price"])
    return items[:limit] if limit else items


def product(slug):
    rows = db.query("SELECT * FROM products WHERE slug = ? AND active = 1", (slug,))
    items = decorate(rows)
    return items[0] if items else None


def collections(featured_only=False):
    if "collections" not in g:
        g.collections = db.query("SELECT * FROM collections WHERE active = 1 ORDER BY position, id")
    out = []
    for r in g.collections:
        if featured_only and not r["featured"]:
            continue
        out.append({"id": r["id"], "slug": r["slug"], "name": tr(r["i18n"], "name"),
                    "text": tr(r["i18n"], "text"), "image": url_for_image(r["image"])})
    return out


def looks(kind=None):
    sql, args = "SELECT * FROM looks WHERE active = 1", ()
    if kind:
        sql, args = sql + " AND kind = ?", (kind,)
    out = []
    for r in db.query(sql + " ORDER BY position, id", args):
        linked = db.one("SELECT slug FROM products WHERE id = ? AND active = 1", (r["product_id"],))
        out.append({"id": r["id"], "kind": r["kind"], "image": url_for_image(r["image"]),
                    "title": tr(r["i18n"], "title"), "text": tr(r["i18n"], "text"),
                    "product": linked["slug"] if linked else None})
    return out
