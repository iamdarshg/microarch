"""Can the whole lane L-route live on In3? Measure per-lane, not full-span.

The full-span In1 band has only 2 free levels for 10 lanes, so the horizontal
cannot live on In1. In3 has 20-25 mm free verticals at every lane x, so the
candidate construction is:

  finger:  F.Cu--In1 microvia (exists) -> In1--In3 buried via -> In3 vertical
  In3 vertical at fx from 2.018 down to Y
  In3 horizontal at Y from fx to sx
  In3 vertical at sx from Y up to sy
  SoC:     In1--In3 buried via -> existing F.Cu--In1 fanout microvia

In1 is then used only for two short via stacks, never for a long run.

This measures, per lane: the free vertical interval at fx, the free vertical
interval at sx, and for each candidate Y whether the horizontal fx..sx is free.
Candidates are taken where they nest: the lane with the widest span gets the
outermost Y so narrower spans can pass inside it.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)

print("%-9s %-6s %-6s %-8s %-24s %-24s"
      % ("net", "fx", "sx", "span", "In3 vert @fx", "In3 vert @sx"))
for nm in LC.DSI_LANES:
    e = lanes[nm]
    fx, sx = e["fx"], e["sx"]
    sy = e["sy"]

    def vspan(x, y_from, y_to):
        """Contiguous free vertical on In3 from y_from upward."""
        y, start = y_from, None
        best = None
        while y <= y_to:
            if g.free_v(pcbnew.In3_Cu, x, y, y, e["code"]):
                if start is None:
                    start = y
                best = (start, y)
            else:
                if start is not None and best and best[1] - best[0] > 2000000:
                    return best
                start = None
            y += 100000
        return best

    a = vspan(fx, int(1.5 * MM), int(24.0 * MM))
    c = vspan(sx, int(1.5 * MM), int(sy + 100000))
    print("%-9s %6.2f %6.2f %8.2f %-24s %-24s" % (
        nm, fx, sx, abs(fx - sx),
        ("%.2f..%.2f" % (a[0] / MM, a[1] / MM)) if a else "-- none --",
        ("%.2f..%.2f" % (c[0] / MM, c[1] / MM)) if c else "-- none --"))

print()
print("=== per-lane: is the In3 horizontal fx..sx free at candidate Y? ===")
for nm in LC.DSI_LANES:
    e = lanes[nm]
    fx, sx = e["fx"], e["sx"]
    free = []
    y = int(4.0 * MM)
    while y <= int(24.0 * MM):
        if g.free_h(pcbnew.In3_Cu, y, fx, sx, e["code"]):
            free.append(y / MM)
        y += int(0.2 * MM)
    if free:
        # summarise as contiguous ranges
        rs, start, prev = [], free[0], free[0]
        for v in free[1:]:
            if abs(v - prev) > 0.21:
                rs.append((start, prev))
                start = v
            prev = v
        rs.append((start, prev))
        txt = "  ".join("%.1f..%.1f" % r for r in rs[:4])
    else:
        txt = "-- none --"
    print("  %-9s %s" % (nm, txt))