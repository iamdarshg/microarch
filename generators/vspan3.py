"""Measure vertical free spans on candidate layers at given x positions.

Written for one question: if every lane descends at its own SoC via x (which
removes the landing jog, and every remaining lane failure was a jog collision
either with another jog or with a horizontal), then lanes sharing an x must
descend on different layers. That needs a THIRD vertical layer for the up-legs,
because the up-leg x band (6.70..14.20) overlaps the down-leg x band
(5.47..7.47).

Prints, per (layer, x), the longest free run in y and how many runs of at least
1.0 mm exist -- the count matters because a detour needs one.

Usage:
  python -X utf8 generators/vspan3.py <board> [--layers In3,In4,In6,B] [--y0 1.5] [--y1 26]
"""
import sys

import pcbnew

import lane_channel as LC

MM = 1e6


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    board = pcbnew.LoadBoard(argv[0])
    names = ["In3", "In4", "In6", "B"]
    if "--layers" in argv:
        names = argv[argv.index("--layers") + 1].split(",")
    y0, y1 = 1.5, 26.0
    if "--y0" in argv:
        y0 = float(argv[argv.index("--y0") + 1])
    if "--y1" in argv:
        y1 = float(argv[argv.index("--y1") + 1])

    lanes = LC.lane_ends(board)
    g = LC.fill_grid(board)
    xs = sorted(set(round(v["fx"] / MM, 2) for v in lanes.values())
                | set(round(v["sx"] / MM, 2) for v in lanes.values()))
    print("probing %d x positions, y %.2f..%.2f" % (len(xs), y0, y1))
    for ln in names:
        L = getattr(pcbnew, ln + "_Cu")
        if L not in g.layers:
            print("  %-4s NOT in grid" % ln)
            continue
        print("  layer %s" % ln)
        r = LC.VW // 2 + LC.CLR
        for x in xs:
            xi = int(round(x * MM))
            runs = []
            cur = None
            y = int(y0 * MM)
            ytop = int(y1 * MM)
            step = int(0.1e6)
            while y <= ytop:
                ok = g.free(L, xi - r, y - r, xi + r, y + r, 0)
                if ok and cur is None:
                    cur = y
                elif not ok and cur is not None:
                    runs.append((cur, y - step))
                    cur = None
                y += step
            if cur is not None:
                runs.append((cur, ytop))
            long_runs = [(a, b) for a, b in runs
                         if (b - a) / MM >= 1.0]
            best = max(((b - a) for a, b in runs), default=0) / MM
            print("    x %5.2f  best %5.2f mm  runs>=1.0: %d %s" % (
                x, best, len(long_runs),
                " ".join("%.1f-%.1f" % (a / MM, b / MM)
                         for a, b in long_runs[:4])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))