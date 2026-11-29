"""Diagnose why the mic position search reports zero legal sites.

Prints, for ONE specified placement, every reason it is rejected -- so the
refusal stops being a number and becomes a list of named obstacles.
"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0
LIB = os.path.join(ROOT, "kicad", "parts", "ics43434.pretty")
FP = "MIC-SMD_6P-L3.5-W2.7-P0.90-BL"
DEAD = ("PDM_CLK", "PDM_DATA", "MIC_SELECT")


def bb(o):
    b = o.GetBoundingBox()
    return (b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM, b.GetBottom() / MM)


def main():
    px = float(sys.argv[1]) if len(sys.argv) > 1 else 39.845
    py = float(sys.argv[2]) if len(sys.argv) > 2 else 2.260
    rot = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0

    b = pcbnew.LoadBoard(os.path.join(ROOT, "kicad", "small-board",
                                      "small-board.kicad_pcb"))
    fp = pcbnew.FootprintLoad(LIB, FP)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(px * MM), int(py * MM)))
    print("placement (%.3f, %.3f) rot %g" % (px, py, rot))

    pads = [p for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
    for p in pads:
        print("  copper pad %-2s net %-10s %s" % (p.GetNumber(),
                                                  p.GetNetname()[:10] or "-",
                                                  ["%.3f,%.3f,%.3f,%.3f" % bb(p)])) 

    # foreign pads that overlap any mic pad rectangle at all (no clearance yet).
    # LAYER-AWARE: a first version compared rectangles only and "found" three
    # collisions with U501, which is on B.Cu while the mic is on F.Cu -- an
    # SMD-to-SMD pair on opposite faces cannot touch. Every check here has to
    # intersect layer sets or the answer is about the wrong face.
    hits = []
    for f2 in b.GetFootprints():
        if f2.GetReference() == "U1102":
            continue
        for q in f2.Pads():
            qn = q.GetNetname().split("/")[-1]
            if qn in DEAD:
                continue
            qr = bb(q)
            ql = set(q.GetLayerSet().Seq())
            for p in pads:
                if not (ql & set(p.GetLayerSet().Seq())):
                    continue
                pr = bb(p)
                if not (pr[2] <= qr[0] or qr[2] <= pr[0]
                        or pr[3] <= qr[1] or qr[3] <= pr[1]):
                    hits.append((f2.GetReference() + "." + q.GetNumber(), qn,
                                 qr, p.GetNumber()))
                    break
    print("  foreign pads overlapping a mic pad rectangle: %d" % len(hits))
    for h in hits[:14]:
        print("     %-12s net %-12s rect %.3f,%.3f..%.3f,%.3f  vs mic pad %s"
              % (h[0], h[1] or "-", h[2][0], h[2][1], h[2][2], h[2][3], h[3]))

    # same question for tracks/vias (bounding box overlap only)
    th = []
    for t in b.GetTracks():
        tn = t.GetNetname().split("/")[-1]
        if tn in DEAD:
            continue
        tr = bb(t)
        for p in pads:
            pr = bb(p)
            if not (pr[2] <= tr[0] or tr[2] <= pr[0]
                    or pr[3] <= tr[1] or tr[3] <= pr[1]):
                th.append((t.GetClass(), tn, tr, p.GetNumber()))
                break
    print("  tracks/vias overlapping a mic pad rectangle: %d" % len(th))
    for h in th[:14]:
        print("     %-10s net %-12s rect %.3f,%.3f..%.3f,%.3f vs pad %s"
              % (h[0], h[1] or "-", h[2][0], h[2][1], h[2][2], h[2][3], h[3]))
    return 0


if __name__ == "__main__":
    sys.exit(main())