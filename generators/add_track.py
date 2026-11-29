"""Add one straight track on one layer, refusing if it would violate clearance.

Why this exists: `U1103` pad 5 (`VCC_1V8`) has a through via but the In6
`VCC_1V8` pour does not reach that corner -- `zone.HitTest()` returns False at
the pad -- so the via lands on nothing. The nearest plane copper is a
`VCC_1V8` via at (34.03, 4.78), 3.77 mm away, and one track on In6 joins them.

The clearance test is exact (segment against rectangles and segments), not
sampled, because point sampling has already shorted this board once.
"""
import math
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"
CLEAR = 0.089
WIDTH = 0.30


def rect(o):
    b = o.GetBoundingBox()
    return (b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM)


def seg_rect(ax, ay, bx, by, r, gap):
    x0, y0, x1, y1 = r[0] - gap, r[1] - gap, r[2] + gap, r[3] + gap
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    best = 1e9
    for (ex0, ey0, ex1, ey1) in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                                 (x1, y1, x0, y1), (x0, y1, x0, y0)):
        best = min(best, seg_seg(ax, ay, bx, by, ex0, ey0, ex1, ey1))
    return best


def seg_seg(ax, ay, bx, by, cx, cy, dx, dy):
    def spt(px, py, qx, qy, rx, ry):
        vx, vy = qx - px, qy - py
        L2 = vx * vx + vy * vy
        if L2 == 0.0:
            return math.hypot(rx - px, ry - py)
        t = max(0.0, min(1.0, ((rx - px) * vx + (ry - py) * vy) / L2))
        return math.hypot(rx - (px + t * vx), ry - (py + t * vy))
    if _crosses(ax, ay, bx, by, cx, cy, dx, dy):
        return 0.0
    return min(spt(ax, ay, bx, by, cx, cy), spt(ax, ay, bx, by, dx, dy),
               spt(cx, cy, dx, dy, ax, ay), spt(cx, cy, dx, dy, bx, by))


def _crosses(ax, ay, bx, by, cx, cy, dx, dy):
    def o(px, py, qx, qy, rx, ry):
        v = (qy - py) * (rx - qx) - (qx - px) * (ry - qy)
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)
    d1 = o(ax, ay, bx, by, cx, cy)
    d2 = o(ax, ay, bx, by, dx, dy)
    d3 = o(cx, cy, dx, dy, ax, ay)
    d4 = o(cx, cy, dx, dy, bx, by)
    return d1 != d2 and d3 != d4 and 0 not in (d1, d2, d3, d4)


def main():
    net = sys.argv[1]
    layer = int(sys.argv[2])
    ax, ay = float(sys.argv[3]), float(sys.argv[4])
    bx, by = float(sys.argv[5]), float(sys.argv[6])
    half = WIDTH / 2.0
    gap = CLEAR + half

    b = pcbnew.LoadBoard(BOARD)
    bad = []
    for t in b.GetTracks():
        if (t.GetNetname() or "").split("/")[-1] == net:
            continue
        if layer not in set(t.GetLayerSet().Seq()):
            continue
        s, e = t.GetStart(), t.GetEnd()
        d = seg_seg(ax, ay, bx, by, s.x / MM, s.y / MM, e.x / MM, e.y / MM)
        if d < gap:
            bad.append("track %s d=%.3f"
                       % ((t.GetNetname() or "-").split("/")[-1], d))
    for f in b.GetFootprints():
        for p in f.Pads():
            if (p.GetNetname() or "").split("/")[-1] == net:
                continue
            if layer not in set(p.GetLayerSet().Seq()):
                continue
            d = seg_rect(ax, ay, bx, by, rect(p), gap)
            if d < gap:
                bad.append("pad %s.%s d=%.3f"
                           % (f.GetReference(), p.GetNumber(), d))

    if bad:
        print("REFUSED: %d conflict(s) on layer %d" % (len(bad), layer))
        for s in bad[:10]:
            print("   " + s)
        return 1

    netobj = None
    for f in b.GetFootprints():
        for p in f.Pads():
            if (p.GetNetname() or "").split("/")[-1] == net:
                netobj = p.GetNet()
    if netobj is None:
        print("FAIL: no pad carries net %s" % net)
        return 1

    tr = pcbnew.PCB_TRACK(b)
    tr.SetStart(pcbnew.VECTOR2I(int(round(ax * MM)), int(round(ay * MM))))
    tr.SetEnd(pcbnew.VECTOR2I(int(round(bx * MM)), int(round(by * MM))))
    tr.SetWidth(int(WIDTH * MM))
    tr.SetLayer(layer)
    tr.SetNet(netobj)
    b.Add(tr)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("added %s track on layer %d (%.2f,%.2f)->(%.2f,%.2f) w %.2f len %.2f mm"
          % (net, layer, ax, ay, bx, by, WIDTH,
             math.hypot(bx - ax, by - ay)))
    return 0


if __name__ == "__main__":
    sys.exit(main())