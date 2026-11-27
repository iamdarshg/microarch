"""Why does a pad on a poured rail still have no via? Print the blocker.

`pour_one.py` reports "skipped 52" and that is all it says, so the same 200-odd
pads get refused on every run with no way to tell whether the cause is a
neighbouring pad, a track, an existing via, or the board edge. That blindness is
why the rail-distribution gap has survived several passes: the tool refuses
correctly and says nothing about what to change.

For every pad on a poured rail with no via at its centre, this measures the
distance to the nearest obstacle of each kind and reports the best case:

    python -X utf8 generators/via_blockers.py [board] [net ...]

The blocked distance is compared against `R + CLEAR` for the SMALL class
(0.35/0.15 -> 0.175 + 0.09 = 0.265 mm), so anything reported above that number
is a pad the ladder should already have taken, and anything below it is telling
us which geometry has to change.
"""
import collections
import math
import sys

import pcbnew

MM = 1000000.0
CLEAR = 0.09
SIZES = ((0.45, 0.20), (0.35, 0.15), (0.30, 0.15))


def seg_dist(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def rect_dist(x0, y0, x1, y1, px, py):
    nx = min(max(px, x0), x1)
    ny = min(max(py, y0), y1)
    return math.hypot(px - nx, py - ny)


def main(argv):
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")
    only = [a for a in argv if not a.endswith(".kicad_pcb")]
    b = pcbnew.LoadBoard(path)

    poured = {z.GetNetname() for z in b.Zones() if z.GetNetname() != "GND"}
    if only:
        poured &= set(only)

    vias, segs, pads = [], [], []
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            vias.append((n, p.x / MM, p.y / MM, (t.GetDrillValue() / MM) / 2.0))
        else:
            a, c = t.GetStart(), t.GetEnd()
            segs.append((n, a.x / MM, a.y / MM, c.x / MM, c.y / MM,
                         t.GetWidth() / MM / 2.0))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            pads.append((p.GetNetname(), fp.GetReference(), p.GetNumber(),
                         bb.GetLeft() / MM, bb.GetTop() / MM,
                         bb.GetRight() / MM, bb.GetBottom() / MM,
                         p.GetPosition().x / MM, p.GetPosition().y / MM))

    have = {(n, round(x, 2), round(y, 2)) for n, x, y, _r in vias}

    per_net = collections.Counter()
    reason = collections.Counter()
    rows = []
    for net, ref, num, x0, y0, x1, y1, px, py in pads:
        if net not in poured:
            continue
        if (net, round(px, 2), round(py, 2)) in have:
            continue
        best = {}
        for dia, drill in SIZES:
            R = dia / 2.0
            need = R + CLEAR
            d_pad = min((rect_dist(a, c, d, e, px, py)
                         for n2, _r, _n, a, c, d, e, _px, _py in pads
                         if n2 != net), default=99.0)
            d_via = min((math.hypot(px - vx, py - vy) - vr
                         for n2, vx, vy, vr in vias if n2 != net), default=99.0)
            d_seg = min((seg_dist(ax, ay, bx, by, px, py) - hw
                         for n2, ax, ay, bx, by, hw in segs if n2 != net),
                        default=99.0)
            worst = min(d_pad, d_via, d_seg)
            best[(dia, drill)] = (worst, d_pad, d_via, d_seg)
            if worst >= need:
                best["ok"] = (dia, drill)
                break
        per_net[net] += 1
        if "ok" in best:
            reason["fits but unrouted"] += 1
            rows.append((net, ref, num, px, py, "fits at %s" % (best["ok"],)))
        else:
            w, dp, dv, ds = best[(0.30, 0.15)]
            which = min(("pad", dp), ("via", dv), ("track", ds), key=lambda kv: kv[1])
            reason[which[0]] += 1
            rows.append((net, ref, num, px, py,
                         "blocked by %s %.3f mm (needs 0.240)" % (which[0], which[1])))

    print("%s: %d isolated pads on poured rails" % (path, len(rows)))
    print("\nby net:")
    for n, c in per_net.most_common():
        print("  %-46s %d" % (n[-44:], c))
    print("\nblocked by:")
    for n, c in reason.most_common():
        print("  %-20s %d" % (n, c))
    print("\nfirst 30:")
    for net, ref, num, px, py, why in rows[:30]:
        print("  %-8s %-4s (%7.3f, %7.3f)  %s" % (ref, num, px, py, why))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))