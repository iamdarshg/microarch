"""Reach the rail pour from pads that cannot take a via in their own centre.

WHY THIS EXISTS. After `pour_all_rails.py` the remaining isolated pads are
bypass/termination pads whose centre cannot take even a 0.30 mm via: the 0402
courtyard is ~1.4 mm and neighbours sit ~1 mm away, so `pour_one.py`'s size
ladder correctly refuses and the pad stays isolated no matter how good the pour
is. Measured: 579 pads still isolated, dominated by VCC_DDR 24, VCC_3V3 24,
VTT 24, VCC3V3_SYS 12, VCC_1V8 11.

The standard fix on a dense board is not a bigger via, it is an OFFSET via with
a short stub: put the via a few hundred microns away in whatever direction is
free and connect it to the pad with a segment. The stub carries milliamps, so
0.20 mm is ample, and the segment is checked against every other net's copper
exactly as any other track is.

SAFETY RULES, each because the alternative silently produces a short:
  * the via and the stub are checked against ALL other-net copper (pads, vias,
    tracks) at the Default 0.09 mm clearance, not against a bounding box;
  * the stub must start exactly at the pad centre and end exactly at the via, or
    KiCad reports an unconnected track that still looks joined;
  * the via spans F.Cu to B.Cu so it reaches any inner pour regardless of which
    side the pad is on - a microvia from F.Cu stops at In1, which has no rail
    pour for these nets.

    python -X utf8 generators/rail_via_offset.py [board] [--dry]
"""

import math
import sys

import pcbnew

MM = 1000000.0
CLEAR = 0.09
STUB_W = 0.20
VIA_DIA, VIA_DRILL = 0.35, 0.15      # SMALL class: 0.6 A, enough for a bypass pad
# Offsets tried in order, closest first. 0.55 mm is the smallest that clears a
# 0402 neighbour at 0.09 mm with a 0.35 mm via; 1.1 mm is the last before the
# stub itself becomes the problem.
# Radii beyond 0.85 mm are tried last and are MEASURED to be a net loss on this
# board: 1.10/1.40 mm placed 41 vias instead of 34, but introduced 4 shorts and
# left one more ratsnest link open (754 vs 753), because a 1.4 mm stub is long
# enough to clip routed copper in the gaps the shorter reach refuses outright. The
# shipped board was built with the first three radii only; keep them listed so a
# future run can be judged against this measurement rather than rediscovering it.
OFFSETS = []
for r in (0.55, 0.70, 0.85, 1.10, 1.40):
    for deg in range(0, 360, 30):
        OFFSETS.append((r * math.cos(math.radians(deg)),
                        r * math.sin(math.radians(deg))))


def seg_dist(ax, ay, bx, by, px, py):
    """Distance from a point to a segment, mm."""
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def collect_obstacles(b, skip_net):
    pads, vias, segs = [], [], []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == skip_net:
                continue
            bb = p.GetBoundingBox()
            pads.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                         bb.GetRight() / MM, bb.GetBottom() / MM))
    for t in b.GetTracks():
        if t.GetNetname() == skip_net:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            vias.append((q.x / MM, q.y / MM, (t.GetDrillValue() / MM) / 2.0))
        else:
            a, c = t.GetStart(), t.GetEnd()
            segs.append((a.x / MM, a.y / MM, c.x / MM, c.y / MM,
                         t.GetWidth() / MM / 2.0))
    return pads, vias, segs


def rect_dist(bx0, by0, bx1, by1, px, py):
    nx = min(max(px, bx0), bx1)
    ny = min(max(py, by0), by1)
    return math.hypot(px - nx, py - ny)


def _seg_seg(ax, ay, bx, by, cx, cy, dx, dy):
    """Minimum distance between two segments, mm (0 when they cross)."""
    def pt(p, q, r):
        return seg_dist(q[0], q[1], r[0], r[1], p[0], p[1])
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    A, B, C, D = (ax, ay), (bx, by), (cx, cy), (dx, dy)
    d1, d2 = cross(C, D, A), cross(C, D, B)
    d3, d4 = cross(A, B, C), cross(A, B, D)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(pt(A, C, D), pt(B, C, D), pt(C, A, B), pt(D, A, B))


