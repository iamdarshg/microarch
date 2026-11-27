"""Print the RK3562 ball field as two zones (outer 27x27 @ 0.50, inner 15-col grid
@ 0.65) and reconcile the land pattern against the datasheet's own geometry.

Decisive arithmetic: datasheet gives D1 = E1 = 13.00 mm BASIC as the ball-field
extent, and the drawing shows 27 columns.  26 gaps x 0.50 mm = 13.00 mm exactly,
so the 27-wide field is the 0.50 mm one; the coarser 0.65 mm grid is the inner
core (18 rows x 15 cols -> 11.05 x 9.10 mm, which fits inside).
"""
import json
import re
from collections import defaultdict

pads = json.load(open(r"D:\CodeProjects\small-board\research\rk3562\fp_pads.json"))["pads"]

OUT_ROWS = ["A","B","C","D","E","F","G","H","J","K","L","M","N","P","R","T",
            "U","V","W","Y","AA","AB","AC","AD","AE","AF","AG"]
IN_ROWS = ["A","B","C","D","E","F","G","H","J","K","L","M","N","P","R"]
assert len(OUT_ROWS) == 27 and len(IN_ROWS) == 15

outer = defaultdict(list)
inner = defaultdict(list)
for p in pads:
    n = p["name"]
    m = re.match(r"^1([A-Z]{1,2})(\d+)$", n)
    if m:
        inner[(m.group(1), int(m.group(2)))].append(n)
        continue
    m = re.match(r"^([A-Z]{1,2})(\d+)$", n)
    if m:
        outer[(m.group(1), int(m.group(2)))].append(n)

print("OUTER zone (0.50 mm pitch, 27 cols x 27 rows):")
print("      " + "".join(f"{c%10}" for c in range(1, 28)))
for r in OUT_ROWS:
    line = f"{r:>4}  "
    for c in range(1, 28):
        line += "#" if (r, c) in outer else "."
    print(line)
print(f"  -> {sum(len(v) for v in outer.values())} balls")
print(f"  x span 26*0.50 = {26*0.5:.2f} mm   y span 26*0.50 = {26*0.5:.2f} mm")

# inner rows extend beyond 15 letters: collect whatever is present
in_rows_present = sorted({k[0] for k in inner},
                         key=lambda s: (OUT_ROWS.index(s) if s in OUT_ROWS else 99))
in_cols = sorted({k[1] for k in inner})
print(f"\nINNER zone (0.65 mm pitch) rows present: {in_rows_present} ({len(in_rows_present)})")
print(f"                            cols present: {in_cols} ({len(in_cols)})")
print("      " + "".join(str(c % 10) for c in in_cols))
for r in in_rows_present:
    line = f"1{r:<3} "
    for c in in_cols:
        line += "#" if (r, c) in inner else "."
    print(line)
print(f"  -> {sum(len(v) for v in inner.values())} balls")

n_in = len(in_rows_present)
n_ic = len(in_cols)
print(f"  x span ({n_ic}-1)*0.65 = {(n_ic-1)*0.65:.2f} mm   "
      f"y span ({n_in}-1)*0.65 = {(n_in-1)*0.65:.2f} mm")

print(f"\ntotal balls: {len(pads)}  (datasheet: 478)")
print(f"outer {sum(len(v) for v in outer.values())} + inner {sum(len(v) for v in inner.values())}")

# 13.00 mm extent check both ways
print("\nEXTENT CHECK against D1=E1=13.00 BASIC:")
print(f"  27 cols @ 0.50 -> {26*0.5:.2f} mm  {'MATCH' if abs(26*0.5-13.0)<1e-9 else 'NO'}")
print(f"  27 cols @ 0.65 -> {26*0.65:.2f} mm  {'MATCH' if abs(26*0.65-13.0)<1e-9 else 'NO'}")
print(f"  {n_ic} cols @ 0.50 -> {(n_ic-1)*0.5:.2f} mm")
print(f"  {n_ic} cols @ 0.65 -> {(n_ic-1)*0.65:.2f} mm")
