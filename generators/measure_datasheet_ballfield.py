"""Measure the RK3562 ball-field pitches directly from the datasheet's own
vector drawing (Fig.2-3, page 16), then compare with the EasyEDA land pattern.

This is the decisive cross-check: if the two disagree about which zone is on
0.50 mm and which on 0.65 mm, the imported footprint is unusable.
"""
import json
import math
from collections import Counter

import pymupdf

PDF = r"D:\codeporjects\small-board\research\rk3562\RK3562_datasheet_LCSC.pdf"
doc = pymupdf.open(PDF)
page = doc[15]  # page 16, Fig.2-3
print("page rect:", page.rect)

# Ball pads are drawn as small circles. Collect every closed curve whose bbox is
# roughly square and small.
cands = []
for d in page.get_drawings():
    r = d["rect"]
    w, h = r.width, r.height
    if 2.0 < w < 14.0 and 2.0 < h < 14.0 and abs(w - h) < 1.2:
        cands.append((round(r.x0, 2), round(r.y0, 2), round(w, 2), round(h, 2),
                      d.get("type"), len(d["items"])))
print(f"circle-ish candidates: {len(cands)}")
sizes = Counter((c[2], c[3]) for c in cands)
print("size histogram (top 8):", sizes.most_common(8))

# Keep the dominant size = the balls
if not sizes:
    raise SystemExit("no candidates")
main_size = sizes.most_common(1)[0][0]
balls = [c for c in cands if (c[2], c[3]) == main_size]
print(f"\nballs at size {main_size}: {len(balls)}")

centers = [(c[0] + main_size[0] / 2, c[1] + main_size[1] / 2) for c in balls]

xs = sorted({round(x, 2) for x, y in centers})
ys = sorted({round(y, 2) for x, y in centers})
print(f"distinct x: {len(xs)}  distinct y: {len(ys)}")
print("x:", xs[:20], "...")
print("y:", ys[:20], "...")

def steps(vals):
    return Counter(round(vals[i + 1] - vals[i], 2) for i in range(len(vals) - 1))

print("\nx steps:", sorted(steps(xs).items()))
print("y steps:", sorted(steps(ys).items()))

# ball diameter in drawing units
print(f"\nball drawn diameter (page units): {main_size[0]:.2f}")
print("(datasheet 1 mm should measure 2.83 pt; a 0.30 mm ball therefore ~0.85 pt)")

# Determine which pitch belongs to the periphery vs the core:
# for each center, compute its distance from the field centre.
cx = (min(xs) + max(xs)) / 2
cy = (min(ys) + max(ys)) / 2
print(f"field centre ~ ({cx:.2f}, {cy:.2f})")

# nearest-neighbour per ball, split by radial distance from centre (Chebyshev)
nn = []
for i, (x, y) in enumerate(centers):
    best = 1e9
    for j, (x2, y2) in enumerate(centers):
        if i == j:
            continue
        dd = math.hypot(x - x2, y - y2)
        if dd < best:
            best = dd
    cheb = max(abs(x - cx), abs(y - cy))
    nn.append((round(best, 3), round(cheb, 2)))

near = [n for n, cheb in nn if cheb > 0.55 * max(max(xs) - min(xs), max(ys) - min(ys)) / 2]
far = [n for n, cheb in nn if cheb <= 0.55 * max(max(xs) - min(xs), max(ys) - min(ys)) / 2]
print(f"\nperipheral balls: {len(near)}  nn-pitch histogram: {Counter(near).most_common(4)}")
print(f"core balls      : {len(far)}  nn-pitch histogram: {Counter(far).most_common(4)}")
