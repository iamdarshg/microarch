"""Is the corridor between U1 and the FPC connectors wide enough for 20 lanes?

The greedy lane router routed 1 of 20 once it saw its own copper, which means
one lane consumed the whole corridor.  That is either a router defect (greedy
shortest path takes the middle instead of the edge) or a floorplan fact (the
corridor is one lane wide).  This measures it: for a set of horizontal cuts
between the SoC and the connectors, count how many millimetres of In1 are free.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\corridor.py
"""
import math
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "generators"))
import route_short as R  # noqa: E402

MM = 1e6
LANE_W, LANE_CLR = 0.12, 0.10
STEP = 0.02


def main():
    board_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    b, pads_all, pad_rect, other_rect, segs_all, vias_all = R.load(board_path)
    lay = pcbnew.In1_Cu

    obs = []  # (x0, y0, x1, y1) on the cut layer, already grown
    for (r, onm, cu) in other_rect:
        if lay in cu:
            obs.append((r[0], r[1], r[2], r[3]))
    for onm, ss in segs_all.items():
        for (sx, sy, ex, ey, l2, hw) in ss:
            if l2 != lay:
                continue
            obs.append((min(sx, ex) - hw / 2, min(sy, ey) - hw / 2,
                        max(sx, ex) + hw / 2, max(sy, ey) + hw / 2))
    for (vx, vy, dia, vnm) in vias_all:
        obs.append((vx - dia / 2, vy - dia / 2, vx + dia / 2, vy + dia / 2))

    need = LANE_W + 2 * LANE_CLR          # one lane's full keep-out
    print(f"one lane needs {need:.2f} mm of kept-out width")
    print(f"20 lanes need {20*need:.2f} mm")
    print()
    print(" y     free spans on In1 (mm)                        total  lanes that fit")
    y = 2.0
    while y <= 40.0:
        xs = []
        x = 0.0
        while x <= 42.2:
            hit = any(x0 <= x <= x1 and y0 <= y <= y1 for (x0, y0, x1, y1) in obs)
            if not hit:
                xs.append(x)
            x += STEP
        # merge consecutive free x into spans
        spans = []
        for x in xs:
            if spans and abs(x - spans[-1][1] - STEP) < 1e-9:
                spans[-1][1] = x
            else:
                spans.append([x, x])
        spans = [(a, c) for (a, c) in spans if c - a >= need]
        total = sum(c - a for (a, c) in spans)
        fits = int(total // need)
        if total > 0:
            show = " ".join(f"{a:.1f}-{c:.1f}" for (a, c) in spans[:6])
            print(f"{y:5.1f}  {show:<44} {total:6.2f}   {fits:>3}")
        y += 1.0


if __name__ == "__main__":
    main()