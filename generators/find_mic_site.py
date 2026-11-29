"""Search small offsets around a site for one that clears all three classes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_mic  # noqa: E402

BASE = (33.45, 2.75)
CAND = []
for dx in (-0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.0, 0.1, 0.2):
    for dy in (-0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3):
        CAND.append((BASE[0] + dx, BASE[1] + dy))

for (x, y) in CAND:
    bp, bt, bh = check_mic.check(x, y, 0.0)
    if not (bp or bt or bh):
        print("OK  (%.3f, %.3f) rot 0  -> dx %+.2f dy %+.2f"
              % (x, y, x - BASE[0], y - BASE[1]))