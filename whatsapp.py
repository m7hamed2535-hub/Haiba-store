"""Builds the pre-filled order message and the click-to-chat link.

This is a link only. The store cannot see whether the customer pressed send,
and it never reads WhatsApp conversations.
"""
import re
from urllib.parse import quote as urlquote

from .i18n import money, t


def normalize_number(raw: str) -> str:
    """International format, digits only: '+249 91 234 5678' -> '249912345678'."""
    digits = re.sub(r"[\s\-().]", "", raw or "")
    digits = digits[1:] if digits.startswith("+") else digits
    digits = digits[2:] if digits.startswith("00") else digits
    if not re.fullmatch(r"[1-9]\d{7,14}", digits):
        return ""
    return digits


def build_message(order, q, lang) -> str:
    def m(value):
        return money(value, lang).strip("⁦⁩")

    lines = [f"*{t('wa.title', lang)}*", f"{t('wa.ref', lang)}: {order['ref']}", "",
             f"{t('wa.customer', lang)}: {order['customer_name']}"]
    if order["phone"]:
        lines.append(f"{t('wa.phone', lang)}: {order['phone']}")
    lines += ["", f"*{t('wa.details', lang)}*"]
    for index, line in enumerate(q["lines"], 1):
        lines += [
            f"{index}. {line['name']}",
            f"   {t('product.size', lang)}: {line['size']}",
            f"   {t('product.color', lang)}: {line['color']}",
            f"   {t('cart.quantity', lang)}: {line['q']}",
            f"   {t('wa.unit', lang)}: {m(line['unit_price'])}",
            f"   {t('wa.line', lang)}: {m(line['line_total'])}",
        ]
    tbc = q["delivery"] is None
    delivery = t("cart.tbc", lang) if tbc else m(q["delivery"])
    if q["delivery_label"]:
        delivery += f" ({q['delivery_label']})"
    discount = ("-" if q["discount"] else "") + m(q["discount"])
    if q["discount_label"]:
        discount += f" ({q['discount_label']})"
    total = m(q["total"]) + (f" + {t('wa.plus_delivery', lang)}" if tbc else "")
    lines += ["", f"*{t('wa.summary', lang)}*",
              f"{t('wa.items', lang)}: {q['count']}",
              f"{t('cart.subtotal', lang)}: {m(q['subtotal'])}",
              f"{t('cart.delivery', lang)}: {delivery}",
              f"{t('cart.discount', lang)}: {discount}",
              f"*{t('wa.total', lang)}: {total}*", "",
              f"{t('wa.notes', lang)}: {order['notes'] or '-'}", "",
              t("wa.footer", lang)]
    return "\n".join(lines)


def chat_url(number: str, message: str = "") -> str:
    number = normalize_number(number)
    if not number:
        return ""
    url = f"https://wa.me/{number}"
    return f"{url}?text={urlquote(message, safe='')}" if message else url
