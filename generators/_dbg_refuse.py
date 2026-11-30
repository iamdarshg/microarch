"""Why do 5 of 10 lanes refuse? Name the blocking endpoint and its net.

`--pad 4.0` changed the refusals not at all and left every successful lane's
point count bit-identical, so the failure is not lateral room. That points at the
first gate in leg_astar -- `if not ok(*start) or not ok(*goal)` -- where the
start or goal CELL itself is blocked and the search never runs.

Prints, per lane: the up-leg and down-leg endpoints, and for each blocked one the
net that occupies it.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC
import lane_route2 as R

MM = 1e6
b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)
cols = R.soc_columns(lanes, 0.4)
chosen, cands = R.assign_levels(g, lanes, cols, int(21.0 * MM), int(34.0 * MM),
                                int(0.4 * MM))


def blocker(L, x, y, code, r):
    a = g.layers[L]
    names = set()
    fi0 = int((x - r - g.ox) / LC.G)
    fi1 = int((x + r - g.ox) / LC.G)
    fj0 = int((y - r - g.oy) / LC.G)
    fj1 = int((y + r - g.oy) / LC.G)
    for j in range(max(0, fj0), min(g.h - 1, fj1) + 1):
        for i in range(max(0, fi0), min(g.w - 1, fi1) + 1):
            c = a[j * g.w + i]
            if c and c != code:
                names.add(c)
    out = []
    for c in sorted(names)[:3]:
        n = b.FindNet(c)
        out.append(n.GetNetname() if n else "code%d" % c)
    return ",".join(out) or "(free)"


R_ = LC.VW // 2 + LC.CLR
for nm in sorted(lanes):
    e = lanes[nm]
    y = chosen[nm]
    if y is None:
        print("%-9s NO LEVEL" % nm)
        continue
    cx = cols[nm]
    fx, sx, sy = e["fx"], e["sx"], e["sy"]
    up_ok = g.free(pcbnew.In3_Cu, fx - R_, int(LC.STUB_TOP * MM) - R_,
                   fx + R_, int(LC.STUB_TOP * MM) + R_, e["code"])
    dn_ok = g.free(pcbnew.In3_Cu, cx - R_, sy - R_, cx + R_, sy + R_, e["code"])
    tag = "ok " if (up_ok and dn_ok) else "BLOCK"
    print("%-9s %s level %.2f  fx %.2f cx %.2f sx %.2f sy %.2f" % (
        nm, tag, y / MM, fx / MM, cx / MM, sx / MM, sy / MM))
    if not up_ok:
        print("     up  start (%.2f, %.2f) blocked by %s" % (
            fx / MM, LC.STUB_TOP, blocker(pcbnew.In3_Cu, fx,
                                          int(LC.STUB_TOP * MM), e["code"], R_)))
    if not dn_ok:
        print("     down goal (%.2f, %.2f) blocked by %s" % (
            cx / MM, sy / MM, blocker(pcbnew.In3_Cu, cx, sy, e["code"], R_)))