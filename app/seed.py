"""Demonstration content, loaded once into an empty database.

Everything here is editable or removable from the dashboard. Prices, stock and
descriptions are examples, not real HAIBA BRAND data.
"""
from . import db


def L(en, ar, field="name"):
    return {"en": {field: en}, "ar": {field: ar}}


def T(en, ar):
    """{'en': {title, body}, 'ar': {...}} from two tuples."""
    return {"en": {"title": en[0], "body": en[1]}, "ar": {"title": ar[0], "body": ar[1]}}


COLORS = {
    "black": ("#17171a", "Black", "أسود"),
    "charcoal": ("#3d3e42", "Charcoal", "رمادي فحمي"),
    "navy": ("#1f2a44", "Navy", "كحلي"),
    "stone": ("#b8ad9c", "Stone", "حجري"),
    "sand": ("#c2a67e", "Sand", "رملي"),
    "olive": ("#5a5d43", "Olive", "زيتي"),
    "brown": ("#4f3b2e", "Tobacco", "بني تبغي"),
    "ivory": ("#e9e2d3", "Ivory", "عاجي"),
    "white": ("#f4f4f1", "White", "أبيض"),
    "sky": ("#b9c9da", "Pale blue", "أزرق فاتح"),
}

COLLECTIONS = [
    ("formal-trousers", "Formal Trousers", "البناطيل الرسمية",
     "High waists, clean creases.", "خصر مرتفع وكسرة واضحة."),
    ("casual-classic-pants", "Casual Classic Pants", "البناطيل الكلاسيكية الكاجوال",
     "Ease without losing the line.", "راحة لا تُفقدك أناقة القصّة."),
    ("classic-shirts", "Classic Shirts", "القمصان الكلاسيكية",
     "Made to be tucked in.", "قمصان صُمّمت لتُلبس داخل البنطال."),
    ("complete-outfits", "Complete Classic Outfits", "الإطلالات الكلاسيكية الكاملة",
     "Shirt and trouser, already matched.", "قميص وبنطال متناسقان."),
]

TROUSER_SIZES = ["30", "32", "34", "36", "38"]
SHIRT_SIZES = ["S", "M", "L", "XL", "XXL"]

