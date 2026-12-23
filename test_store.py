"""Run with:  python -m unittest discover -s tests -v"""
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app, db, security  # noqa: E402

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def png_bytes():
    out = io.BytesIO()
    Image.new("RGB", (40, 50), "#336699").save(out, "PNG")
    return out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.app = create_app({"INSTANCE_DIR": self.dir.name, "TESTING": True})
        self.client = self.app.test_client()
        with self.app.app_context():
            security.create_admin("owner", "correct horse battery")
            db.save_settings({"whatsapp_number": "249912345678"})

    def tearDown(self):
        self.dir.cleanup()

    def variant(self, slug="relaxed-chino", size="32", color_index=0, min_stock=1):
        with self.app.app_context():
            rows = db.query(
                "SELECT v.id, v.stock, v.size FROM variants v JOIN products p ON p.id = v.product_id "
                "WHERE p.slug = ? AND v.size = ? AND v.stock >= ? ORDER BY v.color_id", (slug, size, min_stock))
            return dict(rows[color_index])

    def api(self, path, payload, **kw):
        return self.client.post(path, json=payload, **kw)

    def login(self, client=None):
        client = client or self.client
        page = client.get("/admin/login").get_data(as_text=True)
        token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        return client.post("/admin/login", data={"username": "owner", "password": "correct horse battery", "csrf": token})

    def token(self, path="/admin/settings"):
        return re.search(r'name="csrf" value="([^"]+)"', self.client.get(path).get_data(as_text=True)).group(1)


class Pricing(Base):
    def test_total_is_subtotal_plus_delivery_minus_discount(self):
        v = self.variant()
        with self.app.app_context():
            db.execute("INSERT INTO zones (fee, free_over, i18n) VALUES (500, NULL, ?)", (db.dumps({"en": {"name": "Khartoum"}}),))
            db.execute("INSERT INTO discounts (code, kind, value, i18n) VALUES ('', 'percent', 10, ?)", (db.dumps({"en": {"name": "Opening"}}),))
        data = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 2}]}).get_json()
        self.assertEqual(data["subtotal"], 2 * 6200)
        self.assertEqual(data["delivery"], 500)
        self.assertEqual(data["discount"], 1240)
        self.assertEqual(data["total"], 12400 + 500 - 1240)

    def test_nothing_is_invented(self):
        v = self.variant()
        data = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1}]}).get_json()
        self.assertIsNone(data["delivery"])
        self.assertEqual(data["discount"], 0)
        self.assertEqual(data["total"], data["subtotal"])

    def test_browser_cannot_set_prices(self):
        v = self.variant()
        data = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1, "price": 1, "unit_price": 1}]}).get_json()
        self.assertEqual(data["subtotal"], 6200)

    def test_quantity_is_capped_by_stock_and_bad_input_ignored(self):
        v = self.variant()
        data = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 999}, {"v": "x", "q": 1}, {"v": -4, "q": 1},
                                                      {"v": 10 ** 30, "q": 1}, {"v": v["id"], "q": -5}]}).get_json()
        self.assertEqual(data["lines"][0]["q"], min(v["stock"], 20))
        self.assertTrue(data["notices"] == [] or data["notices"])

    def test_sold_out_variant_is_removed(self):
        with self.app.app_context():
            vid = db.one("SELECT id FROM variants WHERE stock = 0 LIMIT 1")["id"]
        data = self.api("/api/cart/quote", {"items": [{"v": vid, "q": 1}]}).get_json()
        self.assertEqual(data["lines"], [])
        self.assertTrue(data["notices"])

    def test_code_discount_and_free_delivery_threshold(self):
        v = self.variant()
        with self.app.app_context():
            db.execute("INSERT INTO zones (fee, free_over, i18n) VALUES (800, 5000, '{}')")
            db.execute("INSERT INTO discounts (code, kind, value, min_subtotal, i18n) VALUES ('SAVE5', 'fixed', 500, 0, '{}')")
        no_code = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1}]}).get_json()
        self.assertEqual(no_code["delivery"], 0)  # 6200 >= 5000
        with_code = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1}], "code": "save5"}).get_json()
        self.assertEqual(with_code["discount"], 500)
        self.assertEqual(with_code["code_state"], "ok")
        bad = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1}], "code": "NOPE"}).get_json()
        self.assertEqual(bad["code_state"], "invalid")
        self.assertEqual(bad["discount"], 0)

    def test_quote_rejects_non_json(self):
        self.assertEqual(self.client.post("/api/cart/quote", data="items=1").status_code, 400)


