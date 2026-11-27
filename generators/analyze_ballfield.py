"""Derive the true ball-field topology of the RK3562 FCCSP478L from the
EasyEDA-derived land pattern, and cross-check it against the datasheet:

  D1 = E1 = 13.00 mm basic   (ball-field extent)
  e2 = 0.65 mm basic         (outer zone pitch)
  e1 = 0.50 mm basic         (inner zone pitch)
  b  = 0.30 mm nom           (ball diameter)
  478 balls

The datasheet bottom view shows an outer band of pins on a 0.65 mm grid plus a
denser inner core on a 0.50 mm grid, with the inner rows labelled 1A..1R and the
outer rows labelled A..AG.  This script proves (or disproves) that reading.
"""
import json
import re
from collections import Counter, defaultdict

pads = json.load(open(r"D:\CodeProjects\small-board\research\rk3562\fp_pads.json"))["pads"]
print(f"pads: {len(pads)}")

xs = sorted({round(p["x"], 3) for p in pads})
ys = sorted({round(p["y"], 3) for p in pads})
print(f"unique x: {len(xs)}  unique y: {len(ys)}")
print("x:", xs)
print("y:", ys)

# Split labels into the two families
fam = Counter()
for p in pads:
    n = p["name"]
    if re.match(r"^1[A-Z]{1,2}\d+$", n):
        fam["inner(1X#)"] += 1
    elif re.match(r"^[A-Z]{1,2}\d+$", n):
        fam["outer(X#)"] += 1
    else:
        fam["other"] += 1
print("label families:", fam)

# For each family, look at the distinct coordinates it uses
for family, pat in (("outer", r"^([A-Z]{1,2})(\d+)$"), ("inner", r"^1([A-Z]{1,2})(\d+)$")):
    sel = [p for p in pads if re.match(pat, p["name"]) and
           (family == "inner" or not re.match(r"^1[A-Z]", p["name"]))]
    if not sel:
        continue
    sx = sorted({round(p["x"], 3) for p in sel})
    sy = sorted({round(p["y"], 3) for p in sel})
    print(f"\n--- {family}: {len(sel)} pads ---")
    print(f"  distinct x {len(sx)}: {sx}")
    print(f"  distinct y {len(sy)}: {sy}")
    if len(sx) > 1:
        print(f"  x steps: {sorted({round(sx[i+1]-sx[i],3) for i in range(len(sx)-1)})}")
    if len(sy) > 1:
        print(f"  y steps: {sorted({round(sy[i+1]-sy[i],3) for i in range(len(sy)-1)})}")

# Check whether coordinates sit on a 0.65 grid or a 0.50 grid (or a half-offset)
def gridfit(vals):
    for pitch in (0.5, 0.65):
        for off in (0.0, pitch / 2):
            errs = [abs(((v - off) / pitch) - round((v - off) / pitch)) for v in vals]
            worst = max(errs)
            if worst < 0.02:
                return pitch, off, worst
    return None


print(f"\nx grid fit: {gridfit(xs)}")
print(f"y grid fit: {gridfit(ys)}")

# Rebuild occupancy using the two-family scheme
rows_outer = ["A","B","C","D","E","F","G","H","J","K","L","M","N","P","R","T",
              "U","V","W","Y","AA","AB","AC","AD","AE","AF","AG"]
rows_inner = ["1A","1B","1C","1D","1E","1F","1G","1H","1J","1K","1L","1M","1N","1P","1R"]

occ = defaultdict(list)
for p in pads:
    n = p["name"]
    m = re.match(r"^1([A-Z]{1,2})(\d+)$", n)
    if m:
        occ[("in", m.group(1), int(m.group(2)))].append(n)
        continue
    m = re.match(r"^([A-Z]{1,2})(\d+)$", n)
    if m:
        occ[("out", m.group(1), int(m.group(2)))].append(n)

dups = {k: v for k, v in occ.items() if len(v) > 1}
print(f"\nunique (zone,row,col) cells: {len(occ)}   duplicated cells: {len(dups)}")
print(f"sum of pads in cells: {sum(len(v) for v in occ.values())}")
if dups:
    print("examples:", list(dups.items())[:5])

cols_in = sorted({k[2] for k in occ if k[0] == "in"})
cols_out = sorted({k[2] for k in occ if k[0] == "out"})
rowsin = sorted({k[1] for k in occ if k[0] == "in"},
                key=lambda s: rows_inner.index(s) if s in rows_inner else 99)
rowsout = sorted({k[1] for k in occ if k[0] == "out"},
                 key=lambda s: rows_outer.index(s) if s in rows_outer else 99)
print(f"\ninner rows present: {rowsin}")
print(f"inner cols present: {cols_in}")
print(f"outer rows present: {rowsout}")
print(f"outer cols present: {cols_out}")
