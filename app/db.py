"""SQLite storage. Money is stored as integers in minor units (e.g. cents)."""
import json
import os
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admins (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'owner', session_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS throttle (key TEXT NOT NULL, ts REAL NOT NULL);
CREATE INDEX IF NOT EXISTS throttle_key ON throttle(key, ts);
CREATE TABLE IF NOT EXISTS collections (
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, position INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, featured INTEGER NOT NULL DEFAULT 0,
  image TEXT NOT NULL DEFAULT '', i18n TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, sku TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL CHECK (price >= 0), active INTEGER NOT NULL DEFAULT 1,
  featured INTEGER NOT NULL DEFAULT 0, is_new INTEGER NOT NULL DEFAULT 0,
  bestseller INTEGER NOT NULL DEFAULT 0, sample INTEGER NOT NULL DEFAULT 0,
  position INTEGER NOT NULL DEFAULT 0, i18n TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS product_collections (
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  PRIMARY KEY (product_id, collection_id));
CREATE TABLE IF NOT EXISTS colors (
  id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  hex TEXT NOT NULL, position INTEGER NOT NULL DEFAULT 0, i18n TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS variants (
  id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  color_id INTEGER NOT NULL REFERENCES colors(id) ON DELETE CASCADE, size TEXT NOT NULL,
  position INTEGER NOT NULL DEFAULT 0, stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
  UNIQUE (product_id, color_id, size));
CREATE TABLE IF NOT EXISTS images (
  id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  color_id INTEGER REFERENCES colors(id) ON DELETE SET NULL, file TEXT NOT NULL,
  position INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS zones (
  id INTEGER PRIMARY KEY, fee INTEGER NOT NULL CHECK (fee >= 0), free_over INTEGER,
  active INTEGER NOT NULL DEFAULT 1, position INTEGER NOT NULL DEFAULT 0,
  i18n TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS discounts (
  id INTEGER PRIMARY KEY, code TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL,
  value INTEGER NOT NULL CHECK (value > 0), min_subtotal INTEGER NOT NULL DEFAULT 0,
  starts TEXT NOT NULL DEFAULT '', ends TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1, i18n TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY, ref TEXT UNIQUE NOT NULL, token TEXT UNIQUE NOT NULL,
  client_key TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  customer_name TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
  owner_note TEXT NOT NULL DEFAULT '', lang TEXT NOT NULL, subtotal INTEGER NOT NULL,
  delivery_fee INTEGER, delivery_label TEXT NOT NULL DEFAULT '', discount INTEGER NOT NULL DEFAULT 0,
  discount_label TEXT NOT NULL DEFAULT '', total INTEGER NOT NULL, message TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'submitted', stock_taken INTEGER NOT NULL DEFAULT 0,
  whatsapp_opened_at TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id INTEGER, variant_id INTEGER, name TEXT NOT NULL, size TEXT NOT NULL,
  color TEXT NOT NULL, qty INTEGER NOT NULL, unit_price INTEGER NOT NULL, line_total INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS looks (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'look', image TEXT NOT NULL DEFAULT '',
  position INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
  product_id INTEGER REFERENCES products(id) ON DELETE SET NULL, i18n TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS pages (slug TEXT PRIMARY KEY, i18n TEXT NOT NULL DEFAULT '{}');
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)


def create_schema():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def query(sql, args=()):
    return get_db().execute(sql, args).fetchall()


def one(sql, args=()):
    return get_db().execute(sql, args).fetchone()


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


def loads(value):
    try:
        return json.loads(value or "{}")
    except ValueError:
        return {}


def dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def settings() -> dict:
    if "settings" not in g:
        g.settings = {r["key"]: json.loads(r["value"]) for r in query("SELECT key, value FROM settings")}
        # Render environment fallback keeps WhatsApp ordering configured even
        # before the owner has saved the number in the dashboard.
        env_number = os.environ.get("HAIBA_WHATSAPP_NUMBER", "").strip()
        if env_number and not g.settings.get("whatsapp_number"):
            g.settings["whatsapp_number"] = env_number
    return g.settings


def save_settings(values: dict):
    db = get_db()
    db.executemany(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        [(k, dumps(v)) for k, v in values.items()],
    )
    db.commit()
    g.pop("settings", None)