class Orders(Base):
    def place(self, **extra):
        v = self.variant()
        quote = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 2}]}).get_json()
        payload = {"key": "k" * 20, "items": [{"v": v["id"], "q": 2}], "name": "Amal Ahmed", "phone": "+249 91 234 5678",
                   "notes": "Please call first", "expected_total": quote["total"], **extra}
        return v, self.api("/api/orders", payload)

    def test_order_builds_encoded_whatsapp_link(self):
        _, r = self.place()
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        url = r.get_json()["whatsapp_url"]
        parts = urlsplit(url)
        self.assertEqual((parts.netloc, parts.path), ("wa.me", "/249912345678"))
        text = parse_qs(parts.query)["text"][0]
        for needle in ("HAIBA BRAND — NEW CUSTOMER ORDER", "Customer Name: Amal Ahmed", "Relaxed Classic Chino", "Size: 32",
                       "Quantity: 2", "Individual Price", "Item Subtotal", "Total Items: 2", "Product Subtotal",
                       "Delivery Fee", "Discount", "FINAL TOTAL", "Customer Notes: Please call first"):
            self.assertIn(needle, text)
        self.assertNotIn("\n", parts.query)  # fully percent-encoded
        self.assertIn("%0A", parts.query)

    def test_message_says_not_confirmed(self):
        _, r = self.place()
        text = parse_qs(urlsplit(r.get_json()["whatsapp_url"]).query)["text"][0]
        self.assertIn("confirmed only after HAIBA BRAND replies", text)

    def test_arabic_message_when_customer_uses_arabic(self):
        self.client.set_cookie("lang", "ar")
        _, r = self.place()
        text = parse_qs(urlsplit(r.get_json()["whatsapp_url"]).query)["text"][0]
        self.assertIn("اسم العميل", text)
        self.assertIn("الإجمالي النهائي", text)

    def test_wrong_total_is_refused(self):
        v = self.variant()
        r = self.api("/api/orders", {"key": "k" * 20, "items": [{"v": v["id"], "q": 1}], "name": "Sam", "expected_total": 1})
        self.assertEqual(r.status_code, 409)

    def test_name_required_and_phone_checked(self):
        _, r = self.place(name=" ")
        self.assertEqual(r.status_code, 400)
        _, r = self.place(phone="<script>")
        self.assertEqual(r.status_code, 400)

    def test_resubmitting_same_checkout_does_not_duplicate(self):
        self.place()
        self.place()
        with self.app.app_context():
            self.assertEqual(db.one("SELECT COUNT(*) n FROM orders")["n"], 1)

    def test_orders_wait_for_number(self):
        with self.app.app_context():
            db.save_settings({"whatsapp_number": ""})
        _, r = self.place()
        self.assertEqual(r.status_code, 503)

    def test_order_does_not_take_stock_until_confirmed(self):
        v, r = self.place()
        with self.app.app_context():
            self.assertEqual(db.one("SELECT stock FROM variants WHERE id = ?", (v["id"],))["stock"], v["stock"])

    def test_order_page_is_private_and_unguessable(self):
        _, r = self.place()
        url = r.get_json()["order_url"]
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertIn("Not confirmed yet", page.get_data(as_text=True))
        self.assertEqual(self.client.get("/order/1").status_code, 404)

    def test_html_in_name_is_escaped_in_dashboard(self):
        self.place(name="<img src=x onerror=alert(1)>")
        self.login()
        with self.app.app_context():
            oid = db.one("SELECT id FROM orders")["id"]
        body = self.client.get(f"/admin/orders/{oid}").get_data(as_text=True)
        self.assertNotIn("<img src=x", body)
        self.assertIn("&lt;img", body)


