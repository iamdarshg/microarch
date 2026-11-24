"""Geometric sanity of the RK3562 land pattern: duplicate pads, nearest-neighbour
distances, and the effective annular/gap budget at the two pitches.

Datasheet b = 0.30 mm nom; the EasyEDA pattern uses 0.24 mm pads. This script
reports what the gap actually is so we can decide whether to widen the pad for
manufacturability without breaking the 0.5 mm pitch.
"""
import json
import math
from collections import Counter

pads = json.load(open(r"D:\codeporjects\small-board\research\rk3562\fp_pads.json"))["pads"]
print(f"pads: {len(pads)}")

# 1. duplicate coordinate check
byname = {}
bycoord = {}
for p in pads:
    byname.setdefault(p["name"], []).append(p)
    bycoord.setdefault((round(p["x"], 3), round(p["y"], 3)), []).append(p["name"])
dupn = {k: v for k, v in byname.items() if len(v) > 1}
dupc = {k: v for k, v in bycoord.items() if len(v) > 1}
print(f"duplicate names  : {len(dupn)}")
print(f"duplicate coords : {len(dupc)}")
if dupc:
    for k, v in list(dupc.items())[:10]:
        print("   ", k, v)

# 2. nearest-neighbour distance distribution
pts = [(p["name"], p["x"], p["y"]) for p in pads]
nn = []
for i, (n, x, y) in enumerate(pts):
    best = 1e9
    for j, (n2, x2, y2) in enumerate(pts):
        if i == j:
            continue
        d = math.hypot(x - x2, y - y2)
        if d < best:
            best = d
    nn.append((round(best, 4), n))

hist = Counter(round(d, 3) for d, _ in nn)
print("\nnearest-neighbour distance histogram:")
for d in sorted(hist):
    print(f"  {d:>6} mm : {hist[d]:>3} pads")

worst = sorted(nn)[:10]
print("\nclosest pairs (pad, nn-dist):")
for d, n in worst:
    print(f"  {n:<6} {d}")

# 3. what pad size keeps a sane gap?
for size in (0.24, 0.25, 0.26, 0.27, 0.28, 0.30):
    print(f"pad {size:.2f} mm -> gap at 0.50 pitch: {0.50-size:.3f} mm, "
          f"at 0.65 pitch: {0.65-size:.3f} mm")

# 4. bounding box
xs = [p["x"] for p in pads]
ys = [p["y"] for p in pads]
print(f"\nbbox x {min(xs):.3f}..{max(xs):.3f} span {max(xs)-min(xs):.3f}")
print(f"bbox y {min(ys):.3f}..{max(ys):.3f} span {max(ys)-min(ys):.3f}")

# 5. verify the pin-1 corner ball is absent (datasheet DETAIL B shows corner empty)
corner = [p["name"] for p in pads if p["x"] < -6.4 and p["y"] > 6.4]
print(f"\npads at top-left corner (x<-6.4, y>6.4): {corner}")

# 6. do the two grids interleave without collision? list pads within 0.45 mm of
#    a pad from the other family
fam = {}
for p in pads:
    fam[p["name"]] = "inner" if p["name"][0] == "1" and p["name"][1].isalpha() else "outer"
cross = []
for i, (n, x, y) in enumerate(pts):
    for j in range(i + 1, len(pts)):
        n2, x2, y2 = pts[j]
        if fam[n] != fam[n2]:
            d = math.hypot(x - x2, y - y2)
            if d < 0.45:
                cross.append((round(d, 3), n, n2))
print(f"\ncross-family pairs closer than 0.45 mm: {len(cross)}")
for c in sorted(cross)[:10]:
    print("   ", c)
