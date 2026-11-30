"""Which inner layers can carry a lane vertical past U1, and where?

Measured facts that force the question:
  U1 pad extent  x 0.97..13.97  y 7.47..20.47
  J901 pad row   y 1.02..3.70
  lane finger x  6.70..14.20     lane SoC via y 19.97..20.47
So every lane x lies INSIDE U1's x extent, and a vertical from the finger (y~2)
to the SoC via (y~20) either crosses the ball field or goes around it. The
segment census says In3/In4/In6 are nearly empty (18/2/5 segments vs In1's 349),
so this measures them instead of assuming.

For each layer prints, per lane x, the free vertical run from y=1.6 to y=27 that
is actually contiguous, and the free horizontal band below U1 at sample y.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
LANE_X = [13.70, 14.20, 6.70, 7.20, 7.70, 8.20, 11.70, 12.20, 12.70, 13.20]

b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
print("grid %d x %d, layers %s" % (g.w, g.h, sorted(g.layers)))
print()


def runs_at(x, L, y0, y1, step=100000, minlen=400000):
    out, start = [], None
    y = y0
    while y <= y1:
        ok = g.free_line_v(L, x, y, y)
        if ok and start is None:
            start = y
        elif not ok and start is not None:
            if y - step - start >= minlen:
                out.append((start, y - step))
            start = None
        y += step
    if start is not None and y1 - start >= minlen:
        out.append((start, y1))
    return out


for L, name in ((pcbnew.In3_Cu, "In3"), (pcbnew.In4_Cu, "In4"),
                (pcbnew.In6_Cu, "In6"), (pcbnew.In1_Cu, "In1")):
    print("=== %s vertical runs y 1.6..27.0 ===" % name)
    for x in LANE_X:
        r = runs_at(int(x * MM), L, int(1.6 * MM), int(27.0 * MM))
        print("  x=%5.2f  %s" % (x, "  ".join("%.2f..%.2f[%.1f]"
                                              % (a / MM, c / MM, (c - a) / MM)
                                              for a, c in r) or "-- none --"))
    print()


def hruns_at(y, L, x0, x1, step=100000, minlen=1000000):
    out, start = [], None
    x = x0
    while x <= x1:
        ok = g.free_line_h(L, y, x, x)
        if ok and start is None:
            start = x
        elif not ok and start is not None:
            if x - step - start >= minlen:
                out.append((start, x - step))
            start = None
        x += step
    if start is not None and x1 - start >= minlen:
        out.append((start, x1))
    return out


print("=== horizontal free bands spanning x 5.0..15.0 (all 10 lanes), by layer ===")
for L, name in ((pcbnew.In3_Cu, "In3"), (pcbnew.In4_Cu, "In4"),
                (pcbnew.In6_Cu, "In6"), (pcbnew.In1_Cu, "In1")):
    good = []
    for yi in range(40, 290, 2):   # 4.0 .. 29.0 mm in 0.2 steps
        y = int(yi * 100000)
        r = hruns_at(y, L, int(5.0 * MM), int(15.0 * MM))
        if any(a <= int(5.2 * MM) and c >= int(14.8 * MM) for a, c in r):
            good.append(yi / 10.0)
    print("  %-4s y where 5.0..15.0 is fully free: %s"
          % (name, ("%.1f..%.1f (%d samples)" % (min(good), max(good), len(good)))
             if good else "-- none --"))