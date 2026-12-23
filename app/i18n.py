"""Interface strings come from locales/<code>.json. Add a file to add a language."""
import json
from pathlib import Path

from flask import current_app, g, request

from . import db

LOCALE_DIR = Path(__file__).resolve().parent.parent / "locales"
DEFAULT = "en"


def load_locales():
    locales = {}
    for path in sorted(LOCALE_DIR.glob("*.json")):
        locales[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return locales


def init_app(app):
    app.extensions["locales"] = load_locales()

    @app.before_request
    def choose_language():
        g.lang = current_lang()

    @app.context_processor
    def inject():
        locales = app.extensions["locales"]
        lang = getattr(g, "lang", DEFAULT)
        return {
            "t": t,
            "tr": tr,
            "money": money,
            "lang": lang,
            "dir": locales[lang]["_meta"]["dir"],
            "languages": languages(),
            "settings": db.settings(),
        }

    @app.after_request
    def remember_language(response):
        wanted = request.args.get("lang")
        if wanted in app.extensions["locales"]:
            response.set_cookie("lang", wanted, max_age=31536000, samesite="Lax")
        return response


def languages():
    return [(code, data["_meta"]["name"]) for code, data in current_app.extensions["locales"].items()]


def current_lang():
    locales = current_app.extensions["locales"]
    for candidate in (request.args.get("lang"), request.cookies.get("lang")):
        if candidate in locales:
            return candidate
    return request.accept_languages.best_match(list(locales)) or DEFAULT


def t(key, lang=None, **values):
    locales = current_app.extensions["locales"]
    lang = lang or getattr(g, "lang", DEFAULT)
    text = locales.get(lang, {}).get(key) or locales[DEFAULT].get(key) or key
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def tr(content, field, lang=None):
    """Pick translated content: requested language, then English, then any."""
    if isinstance(content, str):
        content = db.loads(content)
    content = content or {}
    lang = lang or getattr(g, "lang", DEFAULT)
    for code in (lang, DEFAULT, *content.keys()):
        value = (content.get(code) or {}).get(field)
        if value:
            return value
    return ""


def money(minor, lang=None):
    s = db.settings()
    lang = lang or getattr(g, "lang", DEFAULT)
    decimals = int(s.get("currency_decimals", 2))
    number = f"{(minor or 0) / 10 ** decimals:,.{decimals}f}"
    symbol = tr(s.get("currency", {}), "symbol", lang) or "$"
    if symbol in ("$", "€", "£"):
        text = f"{symbol}{number}"
    elif lang == "ar":
        text = f"{number} {symbol}"
    else:
        text = f"{symbol} {number}"
    # keep amounts from being reordered inside right-to-left sentences
    return f"⁦{text}⁩"
