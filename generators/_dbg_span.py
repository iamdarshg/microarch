"""Measure the free VERTICAL interval on In1 at each lane's two x positions.

Every horizontal in the channel router was free and every vertical blocked, which
means the assumed Y band lies inside the SoC's own ball field. This measures the
real free interval instead of assuming one.

Prints, per x, the maximal contiguous y range free for a 0.12 mm track with
0.09 mm clearance on In1, and where the SoC ball field actually starts.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6


def free_span(g, L, x, y_from, y_to, step=100000):
    """Largest contiguous free y run at x between y_from and y_to."""
    runs, start, best = [], None, (0, 0)
    y = y_from
    while y <= y_to:
        ok = g.free_line_v(L, x, y, y)
        if ok and start is None:
            start = y
        elif not ok and start is not None:
            runs.append((start, y - step))
            if (y - step) - start > best[1] - best[0]:
                best = (start, y - step)
            start = None
        y += step
    if start is not None:
        runs.append((start, y_to))
        if y_to - start > best[1] - best[0]:
            best = (start, y_to)
    return best, runs


b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
lanes = LC.lane_ends(b)
g = LC.fill_grid(b)

# where is the SoC and its ball field, really
for fp in b.GetFootprints():
    if fp.GetReference() in ("U1", "J901"):
        bb = fp.GetBoundingBox()
        print("%s box %.2f..%.2f x %.2f..%.2f" % (
            fp.GetReference(), bb.GetLeft() / MM, bb.GetRight() / MM,
            bb.GetTop() / MM, bb.GetBottom() / MM))
print()

print("%-9s %-7s %-16s %-16s" % ("net", "x", "finger side", "SoC side"))
for nm in sorted(lanes):
    e = lanes[nm]
    for tag, x in (("fx", int(e["fx"] * MM)), ("sx", int(e["sx"] * MM))):
        best, runs = free_span(g, pcbnew.In1_Cu, x, int(1.0 * MM), int(21.0 * MM))
        e.setdefault("span", {})[tag] = best
        print("%-9s %-7.2f %-16s %-16s" % (
            nm + " " + tag, x / MM,
            "%.2f..%.2f (%.2f mm)" % (best[0] / MM, best[1] / MM,
                                      (best[1] - best[0]) / MM),
            "runs %d" % len(runs)))
    print()