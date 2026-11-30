"""Where does DSI leave the SoC, and where is J901? Measure the real relationship.

Every vertical run on In1 at a lane's x was blocked, and the strict in-bounds fix
turned a false "20 mm free" into "0 mm free". That points at the geometry, not the
router: if U1's ball field spans the whole corridor, no vertical can pass at all.

Prints U1's actual PAD extent (not the footprint bounding box, which includes
silk and courtyard), the DSI ball positions inside it, J901's pad row, and the
free vertical band between them on In1.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6

b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")

for ref in ("U1", "J901", "J1001"):
    for fp in b.GetFootprints():
        if fp.GetReference() != ref:
            continue
        xs, ys = [], []
        for p in fp.Pads():
            q = p.GetPosition()
            xs.append(q.x)
            ys.append(q.y)
        print("%-5s pads %-4d pad extent x %6.2f..%6.2f  y %6.2f..%6.2f  rot %.1f"
              % (ref, len(xs), min(xs) / MM, max(xs) / MM,
                 min(ys) / MM, max(ys) / MM, fp.GetOrientationDegrees()))

# DSI ball positions inside U1
print()
lanes = LC.lane_ends(b)
for nm in sorted(lanes):
    e = lanes[nm]
    print("lanes %-9s finger (%6.2f,%6.2f)  soc-via (%6.2f,%6.2f)"
          % (nm, e["fx"], e["fy"] / MM, e["sx"], e["sy"] / MM))

# free vertical band on In1 in the strip between the finger stubs and U1's top
g = LC.fill_grid(b)
print()
print("free vertical runs on In1, y 1.6..8.0, sampled every 1.0 mm in x:")
y0, y1 = int(1.6 * MM), int(8.0 * MM)
for xi in range(2, 21):
    x = int(xi * MM)
    runs, start = [], None
    y = y0
    while y <= y1:
        ok = g.free_line_v(pcbnew.In1_Cu, x, y, y)
        if ok and start is None:
            start = y
        elif not ok and start is not None:
            runs.append((start, y - 100000))
            start = None
        y += 100000
    if start is not None:
        runs.append((start, y1))
    runs = [(a, c) for a, c in runs if c - a >= 300000]
    print("  x=%2d  %s" % (xi, " ".join("%.2f..%.2f" % (a / MM, c / MM)
                                       for a, c in runs) or "-- none --"))