# slug, collection, price, colours, sizes, flags, EN name, AR name, EN text, AR text, EN fit, AR fit
PRODUCTS = [
    ("high-waist-pleated-trouser", "formal-trousers", 85, ["black", "charcoal", "stone"], TROUSER_SIZES,
     "featured best", "High-Waist Pleated Trouser", "بنطال بكسرات وخصر مرتفع",
     "Two forward pleats fall into a sharp centre crease. The waistband sits at the natural waist and keeps a tucked shirt in place.",
     "كسرتان أماميتان تنسابان إلى خط كيّ حادّ. يستقر الخصر عند موضعه الطبيعي ويثبّت القميص داخل البنطال.",
     "High waist, double pleat, tapered leg", "خصر مرتفع، كسرتان، ساق تضيق تدريجياً"),
    ("flat-front-dress-trouser", "formal-trousers", 78, ["navy", "charcoal", "black"], TROUSER_SIZES,
     "featured new", "Flat-Front Dress Trouser", "بنطال رسمي بواجهة مستوية",
     "A quiet front and a straight leg. The trouser for days that call for a jacket.",
     "واجهة هادئة وساق مستقيمة، لأيام تستدعي ارتداء السترة.",
     "High waist, flat front, straight leg", "خصر مرتفع، واجهة مستوية، ساق مستقيمة"),
    ("side-adjuster-trouser", "formal-trousers", 92, ["brown", "black"], TROUSER_SIZES,
     "new best", "Side-Adjuster Trouser", "بنطال بمشدّ جانبي",
     "No belt needed. Metal side adjusters set the fit at the waist.",
     "لا حاجة إلى حزام؛ مشدّان معدنيان على الجانبين يضبطان المقاس.",
     "High waist, single pleat, side adjusters", "خصر مرتفع، كسرة واحدة، مشدّ جانبي"),
    ("relaxed-chino", "casual-classic-pants", 62, ["sand", "olive", "navy"], TROUSER_SIZES,
     "featured best", "Relaxed Classic Chino", "بنطال تشينو كلاسيكي مريح",
     "A softer cloth and a little more room through the thigh, with the same high waist.",
     "قماش ألين واتساع أكبر قليلاً عند الفخذ، مع الخصر المرتفع نفسه.",
     "High waist, relaxed thigh, straight hem", "خصر مرتفع، فخذ مريح، طرف مستقيم"),
    ("linen-drawcord-trouser", "casual-classic-pants", 58, ["ivory", "brown"], TROUSER_SIZES,
     "new", "Drawcord Linen-Look Trouser", "بنطال بمظهر الكتان ورباط",
     "Light and easy for warm days, cut neatly enough to wear out.",
     "خفيف ومريح للأيام الحارة، بقصّة مرتّبة تصلح للخروج.",
     "Mid-high waist, drawcord, wide leg", "خصر متوسط الارتفاع، رباط، ساق واسعة"),
    ("poplin-dress-shirt", "classic-shirts", 48, ["white", "sky", "black"], SHIRT_SIZES,
     "featured best", "Poplin Dress Shirt", "قميص بوبلين رسمي",
     "A crisp collar that holds its shape, and a longer body that stays tucked.",
     "ياقة متماسكة تحافظ على شكلها، وطول إضافي يبقيه داخل البنطال.",
     "Slim through the body, point collar", "قصّة محدّدة، ياقة مدبّبة"),
    ("oxford-shirt", "classic-shirts", 45, ["sky", "white"], SHIRT_SIZES,
     "", "Oxford Shirt", "قميص أكسفورد",
     "A textured everyday shirt with a button-down collar.",
     "قميص يومي بنسيج بارز وياقة بأزرار.",
     "Regular fit, button-down collar", "قصّة عادية، ياقة بأزرار"),
    ("camp-collar-shirt", "classic-shirts", 42, ["black", "ivory", "olive"], SHIRT_SIZES,
     "new featured", "Camp Collar Shirt", "قميص بياقة مفتوحة",
     "An open collar for evenings. Wear it tucked into a pleated trouser.",
     "ياقة مفتوحة للأمسيات، ويُلبس داخل بنطال بكسرات.",
     "Relaxed fit, short sleeve", "قصّة مريحة، كمّ قصير"),
    ("evening-set", "complete-outfits", 135, ["black", "navy"], SHIRT_SIZES,
     "featured", "The Evening Set", "طقم المساء",
     "Dress shirt and pleated trouser in one dark tone, sold as a pair.",
     "قميص رسمي وبنطال بكسرات بلون داكن واحد، يباعان معاً.",
     "Shirt and trouser; trouser cut to match your shirt size", "قميص وبنطال؛ مقاس البنطال موافق لمقاس القميص"),
    ("weekend-set", "complete-outfits", 110, ["ivory", "sand"], SHIRT_SIZES,
     "new", "The Weekend Set", "طقم نهاية الأسبوع",
     "Camp collar shirt and relaxed trouser in warm, light tones.",
     "قميص بياقة مفتوحة وبنطال مريح بألوان دافئة وفاتحة.",
     "Shirt and trouser; trouser cut to match your shirt size", "قميص وبنطال؛ مقاس البنطال موافق لمقاس القميص"),
]

