"""Which layer can carry the 10-channel horizontal fan? Measure In3/In4/In6.

The channel router needs verticals on one layer and horizontals on another (a
vertical and a horizontal on the SAME layer cross). In1 carries 349 segments so
its full-span band has 2 free levels for 10 lanes. In3 is open vertically. This
measures the horizontal capability of the near-empty inner layers so the choice
is made on numbers.

For each layer: the number of distinct 0.2 mm y levels at which a horizontal is
free across the full lane x-span, and (for In4/In6) the per-lane freedom.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")

# widen the grid to every copper layer for this measurement
LC.LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.In6_Cu)
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)
x0 = min(min(e["fx"], e["sx"]) for e in lanes.values())
x1 = max(max(e["fx"], e["sx"]) for e in lanes.values())
print("full-span band measurement, x %.2f..%.2f" % (x0 / MM, x1 / MM))
for L, name in ((pcbnew.In1_Cu, "In1"), (pcbnew.In3_Cu, "In3"),
                (pcbnew.In4_Cu, "In4"), (pcbnew.In6_Cu, "In6")):
    free = []
    y = int(21.0 * MM)
    while y <= int(33.0 * MM):
        if g.free_h(L, y, x0, x1):
            free.append(y / MM)
        y += int(0.2 * MM)
    extra = ""
    if free:
        extra = " %.2f..%.2f" % (free[0], free[-1])
    print("  %-4s y 21..33 : %2d free levels%s" % (name, len(free), extra))

print()
print("wider search y 3..33, 0.25 mm pitch, per layer:")
for L, name in ((pcbnew.In3_Cu, "In3"), (pcbnew.In4_Cu, "In4"),
                (pcbnew.In6_Cu, "In6")):
    free = []
    y = int(3.0 * MM)
    while y <= int(33.0 * MM):
        if g.free_h(L, y, x0, x1):
            free.append(y / MM)
        y += int(0.25 * MM)
    # summarise contiguous groups
    groups = []
    if free:
        start = prev = free[0]
        for v in free[1:]:
            if v - prev > 0.26:
                groups.append((start, prev))
                start = v
            prev = v
        groups.append((start, prev))
    print("  %-4s %2d levels : %s" % (name, len(free),
                                      "  ".join("%.2f-%.2f" % t for t in groups[:6])
                                      or "-- none --"))