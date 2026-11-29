"""Search rotations and a wider window for a collision-free mic site."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_mic  # noqa: E402

BASE = (33.45, 2.75)
found = 0
for rot in (0.0, 90.0, 180.0, 270.0):
    for dx in (-1.2, -1.0, -0.8, -0.6, -0.4, -0.2, 0.0):
        for dy in (-0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4):
            x, y = BASE[0] + dx, BASE[1] + dy
            bp, bt, bh = check_mic.check(x, y, rot)
            if not (bp or bt or bh):
                print("OK  (%.3f, %.3f) rot %g  -> dx %+.2f dy %+.2f"
                      % (x, y, rot, dx, dy))
                found += 1
                if found >= 8:
                    sys.exit(0)
print("found %d" % found)