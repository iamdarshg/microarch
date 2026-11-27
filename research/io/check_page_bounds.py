"""Geometry-only check on an emitted .kicad_sch: every placed item and every
piece of text must sit inside the A2 usable area (20..570 x 20..400 mm), and no
two text baselines may collide.

Run with the normal python; it parses the file, it does not need KiCad.
"""
import re
import sys

PATH = r"D:\CodeProjects\small-board\kicad\small-board\12_gpio.kicad_sch"
X0, Y0, X1, Y1 = 20.0, 20.0, 570.0, 400.0

src = open(PATH, encoding="utf-8").read()

# (text, x, y, size) for every (text ... (at x y rot) ...) element
texts = []
for m in re.finditer(
    r'\(text "((?:[^"\\]|\\.)*)"\s*\n?\s*\(exclude_from_sim.*?\(at ([\d.+-]+) ([\d.+-]+) ([\d.+-]+)\)'
    r'(.*?)\(effects.*?\(font\s*\(size ([\d.]+) ([\d.]+)\)',
    src, re.S):
    texts.append((m.group(1), float(m.group(2)), float(m.group(3)),
                  m.group(4), float(m.group(6)), m.group(7)))

# symbol placements
syms = [(m.group(1), float(m.group(2)), float(m.group(3)))
        for m in re.finditer(r'\(symbol\s*\n?\s*\(lib_id "([^"]+)"\)\s*\n?\s*\(at ([\d.+-]+) ([\d.+-]+)', src)]

bad = []
for t, x, y, rot, size, rest in texts:
    # rough advance: 0.62 * size per char for the sheet's mono-ish font
    w = 0.62 * size * len(t)
    h = size
    if rot in ("90", "270"):
        w, h = h, w
    if x < X0 or y < Y0 or x + w > X1 or y + h > Y1:
        bad.append((t[:60], x, y, round(x + w, 1), round(y + h, 1)))
for lib, x, y in syms:
    if not (X0 <= x <= X1 and Y0 <= y <= Y1):
        bad.append(("SYMBOL " + lib, x, y, x, y))

# text-on-text: same baseline row (y within 0.6*size) and x ranges overlapping
coll = []
for i in range(len(texts)):
    for j in range(i + 1, len(texts)):
        t1, x1, y1, r1, s1, _ = texts[i]
        t2, x2, y2, r2, s2, _ = texts[j]
        if r1 != r2:
            continue
        if abs(y1 - y2) > 0.6 * max(s1, s2):
            continue
        w1 = 0.62 * s1 * len(t1)
        w2 = 0.62 * s2 * len(t2)
        if x1 < x2 + w2 and x2 < x1 + w1:
            coll.append((t1[:40], x1, y1, t2[:40], x2, y2))

# text-over-symbol: a note running into a part body. The box has to match the
# real body, otherwise a power symbol's 2 mm glyph gets an 8 mm phantom box and
# every nearby note looks like a collision.
HALF = {"RK3562": (22.0, 6.0),        # big multi-unit box, plus its ref/value band
        "TS-1187A": (5.5, 3.0),
        "pz127_1x04": (4.0, 4.0),
        "TestPoint": (1.0, 1.5),
        "power": (1.5, 1.5),
        "Device": (1.5, 3.0)}
COLL_SYM = []
for lib, sx, sy in syms:
    key = next((k for k in HALF if k in lib), "Device")
    hx, hy = HALF[key]
    bx0, bx1 = sx - hx, sx + hx
    # bodies hang downward but the ref/value text sits above the origin
    by0, by1 = sy - hy, sy + hy
    for t, tx, ty, rot, size, _ in texts:
        w = 0.62 * size * len(t)
        if tx < bx1 and tx + w > bx0 and by0 < ty < by1:
            COLL_SYM.append((t[:50], tx, ty, lib, (round(bx0, 1), round(by0, 1),
                                                    round(bx1, 1), round(by1, 1))))

print("texts: %d   symbols: %d" % (len(texts), len(syms)))
print("out of A2 usable area: %d" % len(bad))
for b in bad:
    print("  OUT %r at (%s,%s) -> (%s,%s)" % b)
print("same-row text collisions: %d" % len(coll))
for c in coll:
    print("  COLL %r @(%s,%s)  vs  %r @(%s,%s)" % c)
print("text-over-symbol collisions: %d" % len(COLL_SYM))
for c in COLL_SYM:
    print("  OVER %r at (%s,%s) inside %s box %s" % c)

xs = [t[1] for t in texts] + [s[1] for s in syms]
ys = [t[2] for t in texts] + [s[2] for s in syms]
print("extent x %.2f..%.2f   y %.2f..%.2f" % (min(xs), max(xs), min(ys), max(ys)))
sys.exit(1 if (bad or coll or COLL_SYM) else 0)