SETTINGS = {
    "whatsapp_number": "",
    "wa_message_lang": "customer",
    "currency": L("$", "$", "symbol"),
    "currency_decimals": 2,
    "hero": {
        "en": {"title": "Presence starts at the waist.",
               "subtitle": "Classic high-waist trousers and shirts for men who dress with intention."},
        "ar": {"title": "الهيبة تبدأ من الخصر",
               "subtitle": "بناطيل كلاسيكية بخصر مرتفع، وقمصان لرجلٍ يختار مظهره بعناية."},
    },
    "hero_left": "seed/hero-left.jpg",
    "hero_right": "seed/hero-right.jpg",
    "intro": T(("One line, from waist to floor.",
                "HAIBA means presence. We cut classic menswear around one idea: a high waist and a clean crease "
                "make a man stand differently. Trousers come first, and everything else is made to wear with them."),
               ("خط واحد، من الخصر إلى القدم",
                "الهيبة حضورٌ يسبق الكلام. نصمّم الأزياء الرجالية الكلاسيكية حول فكرة واحدة: الخصر المرتفع "
                "وخط الكيّ النظيف يغيّران وقفة الرجل. البنطال أولاً، وكل ما عداه صُنع ليُلبس معه.")),
    "intro_image": "seed/intro.jpg",
    "announcement": L("", "", "text"),
    "announcement_on": False,
    "email": "",
    "phone": "",
    "address": L("", "", "text"),
}

PAGES = {
    "about": T(("About HAIBA BRAND",
                "HAIBA BRAND makes classic menswear, with trousers at its centre.\n\n## What we care about\n"
                "A waist that sits where it should. A crease that stays sharp. Colours that work together, so getting "
                "dressed is simple.\n\n## Our story\n[Write how and where HAIBA BRAND began.]"),
               ("عن هيبة",
                "تصنع HAIBA BRAND الأزياء الرجالية الكلاسيكية، والبنطال في قلبها.\n\n## ما يهمّنا\n"
                "خصر في موضعه الصحيح، وخط كيّ يبقى واضحاً، وألوان متناسقة تجعل اختيار الملابس سهلاً.\n\n"
                "## قصتنا\n[اكتب كيف وأين بدأت هيبة.]")),
    "faq": T(("Frequently asked questions",
              "## How do I order?\nAdd items to your cart, review the total, then send the prepared message on WhatsApp.\n\n"
              "## Is my order confirmed when WhatsApp opens?\nNo. You need to press send, and HAIBA BRAND will reply to confirm.\n\n"
              "## How do I pay?\n[List your payment methods.]\n\n## Which size should I choose?\n"
              "Trouser sizes are waist sizes in inches. Because our trousers sit high, measure around your natural waist, "
              "just above the navel. If you are unsure, ask us on WhatsApp."),
             ("الأسئلة الشائعة",
              "## كيف أطلب؟\nأضف القطع إلى السلة وراجع المجموع، ثم أرسل الرسالة الجاهزة عبر واتساب.\n\n"
              "## هل يتأكد طلبي بمجرد فتح واتساب؟\nلا. عليك الضغط على إرسال، وسيردّ عليك فريق هيبة للتأكيد.\n\n"
              "## كيف أدفع؟\n[اذكر طرق الدفع.]\n\n## أي مقاس أختار؟\n"
              "مقاسات البناطيل هي قياس الخصر بالبوصة. ولأن خصر بناطيلنا مرتفع، قِس محيط خصرك الطبيعي فوق السرّة "
              "مباشرة. وإن ترددت فاسألنا عبر واتساب.")),
    "shipping": T(("Shipping and delivery",
                   "## Where we deliver\n[List your cities or countries.]\n\n## How long it takes\n"
                   "[Number] working days after we confirm your order on WhatsApp.\n\n## Cost\n"
                   "The delivery fee is shown in your order summary when it is set. Otherwise we confirm it on WhatsApp "
                   "before you pay."),
                  ("الشحن والتوصيل",
                   "## أين نوصّل\n[اذكر المدن أو الدول.]\n\n## مدة التوصيل\n"
                   "[العدد] أيام عمل بعد تأكيد طلبك عبر واتساب.\n\n## التكلفة\n"
                   "تظهر رسوم التوصيل في ملخص طلبك متى كانت محددة، وإلا نؤكدها لك عبر واتساب قبل الدفع.")),
    "returns": T(("Returns and exchanges",
                  "You can ask for an exchange or return within [number] days of delivery.\n\n## Condition\n"
                  "Unworn, unwashed, with tags attached.\n\n## How to start\nMessage us on WhatsApp with your order "
                  "reference.\n\n## Refunds\n[Explain how and when you refund.]"),
                 ("الاستبدال والاسترجاع",
                  "يمكنك طلب الاستبدال أو الاسترجاع خلال [العدد] أيام من الاستلام.\n\n## حالة القطعة\n"
                  "غير ملبوسة ولا مغسولة، وبطاقاتها عليها.\n\n## كيف تبدأ\nراسلنا عبر واتساب مع رقم طلبك.\n\n"
                  "## استرداد المبلغ\n[وضّح طريقة الاسترداد وموعده.]")),
    "privacy": T(("Privacy policy",
                  "## What we collect\nThe name, optional phone number, notes and items you submit at checkout. We use "
                  "them to handle your order.\n\n## WhatsApp\nWhen you send your order, WhatsApp's own privacy policy "
                  "applies to that conversation.\n\n## Cookies\nWe remember your language. Your cart is kept on your own "
                  "device. We do not use advertising trackers.\n\n## Your choices\nAsk us to correct or delete your "
                  "details at [email].\n\n[Have this page checked against the law where you sell.]"),
                 ("سياسة الخصوصية",
                  "## ما الذي نجمعه\nالاسم ورقم الهاتف (اختياري) والملاحظات والقطع التي ترسلها عند الطلب، ونستخدمها "
                  "لتنفيذ طلبك.\n\n## واتساب\nعند إرسال طلبك تنطبق سياسة الخصوصية الخاصة بواتساب على المحادثة.\n\n"
                  "## ملفات الارتباط\nنتذكر لغتك المفضلة، وتبقى سلتك على جهازك. لا نستخدم أدوات تتبّع إعلانية.\n\n"
                  "## خياراتك\nاطلب تصحيح بياناتك أو حذفها عبر [البريد الإلكتروني].\n\n"
                  "[راجِع هذه الصفحة وفق قوانين البلد الذي تبيع فيه.]")),
    "terms": T(("Terms and conditions",
                "## Orders\nSending an order is a request to buy. It is accepted only when HAIBA BRAND confirms it on "
                "WhatsApp.\n\n## Prices and stock\nWe may correct errors before confirming. Stock is reserved when we "
                "confirm.\n\n## Payment\n[Your payment terms.]\n\n## Contact\n[Business name, address and email.]"),
               ("الشروط والأحكام",
                "## الطلبات\nإرسال الطلب هو طلب شراء، ولا يُعد مقبولاً إلا بعد تأكيد هيبة عبر واتساب.\n\n"
                "## الأسعار والمخزون\nقد نصحّح الأخطاء قبل التأكيد، ويُحجز المخزون عند التأكيد.\n\n"
                "## الدفع\n[شروط الدفع.]\n\n## التواصل\n[اسم النشاط التجاري والعنوان والبريد الإلكتروني.]")),
}

