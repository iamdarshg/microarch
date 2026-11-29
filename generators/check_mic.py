"""Verify ONE mic placement against pads, tracks and drills, layer-aware.

Written because three different checks were each wrong in a different way:

1. `place_mic.py` compared COURTYARDS, so it rejected every position (the new
   part has a smaller body than the one it replaces, so its box necessarily pokes
   into neighbours' boxes).
2. `why_mic.py` compared pad rectangles WITHOUT layers, so it "found" collisions
   with U501 on B.Cu while the mic is on F.Cu.
3. Neither checked the acoustic NPTH hole against copper, which is the one
   violation DRC actually kept reporting: `hole_clearance 0.0000 mm` between the
   0.40 mm NPTH at (34.240, 2.750) and the EMMC_D2 track on B.Cu at x 34.43.

This script reports all three classes, so a candidate can be accepted or refused
on facts. Exit code 1 if any class is non-empty.
"""
import math
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0
LIB = os.path.join(ROOT, "kicad", "parts", "ics43434.pretty")
FP = "MIC-SMD_6P-L3.5-W2.7-P0.90-BL"
DEAD = ("PDM_CLK", "PDM_DATA", "MIC_SELECT")
CLEAR = 0.089
HOLE_CLEAR = 0.090


def bb(o):
    b = o.GetBoundingBox()
    return (b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM)


def overlap(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def check(x, y, rot):
    board = pcbnew.LoadBoard(os.path.join(ROOT, "kicad", "small-board",
                                          "small-board.kicad_pcb"))
    fp = pcbnew.FootprintLoad(LIB, FP)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(x * MM), int(y * MM)))

    copper = [p for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
    holes = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]

    bad_pads = []
    for f in board.GetFootprints():
        if f.GetReference() in ("U1102", "U1103"):
            continue
        for q in f.Pads():
            if q.GetNetname().split("/")[-1] in DEAD:
                continue
            qr = bb(q)
            ql = set(q.GetLayerSet().Seq())
            for p in copper:
                if not (ql & set(p.GetLayerSet().Seq())):
                    continue
                if overlap(bb(p), qr, CLEAR):
                    bad_pads.append("%s.%s(%s)" % (f.GetReference(),
                                                   q.GetNumber(),
                                                   q.GetNetname() or "-"))

    bad_trk = []
    for t in board.GetTracks():
        if t.GetNetname().split("/")[-1] in DEAD:
            continue
        tr = bb(t)
        tl = set(t.GetLayerSet().Seq())
        for p in copper:
            if not (tl & set(p.GetLayerSet().Seq())):
                continue
            if overlap(bb(p), tr, CLEAR):
                bad_trk.append("%s(%s)" % (t.GetClass(),
                                           t.GetNetname() or "-"))

    # NPTH hole vs any copper on any layer: the hole is a physical drill, so it
    # must clear copper on EVERY layer, not just the part's own.
    bad_hole = []
    for h in holes:
        hp = h.GetPosition()
        hr = h.GetDrillSize().x / 2.0 / MM
        hx, hy = hp.x / MM, hp.y / MM
        for t in board.GetTracks():
            tr = bb(t)
            if not overlap(tr, (hx - hr, hy - hr, hx + hr, hy + hr), HOLE_CLEAR):
                continue
            # exact: distance from hole centre to the track's segment
            s, e = t.GetStart(), t.GetEnd()
            ax, ay = s.x / MM, s.y / MM
            bx, by = e.x / MM, e.y / MM
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            if L2 == 0.0:
                d = math.hypot(hx - ax, hy - ay)
            else:
                tt = max(0.0, min(1.0, ((hx - ax) * dx + (hy - ay) * dy) / L2))
                d = math.hypot(hx - (ax + tt * dx), hy - (ay + tt * dy))
            try:
                w = t.GetWidth(list(t.GetLayerSet().Seq())[0]) / 2.0 / MM
            except TypeError:
                w = t.GetWidth() / 2.0 / MM
            if d < hr + w + HOLE_CLEAR:
                bad_hole.append("%s at (%.2f,%.2f) d=%.3f need %.3f"
                                % (t.GetNetname() or "-", ax, ay, d,
                                   hr + w + HOLE_CLEAR))
        for f in board.GetFootprints():
            if f.GetReference() in ("U1102", "U1103"):
                continue
            for q in f.Pads():
                if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    continue
                if overlap(bb(q), (hx - hr, hy - hr, hx + hr, hy + hr), HOLE_CLEAR):
                    bad_hole.append("%s.%s(%s) pad"
                                    % (f.GetReference(), q.GetNumber(),
                                       q.GetNetname() or "-"))
    return bad_pads, bad_trk, bad_hole


def main():
    x = float(sys.argv[1])
    y = float(sys.argv[2])
    rot = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    bp, bt, bh = check(x, y, rot)
    print("placement (%.3f, %.3f) rot %g" % (x, y, rot))
    print("  pad clearance conflicts : %d %s" % (len(bp), bp[:6]))
    print("  track clearance conflicts: %d %s" % (len(bt), bt[:6]))
    print("  hole clearance conflicts : %d %s" % (len(bh), bh[:6]))
    return 0 if not (bp or bt or bh) else 1


if __name__ == "__main__":
    sys.exit(main())