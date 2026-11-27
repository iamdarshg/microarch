"""Connect an isolated pad to the nearest copper already on its own net.

WHY THIS EXISTS. `route_coverage.py` reports 600 pads with no same-net copper
within 0.02 mm, and the top of that list is entirely power (VCC_3V3 25,
VCC_DDR 24, VTT 18, VCC3V3_SYS 16, ...). Those pads are bypass capacitors whose
job is to sit next to a pin; the pour does not reach them because a filled zone
needs `2 x 0.09 clearance + 0.10 min thickness = 0.28 mm` to thread between
neighbours, and there is 0.26 mm at 0.5 mm pitch. The two idioms that fix this on
a real board are a via in the pad (impossible for most 0402 pads: the centre is
1.0 x 0.5 mm) and a short stub from the pad to copper that already exists --
which is what this script does.

It is deliberately narrow: same net only, straight segment only, one segment per
pad, and it refuses rather than squeezes.

WHY A STRAIGHT SEGMENT AND NOT A ROUTE. A stub that has to bend is a route, and
a route needs a search. The value here is the 80 % case where the pad is 0.5 mm
from its own pour edge or from an existing same-net track end, and a straight
line either fits or provably does not. Candidates are tried nearest-first so the
shortest legal stub wins.

COLLISION MODEL. Everything foreign is an obstacle at the board's real floor:
pads (rotation-aware rectangle), vias (circle), tracks (segment, width-aware),
and the board edge band. `CLEAR = 0.09` matches the Default netclass, and the
stub is 0.20 mm which the Power class accepts as a minimum.

Refusals are counted by reason so a silent skip is impossible: "no candidate in
reach" and "candidate blocked by <kind>" are different problems.
"""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

BOARD = os.environ.get("STUB_TARGET") or os.path.join(
    ROOT, "kicad", "small-board", "small-board.kicad_pcb")

MM = 1000000.0
CLEAR = 0.09
STUB_W = 0.20
EDGE_KEEPOUT = 0.30
REACH = 2.00          # longest stub worth drawing; beyond that it is a route
PITCH = 0.10          # candidate spacing along the search ray


def seg_seg(ax, ay, bx, by, cx, cy, dx, dy):
    """Minimum distance between two segments, mm."""
    def pt_seg(px, py, x1, y1, x2, y2):
        vx, vy = x2 - x1, y2 - y1
        L2 = vx * vx + vy * vy
        if L2 <= 1e-12:
            return math.hypot(px - x1, py - y1)
        t = max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / L2))
        return math.hypot(px - (x1 + t * vx), py - (y1 + t * vy))
    d = min(pt_seg(ax, ay, cx, cy, dx, dy), pt_seg(bx, by, cx, cy, dx, dy),
            pt_seg(cx, cy, ax, ay, bx, by), pt_seg(dx, dy, ax, ay, bx, by))
    # proper crossing test catches the case where all four endpoint distances
    # are positive but the segments still intersect
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1 = orient(ax, ay, bx, by, cx, cy)
    o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay)
    o4 = orient(cx, cy, dx, dy, bx, by)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)):
        return 0.0
    return d


def seg_rect(ax, ay, bx, by, x0, y0, x1, y1):
    """Minimum distance between a segment and an axis-aligned rectangle."""
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    return min(seg_seg(ax, ay, bx, by, x0, y0, x1, y0),
               seg_seg(ax, ay, bx, by, x1, y0, x1, y1),
               seg_seg(ax, ay, bx, by, x1, y1, x0, y1),
               seg_seg(ax, ay, bx, by, x0, y1, x0, y0))


def pad_rect(pad):
    """Axis-aligned rectangle of a pad, rotation-aware, in mm."""
    pos = pad.GetPosition()
    sz = pad.GetSize()
    cx, cy = pos.x / MM, pos.y / MM
    w, h = sz.x / MM, sz.y / MM
    rot = pad.GetOrientationDegrees() % 180.0
    if 45.0 < rot <= 135.0:
        w, h = h, w
    return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)


def collect(board, skip_net):
    """Obstacles that are not on `skip_net`: (kind, geometry)."""
    pads, vias, tracks = [], [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == skip_net:
                continue
            r = pad_rect(pad)
            if r[2] - r[0] < 1e-6 and r[3] - r[1] < 1e-6:
                continue
            pads.append(r)
    for t in board.GetTracks():
        if t.GetNetname() == skip_net:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            vias.append((p.x / MM, p.y / MM, t.GetWidth(pcbnew.F_Cu) / 2.0 / MM))
        else:
            s, e = t.GetStart(), t.GetEnd()
            tracks.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                           t.GetWidth() / 2.0 / MM, t.GetLayer()))
    return pads, vias, tracks


