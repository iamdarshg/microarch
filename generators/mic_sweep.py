"""Load the board once, then test many mic placements against real obstacles.

TWO BUGS KILLED THE PREVIOUS SWEEPS, both worth recording:

1. SPEED: `check_mic.check()` loads the board per candidate. 196 candidates at
   several seconds each is over ten minutes, and a 41x41 grid never finished.
   This version loads once and tests in memory.

2. SAME-NET COPPER WAS COUNTED AS A CONFLICT. The mic's pads 2 and 3 are GND,
   and the corridor already carries a 0.45 mm GND via at (33.00, 3.00) plus GND
   stitching. Comparing pad rectangles without checking the nets rejected every
   position in a 5x5 grid with `track:GND`, which reads as "no room" when the
   truth is "GND may touch GND". Net names come from the U1103 instance already
   on the board, because a footprint loaded from the library carries no nets.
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


def width(t):
    ls = list(t.GetLayerSet().Seq())
    if t.Type() == pcbnew.PCB_VIA_T:
        return t.GetWidth(ls[0]) / MM
    return t.GetWidth() / MM


def hit(a, b, gap):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def seg_pt(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def load_obstacles(board_path=None):
    path = board_path or os.path.join(ROOT, "kicad", "small-board",
                                      "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(path)
    own = {}          # pad number -> net name, from the U1103 already on board
    for f in board.GetFootprints():
        if f.GetReference() == "U1103":
            for q in f.Pads():
                own[q.GetNumber()] = (q.GetNetname() or "").split("/")[-1]
    pads = []         # (rect, layerset, netname, label)
    tracks = []       # (rect, layerset, netname, ax, ay, bx, by, halfw)
    for f in board.GetFootprints():
        if f.GetReference() in ("U1102", "U1103"):
            continue
        for q in f.Pads():
            nm = (q.GetNetname() or "").split("/")[-1]
            if nm in DEAD or q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                continue
            pads.append((bb(q), set(q.GetLayerSet().Seq()), nm,
                         "%s.%s" % (f.GetReference(), q.GetNumber())))
    for t in board.GetTracks():
        nm = (t.GetNetname() or "").split("/")[-1]
        if nm in DEAD:
            continue
        s, e = t.GetStart(), t.GetEnd()
        tracks.append((bb(t), set(t.GetLayerSet().Seq()), nm,
                       s.x / MM, s.y / MM, e.x / MM, e.y / MM, width(t) / 2.0))
    fp = pcbnew.FootprintLoad(LIB, FP)
    return fp, pads, tracks, own


def pads_of(fp, x, y, rot):
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
    cu, holes = [], []
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            c = p.GetPosition()
            holes.append((c.x / MM, c.y / MM, p.GetDrillSize().x / 2.0 / MM))
        else:
            cu.append((bb(p), set(p.GetLayerSet().Seq()), p.GetNumber()))
    return cu, holes


def test(fp, pads, tracks, own, x, y, rot):
    cu, holes = pads_of(fp, x, y, rot)
    for (pr, pl, pnum) in cu:
        mynet = own.get(pnum, "")
        for (or_, ol, onm, onl) in pads:
            if onm != mynet and (pl & ol) and hit(pr, or_, CLEAR):
                return "pad:%s" % onl
        for (tr, tl, tnm, *_r) in tracks:
            if tnm != mynet and (pl & tl) and hit(pr, tr, CLEAR):
                return "track:%s" % tnm
    for (hx, hy, hr) in holes:
        for (tr, tl, tnm, ax, ay, bx, by, hw) in tracks:
            if seg_pt(ax, ay, bx, by, hx, hy) < hr + hw + HOLE_CLEAR:
                return "hole:%s" % tnm
        for (or_, ol, onm, onl) in pads:
            if hit(or_, (hx - hr, hy - hr, hx + hr, hy + hr), HOLE_CLEAR):
                return "holepad:%s" % onl
    return None


def main():
    base = (float(sys.argv[1]), float(sys.argv[2]))
    span = float(sys.argv[3]) if len(sys.argv) > 3 else 1.6
    step = float(sys.argv[4]) if len(sys.argv) > 4 else 0.05
    fp, pads, tracks, own = load_obstacles()
    print("obstacles: %d pads, %d tracks; own nets %s" % (len(pads), len(tracks), own))
    n = int(round(span / step))
    good = 0
    for rot in (0.0, 90.0, 180.0, 270.0):
        for ix in range(-n, n + 1):
            for iy in range(-n, n + 1):
                x = base[0] + ix * step
                y = base[1] + iy * step
                why = test(fp, pads, tracks, own, x, y, rot)
                if why is None:
                    print("OK   (%.3f, %.3f) rot %g  dx %+.2f dy %+.2f"
                          % (x, y, rot, x - base[0], y - base[1]))
                    good += 1
                    if good >= 12:
                        print("found 12 (stopping)")
                        return 0
    print("found %d" % good)
    return 0


if __name__ == "__main__":
    sys.exit(main())