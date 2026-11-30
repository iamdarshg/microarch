"""Which layer blocks the In4->In1 via at (sx, Y), and what object is there?

The leg report says `via in4->in1` BLOCKs for 8 of 10 lanes at Y=21.00 while In1's
own free span at those sx values includes 21.0. So either another layer in the
via's span is occupied, or the block is a same-net artefact. This names the layer
and the net code found, instead of guessing.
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
r = LC.VD // 2 + LC.CLR

print("%-9s %-6s %-6s %s" % ("net", "sx", "code", "per-layer verdict at (sx, 21.00)"))
for nm in LC.DSI_LANES:
    e = lanes[nm]
    sx = e["sx"]
    cells = []
    for L in (pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu):
        ok = g.free(L, sx - r, Y - r, sx + r, Y + r, e["code"])
        if ok:
            cells.append("%s:ok" % pcbnew.LayerName(L))
        else:
            # find the offending net code
            a = g.layers[L]
            found = set()
            fi0 = int((sx - r - g.ox) / LC.G)
            fi1 = int((sx + r - g.ox) / LC.G)
            fj0 = int((Y - r - g.oy) / LC.G)
            fj1 = int((Y + r - g.oy) / LC.G)
            for j in range(max(0, fj0), min(g.h - 1, fj1) + 1):
                for i in range(max(0, fi0), min(g.w - 1, fi1) + 1):
                    c = a[j * g.w + i]
                    if c and c != e["code"]:
                        found.add(c)
            names = []
            for c in sorted(found)[:3]:
                n = b.FindNet(c)
                names.append(n.GetNetname() if n else "code%d" % c)
            cells.append("%s:BLOCK(%s)" % (pcbnew.LayerName(L), ",".join(names) or "?"))
    print("%-9s %6.2f %6d %s" % (nm, sx, e["code"], "  ".join(cells)))