LOOKS = [
    ("look", "seed/look-1.jpg", "evening-set", ("After dark", "Black on black, pleated."), ("بعد المغيب", "أسود على أسود مع كسرات.")),
    ("look", "seed/look-2.jpg", "weekend-set", ("Friday morning", "Ivory and sand in soft light."), ("صباح الجمعة", "عاجي ورملي في ضوء هادئ.")),
    ("look", "seed/look-3.jpg", "flat-front-dress-trouser", ("The office", "Navy trouser, white poplin."), ("المكتب", "بنطال كحلي وقميص أبيض.")),
    ("look", "seed/look-4.jpg", "relaxed-chino", ("Off duty", "Olive chino, black camp collar."), ("خارج الدوام", "تشينو زيتي وقميص أسود.")),
    ("look", "seed/look-5.jpg", "side-adjuster-trouser", ("No belt", "Tobacco trouser with side adjusters."), ("بلا حزام", "بنطال تبغي بمشدّ جانبي.")),
    ("campaign", "seed/campaign.jpg", "high-waist-pleated-trouser", ("The first collection", "Cut high. Pressed sharp."), ("المجموعة الأولى", "خصر مرتفع وكيّ حادّ.")),
]


def seed_if_empty():
    if db.one("SELECT 1 FROM settings"):
        return
    conn = db.get_db()
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM settings").fetchone():
            return
        for key, value in SETTINGS.items():
            conn.execute("INSERT INTO settings VALUES (?, ?)", (key, db.dumps(value)))
        for slug, content in PAGES.items():
            conn.execute("INSERT INTO pages VALUES (?, ?)", (slug, db.dumps(content)))
        cids = {}
        for pos, (slug, en, ar, text_en, text_ar) in enumerate(COLLECTIONS):
            content = {"en": {"name": en, "text": text_en}, "ar": {"name": ar, "text": text_ar}}
            cids[slug] = conn.execute(
                "INSERT INTO collections (slug, position, featured, image, i18n) VALUES (?,?,1,?,?)",
                (slug, pos, f"seed/c-{slug}.jpg", db.dumps(content))).lastrowid
        pids = {}
        for pos, (slug, coll, price, colors, sizes, flags, en, ar, d_en, d_ar, fit_en, fit_ar) in enumerate(PRODUCTS):
            content = {
                "en": {"name": en, "description": d_en,
                       "specs": f"Fit: {fit_en}\nFabric: add your fabric composition\nCare: add washing instructions"},
                "ar": {"name": ar, "description": d_ar,
                       "specs": f"القصّة: {fit_ar}\nالقماش: أضف تركيبة القماش\nالعناية: أضف تعليمات الغسيل"},
            }
            pid = conn.execute(
                "INSERT INTO products (slug, sku, price, featured, is_new, bestseller, sample, position, i18n, "
                "created_at) VALUES (?,?,?,?,?,?,1,?,?,?)",
                (slug, f"HB-{pos + 1:03d}", price * 100, int("featured" in flags), int("new" in flags),
                 int("best" in flags), pos, db.dumps(content), db.now())).lastrowid
            pids[slug] = pid
            conn.execute("INSERT INTO product_collections VALUES (?, ?)", (pid, cids[coll]))
            for c_index, key in enumerate(colors):
                hexa, name_en, name_ar = COLORS[key]
                color_id = conn.execute("INSERT INTO colors (product_id, hex, position, i18n) VALUES (?,?,?,?)",
                                        (pid, hexa, c_index, db.dumps(L(name_en, name_ar)))).lastrowid
                for s_index, size in enumerate(sizes):
                    stock = (pos * 7 + c_index * 5 + s_index * 3) % 9  # varied, includes sold-out sizes
                    conn.execute("INSERT INTO variants (product_id, color_id, size, position, stock) "
                                 "VALUES (?,?,?,?,?)", (pid, color_id, size, c_index * 100 + s_index, stock))
                conn.execute("INSERT INTO images (product_id, color_id, file, position) VALUES (?,?,?,?)",
                             (pid, color_id, f"seed/p-{slug}-{key}.jpg", c_index * 2))
            conn.execute("INSERT INTO images (product_id, color_id, file, position) VALUES (?,?,?,?)",
                         (pid, None, f"seed/p-{slug}-detail.jpg", 1))
        for pos, (kind, image, slug, en, ar) in enumerate(LOOKS):
            content = {"en": {"title": en[0], "text": en[1]}, "ar": {"title": ar[0], "text": ar[1]}}
            conn.execute("INSERT INTO looks (kind, image, position, product_id, i18n) VALUES (?,?,?,?,?)",
                         (kind, image, pos, pids[slug], db.dumps(content)))


def remove_samples():
    """Delete sample products and lookbook entries that still use sample art."""
    from . import media
    files = [r["file"] for r in db.query(
        "SELECT i.file FROM images i JOIN products p ON p.id = i.product_id WHERE p.sample = 1")]
    db.execute("DELETE FROM products WHERE sample = 1")
    db.execute("DELETE FROM looks WHERE image LIKE 'seed/%'")
    for name in files:
        media.delete_upload(name)
