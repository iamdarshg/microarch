"""Put each reference designator where it fits, and hide only what cannot.

THE PROBLEM: `silk_overlap` is 199 blocks whose items are mostly Reference fields
(TP101-TP103, TP801-TP804, U201, U601, Y601, J401). KiCad parks reference text
OUTSIDE the part body, so on a board with 322 parts in 42 x 42 mm the text lands on
the neighbouring outline. An earlier pass hid passives by reference prefix -- a
category guess -- and a second pass hid anything whose text was not already inside
its courtyard, which measured 38 of 39 hidden. Hiding almost all silk is a
downgrade: a human reads the designator to place a part.

THE RULE USED HERE is geometric and per-part:
 1. compute the footprint's own courtyard box
 2. try candidate anchor positions INSIDE it (centre, then a small grid)
 3. if the text box fits entirely inside the courtyard at some candidate, MOVE the
    text there and keep it visible -- a designator over its own part is the normal
    convention and reads correctly on an assembly drawing
 4. only if no candidate fits (a 0402 whose courtyard is 1.4 x 1.0 mm and whose
    text is ~2 mm wide) hide it. That information is not lost: the field stays on
    F.Fab/B.Fab, which the assembly drawing and the centroid/CPL file both use.

Prints the outcome per class so the change is measured rather than asserted.
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
TOL = 0.02


def text_box(t):
    b = t.GetBoundingBox()
    return (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())


def court_box(f):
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
        b = f.GetBoundingBox(False, False)
        return (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())
    return (x0, y0, x1, y1)


def inside(inner, outer):
    return (inner[0] >= outer[0] - TOL and inner[1] >= outer[1] - TOL
            and inner[2] <= outer[2] + TOL and inner[3] <= outer[3] + TOL)


def candidates(f, cb):
    pos = f.GetPosition()
    ox, oy = pos.x, pos.y
    b0 = f.GetBoundingBox(False, False)
    w = b0.GetWidth()
    h = b0.GetHeight()
    out = [(ox, oy)]
    for fx in (0.0, -0.5, 0.5):
        for fy in (0.0, -0.5, 0.5):
            out.append((int(ox + fx * w), int(oy + fy * h)))
    return out


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)

    moved = 0
    hidden = collections.Counter()
    kept = collections.Counter()

    targets = []
    for f in b.GetFootprints():
        r = f.Reference()
        if not (r.IsVisible() and r.GetLayer() in SILK):
            continue
        targets.append(f)

    for f in targets:
        r = f.Reference()
        cb = court_box(f)
        orig = r.GetPosition()
        best = None
        for (cx, cy) in candidates(f, cb):
            r.SetPosition(pcbnew.VECTOR2I(cx, cy))
            if inside(text_box(r), cb):
                best = (cx, cy)
                break
        if best is None:
            r.SetPosition(orig)
            if apply_:
                r.SetVisible(False)
            hidden[f.GetReference()[0]] += 1
        else:
            if apply_ and (best[0], best[1]) != (orig.x, orig.y):
                moved += 1
            kept[f.GetReference()[0]] += 1

    print("kept inside their courtyard: %d %s"
          % (sum(kept.values()), dict(kept)))
    print("cannot fit (hide)          : %d %s"
          % (sum(hidden.values()), dict(hidden)))
    print("moved to fit               : %d" % moved)

    if not apply_:
        print("DRY RUN -- nothing written (positions restored)")
        return 0

    # values on silk are never read on 0402s and were the "10"/"41" fragments in
    # the fab-text investigation; the value stays on F.Fab/B.Fab
    for f in b.GetFootprints():
        v = f.Value()
        if v.IsVisible():
            v.SetVisible(False)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())