"""Re-extract the RK3562 pin table robustly, fixing the 18 balls the first pass
missed because their name cell text is taller than the ruling-line row band.

Method: for each ball label found in a ball-number column, take the name column's
text block with the greatest vertical overlap with that label.  Text blocks are
built by grouping words in the name column into lines and then merging adjacent
lines that are closer than 1.6 line-heights (they are wrapped continuations of
one cell).
"""
import json
import re
from collections import defaultdict

import pymupdf

RES = r"D:\CodeProjects\small-board\research\rk3562"
doc = pymupdf.open(rf"{RES}\RK3562_datasheet_LCSC.pdf")

BALL_RE = re.compile(r"^\d?[A-Z]{1,2}\d{1,2}$")

# column x-bands (from the ruling lines: 53.9 | 259.2 | 295.5 | 507.3 | 541.1)
BANDS = [(53.9, 259.2), (259.2, 295.5), (295.5, 507.3), (507.3, 541.1)]

pairs = {}
conflicts = defaultdict(set)

for pno in range(17, len(doc)):
    page = doc[pno]
    words = [w for w in page.get_text("words") if 50 < w[1] < 806]
    if not words:
        continue

    # split words into the 4 columns
    cols = [[] for _ in BANDS]
    for w in words:
        cx = (w[0] + w[2]) / 2
        for i, (x0, x1) in enumerate(BANDS):
            if x0 <= cx < x1:
                cols[i].append(w)
                break

    def blocks(ws):
        """Group words into wrapped cell blocks: sort by y, then merge lines
        whose vertical gap is small."""
        lines = []
        for w in sorted(ws, key=lambda w: (round(w[1], 1), w[0])):
            if lines and abs(lines[-1]["y1"] - w[1]) < 3.0:
                lines[-1]["words"].append(w)
                lines[-1]["y1"] = max(lines[-1]["y1"], w[3])
            else:
                lines.append({"y0": w[1], "y1": w[3], "words": [w]})
        for L in lines:
            L["words"].sort(key=lambda w: w[0])
        merged = []
        for L in lines:
            if merged and L["y0"] - merged[-1]["y1"] < 1.2:
                merged[-1]["words"].extend(L["words"])
                merged[-1]["y1"] = L["y1"]
            else:
                merged.append({"y0": L["y0"], "y1": L["y1"],
                               "words": list(L["words"])})
        out = []
        for M in merged:
            M["words"].sort(key=lambda w: (round(w[1], 1), w[0]))
            txt = []
            prev_y = None
            for w in M["words"]:
                if prev_y is not None and abs(w[1] - prev_y) > 1.5:
                    txt.append("\n")
                txt.append(w[4])
                prev_y = w[1]
            out.append({"y0": M["y0"], "y1": M["y1"], "text": "".join(txt)})
        return out

    for name_col, ball_col in ((0, 1), (2, 3)):
        name_blocks = blocks(cols[name_col])
        ball_tokens = [w for w in cols[ball_col] if BALL_RE.match(w[4])]
        for bt in ball_tokens:
            ball = bt[4]
            by0, by1 = bt[1], bt[3]
            best, best_ov = None, -1.0
            for nb in name_blocks:
                ov = min(by1, nb["y1"]) - max(by0, nb["y0"])
                if ov > best_ov:
                    best_ov, best = ov, nb
            if best is None:
                continue
            txt = " ".join(best["text"].replace("\n", "").split())
            txt = txt.replace("Pin Name", "").strip()
            if not txt:
                continue
            # pin names occasionally contain spaces from column padding
            txt = txt.replace(" ", "")
            if ball in pairs and pairs[ball] != txt:
                conflicts[ball].add(pairs[ball])
                conflicts[ball].add(txt)
            else:
                pairs[ball] = txt

print(f"balls named: {len(pairs)}")
print(f"conflicts  : {len(conflicts)}")
for b, v in list(conflicts.items())[:10]:
    print("  ", b, v)

targets = {"B20","B21","E2","E25","R3","R26","AF13","AF14","AF15",
           "1D4","1D6","1D7","1H5","1H6","1L8","1L9","1R2","1R15"}
print("\npreviously-unnamed balls now resolved:")
for t in sorted(targets):
    print(f"  {t:<6} -> {pairs.get(t, '*** STILL MISSING ***')}")

json.dump(sorted(pairs.items()), open(rf"{RES}\pin_pairs.json", "w"), indent=0)
print(f"\nwrote {RES}\\pin_pairs.json  ({len(pairs)} entries)")

