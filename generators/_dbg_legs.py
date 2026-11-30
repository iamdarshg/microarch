"""Which leg of the six refuses, per lane, on the In3/In4 construction?

One lane routed and nine refused, so exactly one leg is wrong. This prints each
of the six conditions separately for the first candidate Y, for every lane.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)
Y = int(21.0 * MM)

LEGS = [
    ("via fc->in3", lambda e: g.free_via(e["fx"], int(LC.STUB_TOP * MM),
                                         pcbnew.F_Cu, pcbnew.In3_Cu, e["code"])),
    ("in3 v fx->Y", lambda e: g.free_v(pcbnew.In3_Cu, e["fx"],
                                       int(LC.STUB_TOP * MM), Y, e["code"])),
    ("via in3->in4", lambda e: g.free_via(e["fx"], Y, pcbnew.In3_Cu,
                                          pcbnew.In4_Cu, e["code"])),
    ("in4 h fx->sx", lambda e: g.free_h(pcbnew.In4_Cu, Y, e["fx"], e["sx"],
                                        e["code"])),
    ("via in4->in1", lambda e: g.free_via(e["sx"], Y, pcbnew.In4_Cu,
                                          pcbnew.In1_Cu, e["code"])),
    ("in1 v Y->sy", lambda e: g.free_v(pcbnew.In1_Cu, e["sx"], Y, e["sy"],
                                       e["code"])),
]

print("Y = %.2f mm" % (Y / MM))
print("%-9s %s" % ("net", "  ".join("%-12s" % n for n, _ in LEGS)))
for nm in LC.DSI_LANES:
    e = lanes[nm]
    cells = []
    for _, fn in LEGS:
        try:
            cells.append("ok" if fn(e) else "BLOCK")
        except Exception as ex:
            cells.append("ERR:%s" % type(ex).__name__)
    print("%-9s %s" % (nm, "  ".join("%-12s" % c for c in cells)))