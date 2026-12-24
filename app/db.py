"""SQLite storage. Money is stored as integers in minor units (e.g. cents)."""
import json
import os
import sqlite3
import re
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admins (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'owner', session_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS throttle (key TEXT NOT NULL, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS owner_reset_tokens (
  id INTEGER PRIMARY KEY, admin_id INTEGER NOT NULL REFERENCES admins(id) ON DELETE CASCADE,
  token_hash TEXT UNIQUE NOT NULL, expires_at TEXT NOT NULL, used_at TEXT NOT NULL DEFAULT '');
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


class _PgCursor:
    def __init__(self, cursor, cached=None):
        self._cursor = cursor
        self._cached = cached

    @property
    def lastrowid(self):
        return self._cached.get("id") if self._cached else None

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def fetchone(self):
        if self._cached is not None:
            row, self._cached = self._cached, None
            return row
        return self._cursor.fetchone()

    def fetchall(self):
        rows = self._cursor.fetchall()
        if self._cached is not None:
            rows.insert(0, self._cached)
            self._cached = None
        return rows

    def __iter__(self):
        # sqlite3.Cursor is iterable; several existing admin workflows rely on it.
        return iter(self.fetchall())

    def __len__(self):
        return self.rowcount

    def __getitem__(self, index):
        return self.fetchall()[index]


class _PgConnection:
    """Compatibility layer for the existing parameterised SQL."""
    _id_tables = {"admins", "products", "collections", "colors", "variants", "images",
                  "zones", "discounts", "orders", "order_items", "looks"}

    @staticmethod
    def _sql(sql):
        statement = sql.strip()
        ignore_insert = statement.upper().startswith("INSERT OR IGNORE INTO")
        if ignore_insert:
            statement = re.sub(r"^INSERT OR IGNORE INTO", "INSERT INTO", statement, flags=re.I)
            statement += " ON CONFLICT DO NOTHING"
        statement = re.sub(r"\bBEGIN IMMEDIATE\b", "BEGIN", statement, flags=re.I)
        statement = re.sub(r"\bIS NOT\s+\?", "IS DISTINCT FROM ?", statement, flags=re.I)
        return statement.replace("?", "%s")

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, args=()):
        statement = self._sql(sql)
        match = re.match(r"INSERT\s+INTO\s+([a-z_]+)", statement, re.I)
        if match and match.group(1).lower() in self._id_tables and "ON CONFLICT" not in statement.upper() and "RETURNING" not in statement.upper():
            statement += " RETURNING id"
        cur = self.raw.execute(statement, tuple(args or ()))
        cached = cur.fetchone() if statement.upper().endswith("RETURNING ID") else None
        return _PgCursor(cur, cached)

    def executemany(self, sql, rows):
        return _PgCursor(self.raw.cursor().executemany(self._sql(sql), rows))

    def executescript(self, script):
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.rollback() if exc_type else self.commit()
        return False


def get_db():
    if "db" not in g:
        database_url = current_app.config.get("DATABASE_URL")
        if database_url:
            import psycopg
            from psycopg.rows import dict_row
            raw = psycopg.connect(database_url, connect_timeout=15, row_factory=dict_row)
            g.db = _PgConnection(raw)
        else:
            conn = sqlite3.connect(current_app.config["DATABASE"], timeout=15)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            g.db = conn
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)


def create_schema():
    db = get_db()
    if current_app.config.get("DATABASE_URL"):
        schema = SCHEMA.replace("INTEGER PRIMARY KEY", "BIGSERIAL PRIMARY KEY")
        schema = schema.replace("INTEGER", "BIGINT").replace("REAL", "DOUBLE PRECISION")
        db.executescript(schema)
    else:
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