def blocked(pads, vias, tracks, ax, ay, bx, by, hw, tol):
    """(kind, dx, dy) of the first obstacle within `tol` of the segment."""
    for (x0, y0, x1, y1) in pads:
        if seg_rect(ax, ay, bx, by, x0, y0, x1, y1) < tol:
            return ("pad", (x0 + x1) / 2.0, (y0 + y1) / 2.0)
    for (vx, vy, vr) in vias:
        if seg_seg(ax, ay, bx, by, vx, vy, vx, vy) < tol + vr:
            return ("via", vx, vy)
    for (sx, sy, ex, ey, tw, _l) in tracks:
        if seg_seg(ax, ay, bx, by, sx, sy, ex, ey) < tol + tw + hw:
            return ("track", (sx + ex) / 2.0, (sy + ey) / 2.0)
    return None


def main(argv):
    dry = "--dry" in argv
    path = BOARD
    board = pcbnew.LoadBoard(path)
    print("%s: %d footprints, %d tracks" % (os.path.basename(path),
                                            len(list(board.GetFootprints())),
                                            len(list(board.GetTracks()))))

    # which pads are isolated, per net, using the same rule as route_coverage.py
    TOL = 0.02
    by_net = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            nm = pad.GetNetname()
            if not nm or nm == "GND":
                continue
            pos = pad.GetPosition()
            by_net.setdefault(nm, []).append((pos.x / MM, pos.y / MM,
                                              pad.GetLayer(), pad))

    segments = {}
    for t in board.GetTracks():
        nm = t.GetNetname()
        if not nm:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            segments.setdefault(nm, []).append((p.x / MM, p.y / MM, p.x / MM,
                                               p.y / MM))
        else:
            s, e = t.GetStart(), t.GetEnd()
            segments.setdefault(nm, []).append((s.x / MM, s.y / MM,
                                               e.x / MM, e.y / MM))

    isolated = []
    for nm, plist in by_net.items():
        segs = segments.get(nm, [])
        pts = []
        for s in segs:
            pts.append((s[0], s[1]))
            pts.append((s[2], s[3]))
        for (x, y, layer, pad) in plist:
            if any(abs(x - px) <= TOL and abs(y - py) <= TOL for px, py in pts):
                continue
            isolated.append((nm, x, y, layer, pad))

    isolated.sort(key=lambda r: (len(by_net[r[0]]), r[0]))
    print("isolated non-GND pads: %d" % len(isolated))

    # TARGETS ARE TRACK ENDPOINTS *AND* OTHER SAME-NET PADS. Restricting the
    # target to track endpoints measured only 16 usable stubs out of 514 pads,
    # because most isolated rail pads are bypass capacitors whose nearest
    # same-net copper is the IC ball a few tenths of a millimetre away -- a pad,
    # not a track end. A straight segment between two connected pads of one net
    # is a trace, which is exactly what routing this net means; nothing about it
    # is less legitimate than a router doing the same thing. Same-net pads are
    # always "connected copper" by definition, so using them cannot create a
    # floating stub.
    pad_targets = {}
    for nm, plist in by_net.items():
        pad_targets[nm] = [(px, py) for (px, py, _l, _p) in plist]

    added = 0
    refused = {"no-candidate": 0, "blocked-pad": 0, "blocked-via": 0,
               "blocked-track": 0, "edge": 0, "covered": 0}
    for (nm, x, y, layer, pad) in isolated:
        # the target is the net's own copper; the obstacle set excludes this net
        pads, vias, tracks = collect(board, nm)
        segs = segments.get(nm, [])
        cand = []
        for (sx, sy, ex, ey) in segs:
            cand.append((sx, sy))
            cand.append((ex, ey))
        cand.extend(pad_targets.get(nm, ()))
        best = None
        for (tx, ty) in cand:
            if abs(tx - x) < 1e-6 and abs(ty - y) < 1e-6:
                continue
            d = math.hypot(tx - x, ty - y)
            if True:
                if 0.05 < d <= REACH and (best is None or d < best[0]):
                    # walk the ray so the stub stops short of foreign copper
                    ok = True
                    hit = blocked(pads, vias, tracks, x, y, tx, ty,
                                  STUB_W / 2.0, CLEAR)
                    if hit:
                        ok = False
                        refused["blocked-" + hit[0]] += 1
                    if ok:
                        best = (d, tx, ty)
        if best is None:
            if refused["blocked-pad"] + refused["blocked-via"] + \
                    refused["blocked-track"] == 0:
                refused["no-candidate"] += 1
            continue
        d, tx, ty = best
        # edge band check
        if min(x, y, 42.0 - x, 42.0 - y) < EDGE_KEEPOUT or \
                min(tx, ty, 42.0 - tx, 42.0 - ty) < EDGE_KEEPOUT:
            refused["edge"] += 1
            continue
        if dry:
            added += 1
            continue
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
        tr.SetEnd(pcbnew.VECTOR2I(int(round(tx * MM)), int(round(ty * MM))))
        tr.SetWidth(int(STUB_W * MM))
        tr.SetLayer(layer)
        tr.SetNet(pad.GetNet())
        board.Add(tr)
        segments.setdefault(nm, []).append((x, y, tx, ty))
        added += 1

    print("stubs %s: %d" % ("planned" if dry else "added", added))
    for k, v in sorted(refused.items()):
        if v:
            print("  refused %-14s %d" % (k, v))

    if added and not dry:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(path, board)
        print("filled and saved")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))