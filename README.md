# HAIBA BRAND store

A complete online store for classic menswear and trousers: English and Arabic (right to left), a cart, WhatsApp ordering, and a private dashboard for the owner.

## What is real and what is not

| Works now | Not included (and why) |
|---|---|
| Storefront, collections, product window with gallery, colours, sizes, quantity | **Online payment.** Customers pay you after WhatsApp confirms the order. |
| Cart and totals calculated on the server: total = subtotal + delivery − discount | **Reading WhatsApp chats.** The store only opens a chat with a ready message. It cannot see whether the customer pressed send. That needs the official WhatsApp Business API, which is a separate paid service. |
| WhatsApp message in the customer's language (or always one language), correctly encoded | **Real model photography.** The pictures supplied are drawn placeholders. Upload your own photos in the dashboard. |
| Owner dashboard: products, photos, sizes, colours, stock, collections, orders, lookbook, homepage, delivery, discounts, pages, settings, statistics | **Legal text.** FAQ, shipping, returns, privacy and terms are editable drafts with [placeholders]. Have them checked for your country. |
| Orders marked "Sent from website (not confirmed)" until you confirm them; stock leaves only when you confirm | **Next.js, React, Three.js, GSAP, PostgreSQL.** I used Flask and SQLite with plain CSS and JavaScript so it runs on a phone (Pydroid 3), a laptop or a cheap server, with no build step. The 3D and motion effects are done in CSS and a little JavaScript, and respect "reduce motion". |
| Arabic translations of the whole interface | Have a native Arabic speaker read them before launch. |

## Run it on your computer or in Pydroid 3

1. Install Python 3.10 or newer. In Pydroid 3 open the pip menu and install `Flask` and `Pillow`.
2. Open `run.py` and run it. (Computer: `pip install -r requirements.txt`, then `python run.py`.)
3. The first time, it asks you to choose an owner username and password (at least 10 characters).
4. Open `http://127.0.0.1:5000` for the store and `http://127.0.0.1:5000/admin` for the dashboard.

Sample products and artwork load into an empty store. Your data lives in the `instance` folder (database, uploaded photos, secret key). Back it up with `python manage.py backup`.

## What you must set yourself

Everything below is in the dashboard unless noted.

1. **WhatsApp number** (Settings). The store refuses orders until it is set. Use the international format, e.g. `+249 91 234 5678`.
2. **Owner account.** Created on first run. Reset the password with `python manage.py create-admin`.
3. **Delivery fees** (Delivery). Nothing is invented: with no fee set, customers see "To be confirmed" and you agree it on WhatsApp.
4. **Discounts** (Discounts), if you want any.
5. **Currency symbol** (Settings). The sample shows `$`.
6. **Your photos:** products, collection tiles, lookbook and campaign, and the homepage banner (Products, Collections, Lookbook, Homepage). Then press **Remove all sample products** on the Products page.
7. **Texts:** About, FAQ, Shipping, Returns, Privacy, Terms (Policy pages). Replace everything in [square brackets].
8. **Contact details and social links** (Settings).
9. **Domain and HTTPS:** from your hosting provider (see below).
10. **Logo:** the supplied mark is traced to vector in `static/img/mark.svg`. Replace it if you receive a master file.

## Put it online

The store needs a host that runs Python. Options, simplest first:

- **A small Linux server (VPS).** Copy the folder, then:
  ```
  pip install -r requirements.txt gunicorn
  export HAIBA_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_hex(32))')"
  export HAIBA_SITE_URL="https://yourdomain.com"
  export HAIBA_TRUST_PROXY=1          # when behind nginx or Caddy
  python manage.py create-admin
  gunicorn -w 2 -b 127.0.0.1:8000 wsgi:application
  ```
  Put nginx or Caddy in front with an HTTPS certificate (Let's Encrypt). `wsgi.py` turns on secure cookies, so HTTPS is required.
- **PythonAnywhere** or a similar Python host: create a Flask web app that points at `wsgi.py`. Check their current plan limits first. At the time of writing their free plan allows one web app that expires after a month and has 512 MB of disk, so a paid plan is the safer choice for a real shop.

Keep the `instance` folder on permanent disk. It holds the orders and photos.

### Settings you can change with environment variables

| Variable | Meaning |
|---|---|
| `HAIBA_SECRET_KEY` | Signs login cookies. If unset, one is created in `instance/secret_key`. |
| `HAIBA_DATA_DIR` | Where the database and photos live (default `instance`). |
| `HAIBA_ADMIN_PATH` | Dashboard address, default `admin`. Changing it to something private is a small extra. It is not a substitute for the password. |
| `HAIBA_SITE_URL` | Your public address, used in links for search engines. |
| `HAIBA_SECURE_COOKIES` | `1` on HTTPS (set automatically by `wsgi.py`). |
| `HAIBA_TRUST_PROXY` | `1` behind a reverse proxy, so visitors' real addresses are seen. |
| `PORT`, `HAIBA_HOST` | For `run.py`. Set `HAIBA_HOST=0.0.0.0` to open it to your Wi-Fi. |

## Security in brief

Passwords are hashed (PBKDF2-SHA256, 600,000 rounds). Sign-in is limited to 5 tries per 15 minutes, sessions end after 2 hours idle, and changing the password signs out other devices. Every dashboard page checks the owner role on the server, and every change needs a CSRF token. Prices, stock, fees and discounts are always read from the database: the browser only says which items and how many. Uploaded photos are checked, re-encoded and renamed. A strict Content-Security-Policy blocks injected scripts. Nothing secret is sent to the browser.

## How orders work

1. The customer reviews the summary and presses **Complete your order on WhatsApp**.
2. The store saves the order as **Sent from website (not confirmed)**, then opens WhatsApp with the message ready.
3. Nothing is confirmed until the customer presses send and you reply.
4. In the dashboard, mark the order **Confirmed on WhatsApp**. Stock is deducted then, and the sale counts in the statistics. Cancelling returns the stock.

## Adding a language

Copy `locales/en.json` to `locales/fr.json`, translate the values, and set `"dir": "ltr"` (or `"rtl"`) and `"name"` inside `_meta`. The language then appears in the menu and in the dashboard forms. Add the same language's `name` fields to products by editing them in the dashboard.

## Tests

`python -m unittest discover -s tests -v` runs 39 checks: totals, the WhatsApp link, login lockout, permissions, CSRF, uploads, stock handling, and both languages.

## Folder map

`app/` Python code · `templates/` pages · `static/` CSS, JavaScript, fonts, images · `locales/` interface text · `tools/make_placeholders.py` draws the sample artwork · `instance/` your data (never share it).

Fonts: Cardo, DM Sans, Tajawal and Noto Kufi Arabic, all under the SIL Open Font License (`static/fonts/LICENSES.txt`).