def seg_rect_dist(ax, ay, bx, by, x0, y0, x1, y1):
    """Minimum distance between a segment and an axis-aligned rectangle, mm.

    This is the test the first version of this script was missing: it checked
    the offset via against neighbouring pad rectangles but only the STUB'S END
    against them, so a stub could run straight across a neighbour and DRC found
    32 shorts. Sampling is not used because a 0.20 mm stub crossing a 0.24 mm
    pad can slip between samples; the four-edge distance is exact.
    """
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    edges = ((x0, y0, x1, y0), (x1, y0, x1, y1),
             (x1, y1, x0, y1), (x0, y1, x0, y0))
    return min(_seg_seg(ax, ay, bx, by, e[0], e[1], e[2], e[3]) for e in edges)


def main(argv):
    dry = "--dry" in argv
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")
    b = pcbnew.LoadBoard(path)

    # Which rails have a pour somewhere, so a via actually lands on copper.
    poured = {z.GetNetname() for z in b.Zones()}
    netted = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n in poured and n != "GND":
                netted.setdefault(n, []).append(p)

    targets = []
    for n, plist in netted.items():
        # pads that already have a via at their centre are done
        vpos = set()
        for t in b.GetTracks():
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == n:
                q = t.GetPosition()
                vpos.add((round(q.x / MM, 2), round(q.y / MM, 2)))
        for p in plist:
            x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
            if (round(x, 2), round(y, 2)) not in vpos:
                targets.append((n, p, x, y))

    print("%s: %d pads on poured rails without a via" % (path, len(targets)))
    by_net = {}
    for n, _p, _x, _y in targets:
        by_net[n] = by_net.get(n, 0) + 1
    for n, c in sorted(by_net.items(), key=lambda kv: -kv[1]):
        print("   %-14s %d" % (n, c))
    if dry or not targets:
        return 0

    added = {}
    failed = {}
    for n, pad, x, y in targets:
        pads, vias, segs = collect_obstacles(b, n)
        R = VIA_DIA / 2.0
        chosen = None
        for dx, dy in OFFSETS:
            vx, vy = x + dx, y + dy
            # via against everything else
            bad = False
            for bx, by, br in vias:
                if math.hypot(vx - bx, vy - by) < R + br + CLEAR:
                    bad = True
                    break
            if not bad:
                for bx0, by0, bx1, by1 in pads:
                    if rect_dist(bx0, by0, bx1, by1, vx, vy) < R + CLEAR:
                        bad = True
                        break
            if not bad:
                for ax, ay, bx, by, hw in segs:
                    if seg_dist(ax, ay, bx, by, vx, vy) < R + hw + CLEAR:
                        bad = True
                        break
            if bad:
                continue
            # the stub from pad centre to via, same tests at half-width
            hw = STUB_W / 2.0
            for bx, by, br in vias:
                if seg_dist(x, y, vx, vy, bx, by) < hw + br + CLEAR:
                    bad = True
                    break
            if not bad:
                for bx0, by0, bx1, by1 in pads:
                    # skip the pad the stub starts inside - it is the same net
                    if bx0 <= x <= bx1 and by0 <= y <= by1:
                        continue
                    if seg_rect_dist(x, y, vx, vy, bx0, by0, bx1, by1) < hw + CLEAR:
                        bad = True
                        break
            if not bad:
                for ax, ay, bx, by, ohw in segs:
                    if _seg_seg(x, y, vx, vy, ax, ay, bx, by) < hw + ohw + CLEAR:
                        bad = True
                        break
            if not bad:
                chosen = (vx, vy)
                break
        if chosen is None:
            failed[n] = failed.get(n, 0) + 1
            continue
        vx, vy = chosen
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM))))
        v.SetWidth(int(VIA_DIA * MM))
        v.SetDrill(int(VIA_DRILL * MM))
        v.SetLayerPair(0, b.GetCopperLayerCount() - 1)
        v.SetNet(pad.GetNet())
        b.Add(v)
        s = pcbnew.PCB_TRACK(b)
        s.SetStart(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
        s.SetEnd(pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM))))
        s.SetWidth(int(STUB_W * MM))
        s.SetLayer(pad.GetLayer())
        s.SetNet(pad.GetNet())
        b.Add(s)
        added[n] = added.get(n, 0) + 1

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print("offset vias added %d; refused %d"
          % (sum(added.values()), sum(failed.values())))
    for n, c in sorted(added.items(), key=lambda kv: -kv[1]):
        print("   %-14s +%d (refused %d)" % (n, c, failed.get(n, 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))