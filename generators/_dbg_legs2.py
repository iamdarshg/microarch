"""Which of the five legs refuses on the In3/In4-only construction?

Two lanes route and eight refuse, so exactly one leg is systematically wrong.
Prints every leg for the lowest 3 candidate Y per lane, naming the net that
blocks, so the refusal is not guessed.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)


def blocker(L, x, y, code, r):
    a = g.layers[L]
    found = set()
    fi0 = int((x - r - g.ox) / LC.G)
    fi1 = int((x + r - g.ox) / LC.G)
    fj0 = int((y - r - g.oy) / LC.G)
    fj1 = int((y + r - g.oy) / LC.G)
    for j in range(max(0, fj0), min(g.h - 1, fj1) + 1):
        for i in range(max(0, fi0), min(g.w - 1, fi1) + 1):
            c = a[j * g.w + i]
            if c and c != code:
                found.add(c)
    out = []
    for c in sorted(found)[:2]:
        n = b.FindNet(c)
        out.append(n.GetNetname() if n else "code%d" % c)
    return ",".join(out) or "?"


LEGS = [
    ("viaF.In3", lambda e, y: g.free_via(e["fx"], int(LC.STUB_TOP * MM),
                                         pcbnew.F_Cu, pcbnew.In3_Cu, e["code"]),
     lambda e, y: blocker(pcbnew.F_Cu, e["fx"], int(LC.STUB_TOP * MM), e["code"],
                          LC.VD // 2 + LC.CLR)),
    ("In3 v fx", lambda e, y: g.free_v(pcbnew.In3_Cu, e["fx"],
                                       int(LC.STUB_TOP * MM), y, e["code"]),
     lambda e, y: blocker(pcbnew.In3_Cu, e["fx"], (int(LC.STUB_TOP * MM) + y) // 2,
                          e["code"], LC.VW // 2 + LC.CLR)),
    ("via fx.In4", lambda e, y: g.free_via(e["fx"], y, pcbnew.In3_Cu,
                                           pcbnew.In4_Cu, e["code"]),
     lambda e, y: blocker(pcbnew.In3_Cu, e["fx"], y, e["code"], LC.VD // 2 + LC.CLR)),
    ("In4 h", lambda e, y: g.free_h(pcbnew.In4_Cu, y, e["fx"], e["sx"], e["code"]),
     lambda e, y: blocker(pcbnew.In4_Cu, (e["fx"] + e["sx"]) // 2, y, e["code"],
                          LC.VW // 2 + LC.CLR)),
    ("via sx.In4", lambda e, y: g.free_via(e["sx"], y, pcbnew.In3_Cu,
                                           pcbnew.In4_Cu, e["code"]),
     lambda e, y: blocker(pcbnew.In3_Cu, e["sx"], y, e["code"], LC.VD // 2 + LC.CLR)),
    ("In3 v sx", lambda e, y: g.free_v(pcbnew.In3_Cu, e["sx"], y, e["sy"], e["code"]),
     lambda e, y: blocker(pcbnew.In3_Cu, e["sx"], (y + e["sy"]) // 2, e["code"],
                          LC.VW // 2 + LC.CLR)),
    ("viaS.In1.In3", lambda e, y: g.free_via(e["sx"], e["sy"], pcbnew.In1_Cu,
                                             pcbnew.In3_Cu, e["code"]),
     lambda e, y: blocker(pcbnew.In1_Cu, e["sx"], e["sy"], e["code"], LC.VD // 2 + LC.CLR)),
]

for nm in LC.DSI_LANES:
    e = lanes[nm]
    print("=== %s  fx %.2f sx %.2f sy %.2f ===" % (nm, e["fx"], e["sx"], e["sy"] / MM))
    for y in (21.0e6, 21.2e6, 21.4e6):
        y = int(y)
        cells = []
        for name, fn, bl in LEGS:
            if fn(e, y):
                cells.append("%s:ok" % name)
            else:
                cells.append("%s:BLOCK(%s)" % (name, bl(e, y)))
        print("   Y %.2f  %s" % (y / MM, "  ".join(cells)))