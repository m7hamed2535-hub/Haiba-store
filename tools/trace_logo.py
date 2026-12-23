"""Vectorise the supplied HAIBA mark (black shapes on white) into an SVG."""
import sys
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGBA")
bg = Image.new("RGBA", im.size, "white")
a = np.array(Image.alpha_composite(bg, im).convert("L")) < 128
H, W = a.shape
seen = np.zeros_like(a)
comps = []
for y in range(H):
    xs = np.nonzero(a[y] & ~seen[y])[0]
    for x0 in xs:
        if seen[y, x0]:
            continue
        stack, pts = [(y, x0)], []
        seen[y, x0] = True
        while stack:
            cy, cx = stack.pop()
            pts.append((cx, cy))
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < H and 0 <= nx < W and a[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(pts) > 500:
            comps.append(np.array(pts))

def hull(points):
    pts = sorted(set(map(tuple, points)))
    cross = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    def half(seq):
        h = []
        for p in seq:
            while len(h) > 1 and cross(h[-2], h[-1], p) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])

def simplify(poly, tol=2.5):
    poly = list(poly)
    changed = True
    while changed and len(poly) > 3:
        changed = False
        best, bi = tol, None
        for i in range(len(poly)):
            p, c, n = np.array(poly[i-1]), np.array(poly[i]), np.array(poly[(i+1) % len(poly)])
            d = n - p
            dist = abs(d[0]*(c-p)[1] - d[1]*(c-p)[0]) / (np.linalg.norm(d) or 1)
            if dist < best:
                best, bi = dist, i
        if bi is not None:
            poly.pop(bi); changed = True
    return poly

def outline(c):
    # corner pixels of every row's runs give exact vertices for straight-edged shapes
    mask = np.zeros((H, W), bool); mask[c[:, 1], c[:, 0]] = True
    ys = sorted(set(c[:, 1]))
    rows = {y: np.nonzero(mask[y])[0] for y in ys}
    widths = {y: rows[y][-1] - rows[y][0] for y in ys}
    # split L shapes where the width jumps
    cuts = [ys[0]] + [y for p, y in zip(ys, ys[1:]) if abs(int(widths[y]) - int(widths[p])) > 30] + [ys[-1] + 1]
    left, right = [], []
    for s, e in zip(cuts, cuts[1:]):
        for y in (s, e - 1):
            left.append((int(rows[y][0]), int(y if y == s else y + 1)))
            right.append((int(rows[y][-1]) + 1, int(y if y == s else y + 1)))
    return simplify(right + left[::-1])

polys = [outline(c) for c in comps]
allp = np.array([p for poly in polys for p in poly])
x0, y0 = allp.min(0); x1, y1 = allp.max(0)
paths = []
for poly in sorted(polys, key=lambda p: (min(y for _, y in p), min(x for x, _ in p))):
    d = "M" + " L".join(f"{x-x0} {y-y0}" for x, y in poly) + "Z"
    paths.append(d)
svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x1-x0} {y1-y0}" fill="currentColor">' + "".join(f'<path d="{d}"/>' for d in paths) + "</svg>"
open(out, "w").write(svg)
print(len(paths), "shapes", x1-x0, "x", y1-y0)
for d in paths:
    print(d)
