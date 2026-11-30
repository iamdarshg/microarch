"""Measure the two bands the corrected construction needs.

Facts established by _dbg_layers.py:
  In3 has 20-25 mm free VERTICALS at every lane x (In1 is the blocked layer).
  U1 pad extent x 0.97..13.97 y 7.47..20.47; lane SoC vias sit at y 19.97/20.47,
  i.e. on the ball field's bottom edge.

So the corrected construction is:
  stub -> (stacked vias) -> In3 vertical past U1 -> In1 horizontal in the open
  band BELOW the ball field -> In1 vertical up to the existing SoC via.

This measures (a) which y band below y=20.47 is free on In1 across x 5..15, and
(b) whether an In1 vertical at each sx from that band up to the SoC via is free.
Only In1/In3 are in the grid, so no other layer is queried.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)

print("=== In1 horizontal: full x 5.0..15.0 free at y? ===")
for yi in range(200, 300, 2):        # 20.0 .. 30.0 mm
    y = int(yi * 100000)
    ok = g.free_line_h(pcbnew.In1_Cu, y, int(5.0 * MM), int(15.0 * MM))
    if ok:
        print("   y=%.1f  FREE" % (yi / 10.0))
print()

print("=== In1 vertical at each sx from a low y up to its SoC via y ===")
for nm in sorted(lanes):
    e = lanes[nm]
    sx = int(e["sx"] * MM)
    sy = e["sy"]
    best = None
    for yi in range(200, 300, 5):
        y = int(yi * 100000)
        if y >= sy:
            break
        if g.free_line_v(pcbnew.In1_Cu, sx, y, sy):
            best = y
            break
    print("   %-9s sx %5.2f sy %6.2f  In1 vertical free from %s"
          % (nm, e["sx"], sy / MM,
             ("y=%.2f" % (best / MM)) if best else "-- NONE --"))
print()

print("=== combined: for each y band, how many lanes can finish here ===")
for yi in range(205, 276, 5):
    y = int(yi * 100000)
    h_ok = g.free_line_h(pcbnew.In1_Cu, y, int(5.0 * MM), int(15.0 * MM))
    if not h_ok:
        continue
    n = 0
    for nm, e in lanes.items():
        sx = int(e["sx"] * MM)
        if y < e["sy"] and g.free_line_v(pcbnew.In1_Cu, sx, y, e["sy"]):
            n += 1
    print("   y=%.1f  h-free, %d/10 lanes can reach their SoC via on In1"
          % (yi / 10.0, n))