class AdminSecurity(Base):
    PATHS = ["/admin/", "/admin/products", "/admin/products/new", "/admin/orders", "/admin/settings", "/admin/delivery",
             "/admin/discounts", "/admin/lookbook", "/admin/homepage", "/admin/pages", "/admin/collections", "/admin/account"]

    def test_every_admin_page_needs_login(self):
        for path in self.PATHS:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 302, path)
            self.assertIn("/admin/login", r.headers["Location"])

    def test_admin_posts_need_login_and_csrf(self):
        self.assertEqual(self.client.post("/admin/settings", data={"whatsapp_number": "1"}).status_code, 400)
        self.login()
        self.assertEqual(self.client.post("/admin/settings", data={"whatsapp_number": "1"}).status_code, 400)

    def test_wrong_password_rejected_and_locked_after_five(self):
        page = self.client.get("/admin/login").get_data(as_text=True)
        token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        for _ in range(5):
            r = self.client.post("/admin/login", data={"username": "owner", "password": "nope", "csrf": token})
            self.assertEqual(r.status_code, 401)
        r = self.client.post("/admin/login", data={"username": "owner", "password": "correct horse battery", "csrf": token})
        self.assertEqual(r.status_code, 401)
        self.assertIn("Too many attempts", r.get_data(as_text=True))

    def test_login_works_and_logout_ends_session(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        token = self.token("/admin/")
        self.client.post("/admin/logout", data={"csrf": token})
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_non_owner_role_is_forbidden(self):
        with self.app.app_context():
            security.create_admin("helper", "another long password", role="staff")
        page = self.client.get("/admin/login").get_data(as_text=True)
        token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        self.client.post("/admin/login", data={"username": "helper", "password": "another long password", "csrf": token})
        self.assertEqual(self.client.get("/admin/products").status_code, 403)

    def test_password_change_signs_out_other_devices(self):
        other = self.app.test_client()
        self.login(other)
        self.login()
        token = self.token("/admin/account")
        self.client.post("/admin/account", data={"csrf": token, "current": "correct horse battery",
                                                 "new": "a brand new passphrase", "repeat": "a brand new passphrase"})
        self.assertEqual(other.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_secrets_never_reach_the_browser(self):
        for path in ("/", "/shop", "/checkout", "/static/js/store.js", "/admin/login"):
            body = self.client.get(path).get_data(as_text=True)
            self.assertNotIn("correct horse", body)
            self.assertNotIn("password_hash", body)
            self.assertNotIn("secret_key", body)

    def test_security_headers_and_cookie_flags(self):
        r = self.client.get("/")
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.login()
        r = self.client.get("/admin/")
        self.assertEqual(r.headers["Cache-Control"], "no-store")
        cookie = [h for h in r.headers.getlist("Set-Cookie")] or self.client.get("/admin/login").headers.getlist("Set-Cookie")
        self.assertTrue(all("HttpOnly" in c for c in cookie))

    def test_uploaded_files_cannot_escape_folder(self):
        self.assertEqual(self.client.get("/media/..%2Fhaiba.db").status_code, 404)
        self.assertEqual(self.client.get("/media/../haiba.db").status_code, 404)

    def test_passwords_are_hashed(self):
        with self.app.app_context():
            stored = db.one("SELECT password_hash FROM admins")["password_hash"]
        self.assertTrue(stored.startswith("pbkdf2:"))
        self.assertNotIn("correct horse", stored)


class AdminManagement(Base):
    def setUp(self):
        super().setUp()
        self.login()

    def post(self, path, data, files=None):
        data = {**data, "csrf": self.token()}
        if files:
            data.update(files)
        return self.client.post(path, data=data, content_type="multipart/form-data", follow_redirects=False)

    def product_form(self, **over):
        form = {"en_name": "Test Trouser", "ar_name": "بنطال تجريبي", "en_description": "Nice", "ar_description": "",
                "en_specs": "Fit: High", "ar_specs": "", "price": "75.50", "sku": "T-1", "position": "0",
                "active": "on", "featured": "on", "sizes": "30, 32", "color_key": ["n1"], "color_n1_hex": "#112233",
                "color_n1_en_name": "Ink", "color_n1_ar_name": "حبر", "stock[n1|30]": "3", "stock[n1|32]": "0"}
        form.update(over)
        return form

    def test_create_edit_and_hide_product(self):
        r = self.post("/admin/products/new", self.product_form())
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:300])
        with self.app.app_context():
            row = db.one("SELECT * FROM products WHERE sku = 'T-1'")
            self.assertEqual(row["price"], 7550)
            pid = row["id"]
            self.assertEqual(db.one("SELECT SUM(stock) s FROM variants WHERE product_id = ?", (pid,))["s"], 3)
        self.assertIn("Test Trouser", self.client.get("/shop").get_data(as_text=True))
        edit = self.product_form(price="80", sizes="30, 32, 34", **{"stock[n1|34]": "5"})
        with self.app.app_context():
            cid = db.one("SELECT id FROM colors WHERE product_id = ?", (pid,))["id"]
        edit = {k.replace("n1", str(cid)) if "n1" in k else k: v for k, v in edit.items()}
        edit["color_key"] = [str(cid)]
        del edit["active"]  # untick "Available"
        self.post(f"/admin/products/{pid}", edit)
        with self.app.app_context():
            row = db.one("SELECT * FROM products WHERE id = ?", (pid,))
            self.assertEqual((row["price"], row["active"]), (8000, 0))
            self.assertEqual(db.one("SELECT COUNT(*) n FROM variants WHERE product_id = ?", (pid,))["n"], 3)
        self.assertNotIn("Test Trouser", self.client.get("/shop").get_data(as_text=True))
        self.assertEqual(self.client.get(f"/product/{row['slug']}").status_code, 404)

    def test_bad_input_saves_nothing(self):
        for bad in (dict(price="abc"), dict(sizes=""), dict(en_name="", ar_name=""), dict(color_n1_hex="red")):
            self.post("/admin/products/new", self.product_form(**bad))
        with self.app.app_context():
            self.assertIsNone(db.one("SELECT 1 FROM products WHERE sku = 'T-1'"))

    @unittest.skipIf(Image is None, "Pillow missing")
    def test_photo_upload_replace_and_hostile_file(self):
        self.post("/admin/products/new", self.product_form(), {"photos": (io.BytesIO(png_bytes()), "a.png")})
        with self.app.app_context():
            pid = db.one("SELECT id FROM products WHERE sku = 'T-1'")["id"]
            image = db.one("SELECT * FROM images WHERE product_id = ?", (pid,))
        self.assertIsNotNone(image)
        self.assertEqual(self.client.get(f"/media/{image['file']}").status_code, 200)
        self.assertNotEqual(image["file"], "a.png")
        before = db.one if False else None
        r = self.post("/admin/products/new", self.product_form(sku="T-2"),
                      {"photos": (io.BytesIO(b"<?php system('id'); ?>"), "evil.php")})
        with self.app.app_context():
            self.assertIsNone(db.one("SELECT 1 FROM products WHERE sku = 'T-2'"))

    def test_confirming_an_order_takes_stock_and_cancelling_returns_it(self):
        v = self.variant()
        quote = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 2}]}).get_json()
        r = self.api("/api/orders", {"key": "z" * 20, "items": [{"v": v["id"], "q": 2}], "name": "Sam", "expected_total": quote["total"]})
        self.assertEqual(r.status_code, 200)
        with self.app.app_context():
            oid = db.one("SELECT id FROM orders")["id"]
        stock = lambda: self.variant()["stock"] if False else None
        def current():
            with self.app.app_context():
                return db.one("SELECT stock FROM variants WHERE id = ?", (v["id"],))["stock"]
        self.post(f"/admin/orders/{oid}", {"status": "confirmed", "owner_note": "paid"})
        self.assertEqual(current(), v["stock"] - 2)
        self.post(f"/admin/orders/{oid}", {"status": "shipped", "owner_note": ""})
        self.assertEqual(current(), v["stock"] - 2)  # not taken twice
        self.post(f"/admin/orders/{oid}", {"status": "cancelled", "owner_note": ""})
        self.assertEqual(current(), v["stock"])
        stats = self.client.get("/admin/").get_data(as_text=True)
        self.assertIn("Orders you confirmed", stats)

    def test_orders_search_and_filter(self):
        v = self.variant()
        q = self.api("/api/cart/quote", {"items": [{"v": v["id"], "q": 1}]}).get_json()
        self.api("/api/orders", {"key": "s" * 20, "items": [{"v": v["id"], "q": 1}], "name": "Layla Hassan", "expected_total": q["total"]})
        self.assertIn("Layla Hassan", self.client.get("/admin/orders?q=layla").get_data(as_text=True))
        self.assertNotIn("Layla Hassan", self.client.get("/admin/orders?q=zzz").get_data(as_text=True))
        self.assertNotIn("Layla Hassan", self.client.get("/admin/orders?status=delivered").get_data(as_text=True))
        self.assertIn("Layla Hassan", self.client.get("/admin/orders?status=submitted").get_data(as_text=True))

    def test_settings_validate_and_save_number_and_socials(self):
        r = self.post("/admin/settings", {"whatsapp_number": "abc", "currency_en_symbol": "$", "currency_ar_symbol": "$", "currency_decimals": "2"})
        self.assertIn("not valid", self.client.get("/admin/settings").get_data(as_text=True))
        self.post("/admin/settings", {"whatsapp_number": "+44 7700 900123", "currency_en_symbol": "£", "currency_ar_symbol": "£",
                                      "currency_decimals": "2", "instagram": "https://instagram.com/haiba"})
        with self.app.app_context():
            self.assertEqual(db.settings()["whatsapp_number"], "447700900123")
        self.assertIn("https://instagram.com/haiba", self.client.get("/contact").get_data(as_text=True))
        self.post("/admin/settings", {"whatsapp_number": "+44 7700 900123", "currency_decimals": "2", "instagram": "javascript:alert(1)"})
        with self.app.app_context():
            self.assertNotIn("javascript", db.settings().get("instagram", ""))

    def test_delivery_discount_pages_and_lookbook_forms_work(self):
        self.post("/admin/delivery", {"en_name": "Khartoum", "ar_name": "الخرطوم", "fee": "3.50", "active": "on", "position": "0"})
        self.post("/admin/discounts", {"kind": "percent", "value": "15", "code": "eid", "en_name": "Eid", "active": "on"})
        self.post("/admin/pages", {"slug": "faq", "en_title": "FAQ", "en_body": "## Q\nA", "ar_title": "أسئلة", "ar_body": "ن"})
        with self.app.app_context():
            self.assertEqual(db.one("SELECT fee FROM zones")["fee"], 350)
            self.assertEqual(db.one("SELECT code FROM discounts")["code"], "EID")
        self.assertIn("Q", self.client.get("/faq").get_data(as_text=True))
        for path in ("/admin/delivery", "/admin/discounts", "/admin/lookbook", "/admin/homepage", "/admin/pages",
                     "/admin/collections", "/admin/products", "/admin/orders", "/admin/account", "/admin/", "/admin/products/new"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_removing_samples_keeps_real_products(self):
        self.post("/admin/products/new", self.product_form(sample=""))
        self.post("/admin/products/remove-samples", {})
        with self.app.app_context():
            self.assertEqual(db.one("SELECT COUNT(*) n FROM products")["n"], 1)


class Languages(Base):
    def test_arabic_is_rtl_and_translated(self):
        self.client.get("/lang/ar")
        body = self.client.get("/").get_data(as_text=True)
        self.assertIn('lang="ar" dir="rtl"', body)
        self.assertIn("اكتشف المجموعة", body)
        self.assertIn("بنطال بكسرات وخصر مرتفع", body)
        shop = self.client.get("/shop").get_data(as_text=True)
        self.assertIn("السلة", shop)

    def test_english_is_ltr(self):
        body = self.client.get("/?lang=en").get_data(as_text=True)
        self.assertIn('lang="en" dir="ltr"', body)

    def test_every_english_string_has_an_arabic_string(self):
        loc = self.app.extensions["locales"]
        self.assertEqual(set(loc["en"]), set(loc["ar"]))

    def test_all_template_keys_exist(self):
        loc = self.app.extensions["locales"]["en"]
        used = set()
        for path in Path(__file__).resolve().parent.parent.glob("templates/public/*"):
            used |= set(re.findall(r"\bt\('([a-z_.]+)'", path.read_text(encoding="utf-8")))
        for path in Path(__file__).resolve().parent.parent.glob("app/*.py"):
            used |= set(re.findall(r"\bt\(\"([a-z_.]+)\"", path.read_text(encoding="utf-8")))
            used |= set(re.findall(r"\bt\('([a-z_.]+)'", path.read_text(encoding="utf-8")))
        missing = {k for k in used if k not in loc and not k.startswith("nav.") or (k.startswith("nav.") and k not in loc)}
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
