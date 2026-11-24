"""Verify the EasyEDA-derived RK3562 land pattern against the datasheet grid.

Datasheet (Rev 1.2, Fig.2-3 / Fig.2-5):
  478 balls, 27x27 grid, body 13.90 mm, D1=E1=13.00 mm basic (ball-field
  extent), outer zone pitch e2=0.65 mm, inner zone pitch e1=0.50 mm,
  ball diameter b=0.30 mm nom.
Reference designator scheme: rows A..AG (27), columns 1..27, with ball
names either bare (A20), 1-prefixed (1A1) or two-letter (AA25).
"""
import re
import sys
from collections import Counter, defaultdict

FP = r"D:\codeporjects\small-board\kicad\parts\RK3562.pretty\BGA-478_L13.9-W13.9_RK3562.kicad_mod"

text = open(FP, encoding="utf-8").read()

# Pads may be written as (pad "A1" smd circle (at x y) ...) with arbitrary
# attribute order; parse generically per pad block.
pad_blocks = re.split(r"\(pad ", text)[1:]
pads = []
for blk in pad_blocks:
    # names are written unquoted by easyeda2kicad: (pad A1 smd circle (at ...
    m = re.match(r'"?([^"\s()]+)"?\s+(\w+)\s+(\w+)', blk)
    if not m:
        continue
    name, ptype, shape = m.group(1), m.group(2), m.group(3)
    at = re.search(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)", blk)
    size = re.search(r"\(size\s+(-?[\d.]+)\s+(-?[\d.]+)", blk)
    layers = re.search(r"\(layers\s+([^)]*)\)", blk)
    pads.append(
        dict(
            name=name,
            type=ptype,
            shape=shape,
            x=float(at.group(1)) if at else None,
            y=float(at.group(2)) if at else None,
            w=float(size.group(1)) if size else None,
            h=float(size.group(2)) if size else None,
            layers=layers.group(1).strip() if layers else "",
        )
    )

print(f"pads parsed          : {len(pads)}")
print(f"pad types            : {Counter(p['type'] for p in pads)}")
print(f"pad shapes           : {Counter(p['shape'] for p in pads)}")
print(f"pad sizes            : {Counter((p['w'], p['h']) for p in pads).most_common(5)}")
print(f"pad layers           : {Counter(p['layers'] for p in pads).most_common(3)}")

xs = sorted({round(p["x"], 4) for p in pads})
ys = sorted({round(p["y"], 4) for p in pads})
print(f"\ndistinct x positions : {len(xs)}")
print(f"distinct y positions : {len(ys)}")
if xs:
    print(f"x range              : {xs[0]} .. {xs[-1]}  (span {xs[-1]-xs[0]:.3f})")
    print(f"y range              : {ys[0]} .. {ys[-1]}  (span {ys[-1]-ys[0]:.3f})")

dx = sorted({round(xs[i + 1] - xs[i], 4) for i in range(len(xs) - 1)})
dy = sorted({round(ys[i + 1] - ys[i], 4) for i in range(len(ys) - 1)})
print(f"x pitch set          : {dx}")
print(f"y pitch set          : {dy}")

# row/column naming
row_letters = []
col_numbers = []
bad = []
for p in pads:
    m = re.match(r"^(\d?)([A-Z]{1,2})(\d{1,2})$", p["name"])
    if not m:
        bad.append(p["name"])
    else:
        row_letters.append(m.group(2))
        col_numbers.append(int(m.group(3)))
print(f"\nunparseable names    : {bad[:20]} ({len(bad)})")
print(f"row labels           : {sorted(set(row_letters), key=lambda s: (len(s), s))}")
print(f"col labels           : {sorted(set(col_numbers))}")

# Numeric row index for each letter label (KiCad y grows downward on screen but
# in the file y increases upward for footprints; treat order only).
LETTERS = ["A","B","C","D","E","F","G","H","J","K","L","M","N","P","R","T",
           "U","V","W","Y","AA","AB","AC","AD","AE","AF","AG"]
idx = {l: i for i, l in enumerate(LETTERS)}

# grid occupancy
grid = defaultdict(list)
for p in pads:
    m = re.match(r"^(\d?)([A-Z]{1,2})(\d{1,2})$", p["name"])
    if not m:
        continue
    grid[(idx[m.group(2)], int(m.group(3)))].append(p["name"])

print(f"\ngrid cells occupied  : {len(grid)} of 27*27=729")

# Print occupancy map to eyeball the depopulated core
print("\noccupancy map (rows A..AG, cols 1..27), '#'=ball '.'=none:")
hdr = "     " + "".join(str(c % 10) for c in range(1, 28))
print(hdr)
for li, letter in enumerate(LETTERS):
    line = f"{letter:>4} "
    for c in range(1, 28):
        line += "#" if (li, c) in grid else "."
    print(line)

json_out = {
    "pads": pads,
}
import json
with open(r"D:\codeporjects\small-board\research\rk3562\fp_pads.json", "w") as fh:
    json.dump(json_out, fh, indent=0)
print("\nwrote research/rk3562/fp_pads.json")
