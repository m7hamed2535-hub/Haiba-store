"""Draws the sample artwork in static/seed/ (illustrations, not photographs).

Run from the project folder:  python tools/make_placeholders.py
Needs Playwright + Chromium. You never need this once you upload real photos.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.seed import COLORS, PRODUCTS  # noqa: E402

OUT = ROOT / "static" / "seed"


def lum(hexa):
    r, g, b = (int(hexa[i:i + 2], 16) for i in (1, 3, 5))
    return (0.3 * r + 0.59 * g + 0.11 * b) / 255


def mix(a, b, t):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(pa, pb))


def widen(content, factor):
    return f'<g transform="translate(300 0) scale({factor} 1) translate(-300 0)">{content}</g>'


class Art:
    def __init__(self):
        self.n = 0
        self.defs = []

    def uid(self):
        self.n += 1
        return f"i{self.n}"

    # ----- cloth -----------------------------------------------------------
    def cloth(self, d, color, details="", weave="0.75 0.75", shade=(), shadow=True):
        """A filled shape with volume shading, woven grain and clipped details."""
        clip, noise = self.uid(), self.uid()
        self.defs.append(f'<clipPath id="{clip}"><path d="{d}"/></clipPath>')
        self.defs.append(
            f'<filter id="{noise}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">'
            f'<feTurbulence type="fractalNoise" baseFrequency="{weave}" numOctaves="3" seed="{self.n}"/>'
            '<feColorMatrix type="saturate" values="0"/>'
            '<feComponentTransfer><feFuncA type="table" tableValues="1 1"/>'
            '<feFuncR type="linear" slope="2.6" intercept="-.8"/><feFuncG type="linear" slope="2.6" intercept="-.8"/>'
            '<feFuncB type="linear" slope="2.6" intercept="-.8"/></feComponentTransfer></filter>')
        dark = 0.62 if lum(color) > 0.6 else 1.0
        volume = ""
        for x1, x2 in shade:
            g = self.uid()
            self.defs.append(
                f'<linearGradient id="{g}" gradientUnits="userSpaceOnUse" x1="{x1}" x2="{x2}" y1="0" y2="0">'
                f'<stop offset="0" stop-color="#000" stop-opacity="{.46 * dark}"/>'
                f'<stop offset=".3" stop-color="#fff" stop-opacity="{.04 if lum(color) < .2 else .09}"/>'
                f'<stop offset=".55" stop-color="#fff" stop-opacity=".03"/>'
                f'<stop offset="1" stop-color="#000" stop-opacity="{.4 * dark}"/></linearGradient>')
            volume += (f'<rect x="{min(x1, x2)}" y="-300" width="{abs(x2 - x1)}" height="2400" fill="url(#{g})"/>')
        cast = (f'<path d="{d}" transform="translate(22 26)" fill="#000" opacity=".3" filter="url(#blur22)"/>'
                if shadow else "")
        return (f'{cast}<path d="{d}" fill="{color}"/><g clip-path="url(#{clip})">{volume}'
                f'<rect x="-200" y="-300" width="1000" height="2400" filter="url(#{noise})" opacity=".17" '
                f'style="mix-blend-mode:soft-light"/>{details}</g>')

    @staticmethod
    def seam(d, color, width=1.6, dash=""):
        ink = "#000" if lum(color) > 0.28 else "#fff"
        opacity = .34 if ink == "#000" else .2
        dashed = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<path d="{d}" fill="none" stroke="{ink}" stroke-opacity="{opacity}" stroke-width="{width}"{dashed}/>'

    @staticmethod
    def fold(d, strength=.3, width=12, light=False):
        ink = "#fff" if light else "#000"
        return (f'<path d="{d}" fill="none" stroke="{ink}" stroke-opacity="{strength}" stroke-width="{width}" '
                f'stroke-linecap="round" filter="url(#blur7)" opacity=".62"/>')

    # ----- garments (local coordinates, centred on x=300) -------------------
    def trousers(self, color, style="pleated", hem=96):
        lo, ro = 288 - hem, 312 + hem  # outer hem edges
        d = (f"M192 0H408L414 62C430 130 440 205 438 270C432 520 {ro + 10} 850 {ro} 1150"
             f"Q{(ro + 312) / 2} 1162 312 1156C311 900 308 620 301 405Q300 396 299 405"
             f"C292 620 289 900 288 1156Q{(lo + 288) / 2} 1162 {lo} 1150"
             f"C{lo - 10} 850 168 520 162 270C160 205 170 130 186 62Z")
        s = lambda path, w=1.6, dash="": self.seam(path, color, w, dash)
        det = s("M186 62H414", 2.4) + s("M188 55H412", 1, "5 4") + s("M300 0V62", 1.4)
        det += s("M300 62V330Q298 385 301 405", 2) + s("M326 64V300Q324 338 302 352", 1.3, "6 4")
        det += s("M212 64Q196 140 166 214", 2.2) + s("M388 64Q404 140 434 214", 2.2)
        for x, sign in ((246, -1), (354, 1)):
            end = 1150
            hx = x + sign * 2
            if style in ("pleated", "adjuster"):
                det += s(f"M{x} 63Q{x + sign * 3} 150 {x} 250", 2.2)
                det += self.fold(f"M{x + 7} 70Q{x + 9} 150 {x + 2} 240", .28, 8)
                if style == "pleated":
                    det += s(f"M{x + sign * 28} 63Q{x + sign * 34} 130 {x + sign * 30} 200", 1.8)
            # pressed crease: a highlight with its own shadow
            det += self.fold(f"M{x} 190L{hx} {end}", .34 if lum(color) < .6 else .6, 3.5, light=True)
            det += self.fold(f"M{x + 5} 200L{hx + 5} {end}", .42 if lum(color) < .6 else .2, 5)
        det += self.fold("M300 396Q262 430 196 440", .34, 14) + self.fold("M302 398Q350 440 420 432", .28, 14)
        det += self.fold("M300 380Q280 470 262 520", .18, 16) + self.fold("M188 700Q236 722 286 704", .16, 18)
        det += self.fold("M414 660Q366 690 314 676", .18, 16)
        det += self.fold(f"M{lo} 1096Q{(lo + 288) / 2} 1122 286 1100", .3, 9)
        det += self.fold(f"M314 1112Q{(ro + 312) / 2} 1094 {ro} 1118", .3, 9)
        det += s(f"M{lo} 1130Q{(lo + 288) / 2} 1142 288 1136") + s(f"M312 1136Q{(ro + 312) / 2} 1142 {ro} 1130")
        extra = ""
        ink = mix(color, "#000000", .45)
        if style in ("pleated", "flat", "chino"):
            for x in (206, 262, 330, 386):
                det += f'<rect x="{x}" y="-2" width="9" height="68" fill="#fff" opacity=".04"/>' + s(
                    f"M{x} -2V66M{x + 9} -2V66", 1.4)
        if style == "adjuster":
            for x in (186, 372):
                extra += (f'<rect x="{x}" y="20" width="42" height="18" fill="{ink}"/>'
                          f'<rect x="{x + 13}" y="15" width="17" height="28" rx="2" fill="none" stroke="#c9b285" stroke-width="4"/>')
        if style == "drawcord":
            det += s("M186 18H414M186 30H414M186 42H414", 1.2, "3 3")
            cord = mix(color, "#000000", .2) if lum(color) > .5 else mix(color, "#ffffff", .35)
            extra += (f'<path d="M292 36C268 90 286 150 268 214M308 36C336 100 312 150 338 236" fill="none" stroke="{cord}" '
                      f'stroke-width="7" stroke-linecap="round"/><circle cx="292" cy="36" r="6" fill="{cord}"/>'
                      f'<circle cx="308" cy="36" r="6" fill="{cord}"/>')
        else:
            extra += self.button(300, 31, color, 7)
        weave = "0.7 0.22" if style == "drawcord" else ("0.5 0.5" if style == "chino" else "0.85 0.85")
        return widen(self.cloth(d, color, det, weave, shade=((162, 306), (294, 438))) + extra, 1.36)

    @staticmethod
    def button(x, y, color, r=6):
        face = mix(color, "#000000", .35) if lum(color) > .2 else mix(color, "#ffffff", .22)
        if lum(color) > .75:
            face = "#e6dfd0"
        return (f'<circle cx="{x + 1.5}" cy="{y + 2}" r="{r}" fill="#000" opacity=".35"/>'
                f'<circle cx="{x}" cy="{y}" r="{r}" fill="{face}"/>'
                f'<circle cx="{x - 2}" cy="{y}" r="1.2" fill="#000" opacity=".55"/>'
                f'<circle cx="{x + 2}" cy="{y}" r="1.2" fill="#000" opacity=".55"/>')

    def shirt(self, color, style="dress", tucked=False):
        short = style == "camp"
        bottom = 590 if tucked else 700
        body = (f"M236 22Q300 52 364 22L452 66Q468 76 462 130L430 250C424 330 408 410 410 470"
                f"C414 560 426 620 424 {bottom - 26}"
                + (f"L176 {bottom - 26}" if tucked else f"Q380 {bottom} 344 {bottom - 6}Q300 {bottom - 34} 256 {bottom - 6}"
                                                        f"Q220 {bottom} 176 {bottom - 26}")
                + "C174 620 186 560 190 470C192 410 176 330 170 250L138 130Q132 76 148 66Z")
        if short:
            left = "M150 66C118 92 98 190 78 300Q116 326 158 322C166 270 176 230 188 200L190 100Z"
            right = "M450 66C482 92 502 190 522 300Q484 326 442 322C434 270 424 230 412 200L410 100Z"
        else:
            left = "M150 66C112 100 106 260 92 420C84 500 70 570 66 628L118 640C132 570 146 500 154 430C166 340 178 260 190 190L190 100Z"
            right = "M450 66C488 100 494 260 508 420C516 500 530 570 534 628L482 640C468 570 454 500 446 430C434 340 422 260 410 190L410 100Z"
        s = lambda path, w=1.6, dash="": self.seam(path, color, w, dash)
        out = ""
        for d, x1, x2, cuff in ((left, 66, 190, "M68 592L122 604"), (right, 410, 534, "M532 592L478 604")):
            det = self.fold("M150 90Q136 230 126 330" if x1 < 300 else "M450 90Q464 230 474 330", .2, 14)
            if not short:
                det += s(cuff, 2) + self.fold("M104 424Q128 440 150 428" if x1 < 300 else "M496 424Q472 440 450 428", .3, 8)
                det += self.button(108 if x1 < 300 else 492, 620, color, 5)
            else:
                det += s("M86 288Q120 310 158 306" if x1 < 300 else "M514 288Q480 310 442 306", 1.6)
            out += self.cloth(d, color, det, shade=((x1, x2),))
        det = s("M286 72V700M314 72V700", 1.5) + s("M150 68Q178 130 188 200") + s("M450 68Q422 130 412 200")
        det += self.fold("M196 250Q236 300 232 390", .2, 16) + self.fold("M408 270Q366 330 374 430", .2, 16)
        det += self.fold("M194 476Q244 500 286 488", .22, 9) + self.fold("M406 500Q360 522 316 508", .2, 9)
        det += self.fold("M320 100V660", .22, 7) + self.fold("M278 100V660", .1, 9, light=True)
        if style == "oxford":
            det += s("M338 196H394V250L366 262L338 250Z", 1.8)
        weave = "0.45 0.45" if style == "oxford" else "1.1 1.1"
        out += self.cloth(body, color, det, weave, shade=((138, 462),), shadow=True)
        top = 122 if short else 96
        for y in range(top + 20, bottom - 40, 74):
            out += self.button(300, y, color)
        # collar
        lining = mix(color, "#000000", .55)
        band = mix(color, "#ffffff", .06)
        if short:
            out += f'<path d="M244 24Q300 40 356 24L300 140Z" fill="{lining}"/>'
            collar = ("M248 16L300 140L236 118L252 96L208 70Z", "M352 16L300 140L364 118L348 96L392 70Z")
        else:
            out += f'<path d="M240 20Q300 44 360 20L348 6Q300 24 252 6Z" fill="{lining}"/>'
            collar = ("M250 6Q282 40 300 66L262 112L224 40Z", "M350 6Q318 40 300 66L338 112L376 40Z")
        for index, d in enumerate(collar):
            det = s(d, 3) + self.fold("M255 30L290 80" if index == 0 else "M345 30L310 80", .18, 10, light=True)
            out += (f'<path d="{d}" transform="translate(3 6)" fill="#000" opacity=".28" filter="url(#blur7)"/>'
                    + self.cloth(d, band, det, shade=((210, 390),), shadow=False))
        if style == "oxford":
            out += self.button(262, 98, color, 4) + self.button(338, 98, color, 4)
        return widen(out, 1.18)

    def shoes(self, color="#1b1512"):
        out = ""
        for d in ("M196 1152Q240 1140 286 1150L292 1192Q290 1212 262 1214L196 1214Q166 1212 172 1194Q180 1166 196 1152Z",
                  "M314 1150Q360 1140 404 1152Q420 1166 428 1194Q434 1212 404 1214L338 1214Q310 1212 308 1192Z"):
            x = 232 if d.startswith("M196") else 368
            out += (f'<ellipse cx="{x}" cy="1214" rx="86" ry="11" fill="#000" opacity=".4" filter="url(#blur7)"/>'
                    f'<path d="{d}" fill="{color}"/><path d="M{x - 30} 1166Q{x} 1178 {x + 30} 1166" fill="none" stroke="#fff" stroke-opacity=".18" stroke-width="3"/>'
                    f'<path d="M{x - 40} 1188Q{x} 1176 {x + 36} 1190" fill="none" stroke="#fff" stroke-opacity=".12" stroke-width="12" filter="url(#blur7)"/>')
        return out

    def outfit(self, shirt, trouser, shirt_style="dress", trouser_style="pleated", hem=96, shoes="#1b1512"):
        """Shirt tucked into trousers, standing. Occupies y = 0 .. 1700."""
        return (self.shirt(shirt, shirt_style, tucked=True)
                + f'<g transform="translate(0 520)">{widen(self.shoes(shoes), 1.28)}{self.trousers(trouser, trouser_style, hem)}</g>')


# ----- scenes ---------------------------------------------------------------
def backdrop(w, h, wall, scene="studio", floor_at=.86):
    light = mix(wall, "#ffffff", .22 if lum(wall) > .4 else .1)
    deep = mix(wall, "#000000", .22 if lum(wall) > .4 else .45)
    out = (f'<defs><radialGradient id="bg" cx=".32" cy=".24" r=".95"><stop offset="0" stop-color="{light}"/>'
           f'<stop offset=".55" stop-color="{wall}"/><stop offset="1" stop-color="{deep}"/></radialGradient></defs>'
           f'<rect width="{w}" height="{h}" fill="url(#bg)"/>')
    glow = .2 if lum(wall) > .4 else .075
    if scene == "window":
        for i, x in enumerate((.02, .3, .58)):
            out += (f'<path d="M{w * (x + .3)} 0H{w * (x + .5)}L{w * (x + .24)} {h}H{w * (x + .04)}Z" fill="#fff" '
                    f'opacity="{glow * (1 - i * .2)}" filter="url(#blur22)"/>')
    if scene == "arch":
        aw, ax, ay = w * .66, w * .17, h * .1
        out += (f'<path d="M{ax} {h * floor_at}V{ay + aw / 2}A{aw / 2} {aw / 2} 0 0 1 {ax + aw} {ay + aw / 2}V{h * floor_at}Z" '
                f'fill="{deep}" opacity=".62"/>'
                f'<path d="M{ax} {ay + aw / 2}A{aw / 2} {aw / 2} 0 0 1 {ax + aw * .5} {ay}" fill="none" stroke="#fff" stroke-opacity=".25" stroke-width="6" filter="url(#blur7)"/>')
    if scene in ("window", "arch", "floor"):
        y = h * floor_at
        out += (f'<rect y="{y}" width="{w}" height="{h - y}" fill="{deep}" opacity=".5"/>'
                f'<rect y="{y}" width="{w}" height="3" fill="#000" opacity=".16"/>')
    return out


def vignette(w, h, strength=.3):
    return (f'<defs><radialGradient id="vg" cx=".5" cy=".45" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/>'
            f'<stop offset="1" stop-color="#000" stop-opacity="{strength}"/></radialGradient></defs>'
            f'<rect width="{w}" height="{h}" fill="url(#vg)"/>')


def page(w, h, art, body):
    return (f'<!doctype html><body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" style="display:block"><defs>'
            '<filter id="blur7" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="7"/></filter>'
            '<filter id="blur22" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="22"/></filter>'
            f'{"".join(art.defs)}</defs>{body}</svg></body>')


def place(content, x, y, scale):
    """Put a garment so that its centre line (local x=300) lands on canvas x."""
    return f'<g transform="translate({x - 300 * scale} {y}) scale({scale})">{content}</g>'


WALLS = {"black": "#d9d0c1", "charcoal": "#ddd6ca", "navy": "#d8d2c6", "stone": "#4a4640", "sand": "#38352f",
         "olive": "#dcd3c1", "brown": "#d6cab5", "ivory": "#55503f", "white": "#4b4d4c", "sky": "#3c4149"}
TROUSER_STYLE = {
    "high-waist-pleated-trouser": ("pleated", 90), "flat-front-dress-trouser": ("flat", 98),
    "side-adjuster-trouser": ("adjuster", 94), "relaxed-chino": ("chino", 108),
    "linen-drawcord-trouser": ("drawcord", 124),
}
SHIRT_STYLE = {"poplin-dress-shirt": "dress", "oxford-shirt": "oxford", "camp-collar-shirt": "camp"}


def hx(key):
    return COLORS[key][0]


def scenes():
    """Yield (filename, width, height, builder)."""
    for slug, _coll, _price, colors, *_ in PRODUCTS:
        for i, key in enumerate(colors):
            def front(a, slug=slug, key=key):
                wall = WALLS[key]
                if slug in TROUSER_STYLE:
                    style, hem = TROUSER_STYLE[slug]
                    body = place(a.trousers(hx(key), style, hem), 600, 130, 1.07)
                elif slug in SHIRT_STYLE:
                    body = place(a.shirt(hx(key), SHIRT_STYLE[slug]), 600, 280, 1.4)
                elif slug == "evening-set":
                    body = place(a.outfit(hx(key), hx(key)), 600, 70, .78)
                    wall = "#cfc5b4"
                else:
                    other = "sand" if key == "ivory" else "brown"
                    body = place(a.outfit(hx(key), hx(other), "camp", "drawcord", 118, "#4a3425"), 600, 70, .78)
                    wall = "#3f3a31"
                return backdrop(1200, 1500, wall, "window" if i == 0 else "studio") + body + vignette(1200, 1500, .22)
            yield f"p-{slug}-{key}.jpg", 1200, 1500, front

        def detail(a, slug=slug, colors=colors):
            key = colors[0]
            wall = WALLS[key]
            if slug in TROUSER_STYLE:
                style, hem = TROUSER_STYLE[slug]
                body = place(a.trousers(hx(key), style, hem), 600, 230, 3.1)
            elif slug in SHIRT_STYLE:
                body = place(a.shirt(hx(key), SHIRT_STYLE[slug]), 640, 260, 3.4)
            else:
                pair = (hx(key), hx(key)) if slug == "evening-set" else (hx(key), hx("sand"))
                body = place(a.outfit(*pair, "dress" if slug == "evening-set" else "camp"), 600, -860, 2.5)
                wall = "#cfc5b4" if slug == "evening-set" else "#3f3a31"
            return backdrop(1200, 1500, wall) + body + vignette(1200, 1500, .45)
        yield f"p-{slug}-detail.jpg", 1200, 1500, detail

    def hero(shirt, trouser, wall, shirt_style, style, hem, shoe="#14100e"):
        def build(a):
            return (backdrop(900, 1500, wall, "window", .9)
                    + place(a.outfit(shirt, trouser, shirt_style, style, hem, shoe), 450, 150, .71)
                    + vignette(900, 1500, .42))
        return build
    yield "hero-left.jpg", 900, 1500, hero(hx("ivory"), "#242428", "#6d5c41", "dress", "pleated", 92)
    yield "hero-right.jpg", 900, 1500, hero("#1b1b1f", hx("stone"), "#2b2a28", "camp", "pleated", 94, "#3a2618")

    yield "intro.jpg", 1200, 1500, lambda a: (
        backdrop(1200, 1500, "#8b7654", "window") + place(a.trousers("#232327", "adjuster", 94), 590, 270, 3.0)
        + vignette(1200, 1500, .55))

    def collection(kind):
        def build(a):
            if kind == "formal-trousers":
                return (backdrop(900, 1320, "#b7a98f", "window") + place(a.trousers(hx("charcoal")), 450, 170, .92)
                        + vignette(900, 1320))
            if kind == "casual-classic-pants":
                return (backdrop(900, 1320, "#4d4a3c", "window") + place(a.trousers(hx("sand"), "chino", 108), 450, 170, .92)
                        + vignette(900, 1320))
            if kind == "classic-shirts":
                return (backdrop(900, 1320, "#39404a", "window") + place(a.shirt(hx("white")), 450, 250, 1.28)
                        + vignette(900, 1320))
            return (backdrop(900, 1320, "#cbbda4", "arch") + place(a.outfit(hx("black"), hx("stone")), 450, 160, .6)
                    + vignette(900, 1320))
        return build
    for kind in ("formal-trousers", "casual-classic-pants", "classic-shirts", "complete-outfits"):
        yield f"c-{kind}.jpg", 900, 1320, collection(kind)

    looks = [
        ("#1e1c1b", "arch", hx("black"), "#1c1c20", "dress", "pleated", 92, "#0d0b0a"),
        ("#b9a27a", "window", hx("ivory"), hx("sand"), "camp", "drawcord", 118, "#4a3425"),
        ("#9aa0a0", "arch", hx("white"), hx("navy"), "dress", "flat", 98, "#1b1512"),
        ("#a4533a", "window", hx("black"), hx("olive"), "camp", "chino", 106, "#171210"),
        ("#d8cdb8", "arch", hx("sky"), hx("brown"), "oxford", "adjuster", 94, "#2a1a10"),
    ]
    for n, (wall, scene, shirt, trouser, ss, ts, hem, shoe) in enumerate(looks, 1):
        def build(a, wall=wall, scene=scene, shirt=shirt, trouser=trouser, ss=ss, ts=ts, hem=hem, shoe=shoe):
            return (backdrop(1200, 1500, wall, scene) + place(a.outfit(shirt, trouser, ss, ts, hem, shoe), 600, 150, .7)
                    + vignette(1200, 1500, .3))
        yield f"look-{n}.jpg", 1200, 1500, build

    def campaign(a):
        body = backdrop(2000, 1300, "#4b3f2d", "window", .9)
        for x, key, style, hem, scale in ((520, "stone", "pleated", 92, .82), (1480, "brown", "adjuster", 94, .82),
                                          (1000, "black", "pleated", 92, .93)):
            body += f'<g>{place(a.trousers(hx(key) if key != "black" else "#1c1c20", style, hem), x, 1220 - 1155 * scale, scale)}</g>'
        return body + vignette(2000, 1300, .5)
    yield "campaign.jpg", 2000, 1300, campaign


def main(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page()
        for name, w, h, build in scenes():
            if only and not any(o in name for o in only):
                continue
            art = Art()
            body = build(art)
            tab.set_viewport_size({"width": w, "height": h})
            tab.set_content(page(w, h, art, body))
            tab.screenshot(path=str(OUT / name), type="jpeg", quality=80)
            print(name)
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
