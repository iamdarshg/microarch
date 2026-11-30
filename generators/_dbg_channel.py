"""Why does each lane's channel route fail? Report per-condition, per-lane.

feasible() returns a bare count, which hides which of the six checks refused.
This prints all six verdicts for every lane so the blocker is named.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
lanes = LC.lane_ends(b)
g = LC.fill_grid(b)
chosen = LC.assign(lanes)

print("%-9s %-7s %s" % ("net", "Y", "stubVia  v(fx,fy)->(fx,Y)  via(fx,Y)  h(fx..sx @Y)  via(sx,Y)  v(sx,Y)->(sx,sy)"))
for nm in sorted(lanes):
    e = lanes[nm]
    fx, sx = e["fx"], e["sx"]
    fy = int(round(LC.STUB_TOP * 1e6))
    Y = chosen.get(nm)

    # free the lane's own endpoints: an existing same-net via/pad sits there
    g.clear_block(pcbnew.In1_Cu, int(fx * 1e6) - 250000, fy - 250000,
                  int(fx * 1e6) + 250000, fy + 250000)
    g.clear_block(pcbnew.In1_Cu, int(sx * 1e6) - 250000, e["sy"] - 250000,
                  int(sx * 1e6) + 250000, e["sy"] + 250000)

    if Y is None:
        print("%-9s   --    no level free (more overlapping spans than levels)" % nm)
        continue
    c = []
    c.append(g.free_via(fx, fy, (pcbnew.F_Cu, pcbnew.In1_Cu)))
    c.append(g.free_line_v(pcbnew.In1_Cu, fx, fy, Y))
    c.append(g.free_via(fx, Y, (pcbnew.In1_Cu, pcbnew.In3_Cu)))
    c.append(g.free_line_h(pcbnew.In3_Cu, Y, fx, sx))
    c.append(g.free_via(sx, Y, (pcbnew.In1_Cu, pcbnew.In3_Cu)))
    c.append(g.free_line_v(pcbnew.In1_Cu, sx, Y, e["sy"]))
    print("%-9s %6.2f  %s" % (nm, Y / 1e6,
                              "  ".join("%-4s" % ("ok" if x else "BLOCK") for x in c)))