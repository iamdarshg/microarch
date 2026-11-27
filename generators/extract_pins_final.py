"""Definitive RK3562 pin-table extraction.

Row bands come from the table's own horizontal ruling lines, so a name cell that
wraps onto two lines stays inside its own row.  Words are assigned to a row by
their vertical centre, which is unambiguous even when consecutive rows touch.

Raises if the result is not exactly 478 unique balls, so a silent regression is
impossible.
"""
import json
import re
from collections import defaultdict

import pymupdf

RES = r"D:\CodeProjects\small-board\research\rk3562"
doc = pymupdf.open(rf"{RES}\RK3562_datasheet_LCSC.pdf")

BALL_RE = re.compile(r"^\d?[A-Z]{1,2}\d{1,2}$")
BANDS_X = [(53.9, 259.2), (259.2, 295.5), (295.5, 507.3), (507.3, 541.1)]

pairs = {}
dups = []

for pno in range(17, len(doc)):
    page = doc[pno]

    # horizontal ruling lines -> row boundaries
    ys = set()
    for d in page.get_drawings():
        r = d["rect"]
        if r.height < 2.0 and r.width > 100:
            ys.add(round(r.y0, 1))
    ys = sorted(y for y in ys if 45 < y < 806)
    if len(ys) < 3:
        continue
    bands_y = [(ys[i], ys[i + 1]) for i in range(len(ys) - 1)
               if ys[i + 1] - ys[i] > 8]

    words = [w for w in page.get_text("words") if 45 < w[1] < 806]

    def words_in(x0, x1, y0, y1):
        out = []
        for w in words:
            cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
            if x0 <= cx < x1 and y0 <= cy < y1:
                out.append(w)
        out.sort(key=lambda w: (round(w[1], 1), w[0]))
        # join with a newline whenever the line changes, for readability
        pieces, prev_y = [], None
        for w in out:
            if prev_y is not None and abs(w[1] - prev_y) > 1.5:
                pieces.append("")
            pieces.append(w[4])
            prev_y = w[1]
        return "".join(pieces)

    for (y0, y1) in bands_y:
        for name_band, ball_band in ((0, 1), (2, 3)):
            nx0, nx1 = BANDS_X[name_band]
            bx0, bx1 = BANDS_X[ball_band]
            ball = words_in(bx0, bx1, y0, y1).strip()
            if not BALL_RE.match(ball):
                continue
            name = words_in(nx0, nx1, y0, y1)
            name = name.replace("PinName", "").replace("Pin Name", "")
            name = "".join(name.split())
            if not name:
                continue
            if ball in pairs and pairs[ball] != name:
                dups.append((ball, pairs[ball], name))
            pairs[ball] = name

print(f"balls named : {len(pairs)}")
print(f"disagreements: {len(dups)}")
for d in dups[:10]:
    print("   ", d)

expected = 478
assert len(pairs) == expected, f"expected {expected} balls, got {len(pairs)}"

# sanity: names must look like signal names
bad = [b for b, n in pairs.items() if not re.match(r"^[A-Za-z0-9_/\.\+\-]+$", n)]
print(f"malformed names: {len(bad)} {bad[:8]}")
assert not bad, "malformed pin names"

# every ball label must be a plausible member of the two-zone grid
import itertools
rows_out = ["A","B","C","D","E","F","G","H","J","K","L","M","N","P","R","T",
            "U","V","W","Y","AA","AB","AC","AD","AE","AF","AG"]
rows_in = rows_out[:15]
bad_ball = []
for b in pairs:
    m = re.match(r"^1([A-Z]{1,2})(\d+)$", b)
    if m:
        if m.group(1) not in rows_in or not (1 <= int(m.group(2)) <= 15):
            bad_ball.append(b)
        continue
    m = re.match(r"^([A-Z]{1,2})(\d+)$", b)
    if not m or m.group(1) not in rows_out or not (1 <= int(m.group(2)) <= 27):
        bad_ball.append(b)
print(f"out-of-grid ball labels: {len(bad_ball)} {bad_ball[:8]}")

json.dump(sorted(pairs.items()), open(rf"{RES}\pin_pairs.json", "w"), indent=0)
print(f"\nwrote {RES}\\pin_pairs.json ({len(pairs)} entries)")

# quick content summary
from collections import Counter
cls = Counter()
for b, n in pairs.items():
    base = n
    if base.startswith("VSS") or base.startswith("AVSS"):
        cls["GND"] += 1
    elif base.startswith(("VDD", "VCC", "AVDD", "DVDD", "VDDQ", "DDRPHY")):
        cls["POWER"] += 1
    else:
        cls["SIGNAL"] += 1
print("content:", dict(cls))
