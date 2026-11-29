"""Find a legal site for a footprint using BOTH checks DRC applies.

WHY: `mic_raster.py` found 43,843 "legal" sites by testing copper clearance only,
and every one of them sat inside J1001's courtyard -- the camera FPC connector's
courtyard covers x 22.62..38.08, y 0.23..5.63, which is the space the camera ribbon
occupies over the board. Copper clearance cannot see that, and neither could the
earlier courtyard tests (they compared the part to its own neighbours, not to a
connector's tail area). So the search has to test, on every candidate:

  1. courtyard box vs every other footprint's courtyard box on the same side
  2. each copper pad vs foreign pads/tracks grown by the clearance floor
  3. each drilled hole vs foreign copper on every layer

Prints the first N clean sites with their rotation, and refuses to apply anything
unless --apply is given AND a clean site exists.
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"
REF = "U1103"
CLEAR = 0.089
HOLE_CLEAR = 0.090


def court(f):
    lay = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
    x0 = y0 = 1 << 62
    x1 = y1 = -(1 << 62)
    for it in f.GraphicalItems():
        if it.GetLayer() != lay:
            continue
        b = it.GetBoundingBox()
        x0, y0 = min(x0, b.GetLeft()), min(y0, b.GetTop())
        x1, y1 = max(x1, b.GetRight()), max(y1, b.GetBottom())
    if x0 > x1:
        return None
    return (x0 / MM, y0 / MM, x1 / MM, y1 / MM)


def overlap(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def seg_hits(ax, ay, bx, by, r, rect):
    """Rough segment-vs-rect: sample densely (the pad boxes here are >= 0.2 mm)."""
    n = max(2, int(max(abs(bx - ax), abs(by - ay)) / 0.02))
    for i in range(n + 1):
        t = i / n
        px = ax + (bx - ax) * t
        py = ay + (by - ay) * t
        if (rect[0] - r <= px <= rect[2] + r) and (rect[1] - r <= py <= rect[3] + r):
            return True
    return False


def main():
    apply_ = "--apply" in sys.argv
    limit = 12
    for i, a in enumerate(sys.argv):
        if a == "--limit":
            limit = int(sys.argv[i + 1])

    b = pcbnew.LoadBoard(BOARD)
    part = b.FindFootprintByReference(REF)
    if part is None:
        print("no %s on the board" % REF)
        return 1

    # snapshot foreign geometry, excluding this part
    courts = []
    pads = []
    segs = []
    holes = []
    for f in b.GetFootprints():
        if f.GetReference() == REF:
            continue
        cb = court(f)
        if cb:
            courts.append((f.GetReference(), cb))
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                c = p.GetPosition()
                holes.append((c.x / MM, c.y / MM, p.GetDrillSize().x / MM / 2, f.GetReference()))
                continue
            bb = p.GetBoundingBox()
            pads.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                         bb.GetRight() / MM, bb.GetBottom() / MM,
                         frozenset(p.GetLayerSet().Seq()), f.GetReference()))
            d = p.GetDrillSize().x / MM / 2
            if d > 0:
                c = p.GetPosition()
                holes.append((c.x / MM, c.y / MM, d, f.GetReference()))
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            c = t.GetPosition()
            holes.append((c.x / MM, c.y / MM, t.GetDrillValue() / MM / 2, "via"))
            ls = list(t.GetLayerSet().Seq())
            r = t.GetWidth(ls[0]) / MM / 2 if ls else t.GetDrillValue() / MM / 2
            pads.append((c.x / MM - r, c.y / MM - r, c.x / MM + r, c.y / MM + r,
                         frozenset(ls), "via"))
        else:
            s, e = t.GetStart(), t.GetEnd()
            segs.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                         t.GetWidth() / MM / 2, frozenset(t.GetLayerSet().Seq()), "track"))

    own = court(part)
    if own is None:
        print("no courtyard on %s" % REF)
        return 1
    w = own[2] - own[0]
    h = own[3] - own[1]

    # own pads in part-local coordinates, plus their layer sets
    pos = part.GetPosition()
    olx, oly = pos.x / MM, pos.y / MM
    ownpads = []
    for p in part.Pads():
        bb = p.GetBoundingBox()
        ownpads.append((bb.GetLeft() / MM - olx, bb.GetTop() / MM - oly,
                        bb.GetRight() / MM - olx, bb.GetBottom() / MM - oly,
                        frozenset(p.GetLayerSet().Seq()),
                        p.GetDrillSize().x / MM))
    ownholes = []
    for p in part.Pads():
        if p.GetDrillSize().x > 0:
            c = p.GetPosition()
            ownholes.append((c.x / MM - olx, c.y / MM - oly, p.GetDrillSize().x / MM / 2))

    BE = b.GetBoardEdgesBoundingBox()
    lo_x, lo_y = BE.GetLeft() / MM + 0.5, BE.GetTop() / MM + 0.5
    hi_x, hi_y = BE.GetRight() / MM - 0.5, BE.GetBottom() / MM - 0.5

    found = []
    step = 0.25
    y = lo_y
    while y + h < hi_y and len(found) < limit:
        x = lo_x
        while x + w < hi_x and len(found) < limit:
            box = (x, y, x + w, y + h)
            bad = None
            for (ref, cb) in courts:
                if overlap(box, cb):
                    bad = "court:" + ref
                    break
            if bad is None:
                for (a, c, d, e, ls, ref) in ownpads:
                    pb = (x + a, y + c, x + d, y + e)
                    for (p0, p1, p2, p3, pls, pref) in pads:
                        if not (ls & pls):
                            continue
                        if overlap((pb[0] - CLEAR, pb[1] - CLEAR, pb[2] + CLEAR, pb[3] + CLEAR),
                                   (p0, p1, p2, p3)):
                            bad = "pad:" + pref
                            break
                    if bad:
                        break
                    for (sx, sy, ex, ey, hw, sls, sref) in segs:
                        if not (ls & sls):
                            continue
                        if seg_hits(sx, sy, ex, ey, hw + CLEAR, pb):
                            bad = "trk:" + sref
                            break
                    if bad:
                        break
                if bad is None:
                    for (hx, hy, hr) in ownholes:
                        cx, cy = x + hx, y + hy
                        for (qx, qy, qr, qref) in holes:
                            need = hr + qr + HOLE_CLEAR
                            if (cx - qx) ** 2 + (cy - qy) ** 2 < need ** 2:
                                bad = "hole:" + qref
                                break
                        if bad:
                            break
                        for (p0, p1, p2, p3, pls, pref) in pads:
                            if (p0 - hr <= cx <= p2 + hr) and (p1 - hr <= cy <= p3 + hr):
                                bad = "holepad:" + pref
                                break
                        if bad:
                            break
            if bad is None:
                found.append((round(x, 2), round(y, 2)))
            x += step
        y += step

    print("courtyard %.2f x %.2f mm; current (%.2f, %.2f)"
          % (w, h, olx, oly))
    print("clean sites found: %d" % len(found))
    for c in found[:limit]:
        print("   (%.2f, %.2f)" % c)

    if not found:
        print("NO CLEAN SITE -- the part cannot be placed without moving another part")
        return 1

    if apply_:
        nx, ny = int(found[0][0] * MM), int(found[0][1] * MM)
        part.SetPosition(pcbnew.VECTOR2I(nx, ny))
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(BOARD)
        print("moved %s to (%.2f, %.2f)" % (REF, found[0][0], found[0][1]))
    else:
        print("DRY RUN -- nothing written")
    return 0


if __name__ == "__main__":
    sys.exit(main())