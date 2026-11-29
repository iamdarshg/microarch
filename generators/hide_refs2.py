"""Hide a reference designator when it does not fit inside its own courtyard.

WHY THIS RULE: `silk_overlap` is 199 blocks and the item census behind it is
Reference fields of TP101-TP103, TP801-TP804, U201, U601, Y601, J401 -- designators
whose text sits OUTSIDE the part body, landing on the neighbouring outline. The
earlier pass hid passives by REFERENCE PREFIX, which is a category guess; the real
condition is geometric: a designator only belongs on silk if it fits the space the
part owns. If its text box is not inside the footprint's courtyard, it will collide
with whatever is next to it, on a board this dense, every time.

So: keep the designator when its text fits its courtyard, hide it otherwise. Hiding
loses nothing -- the reference stays on F.Fab/B.Fab (used by the assembly drawing and
the centroid file) and in the schematic.

`Value()` fields are hidden for every part, for the same reason: nobody reads "10uF"
on 0402 silk, and it was the source of the "10", "41", "22" fragments seen in the
fab-text investigation.
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def text_box(t):
    b = t.GetBoundingBox()
    return (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())


def court_box(f):
    lay = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
    x0 = y0 = 1e18
    x1 = y1 = -1e18
    for it in f.GraphicalItems():
        if it.GetLayer() != lay:
            continue
        b = it.GetBoundingBox()
        x0 = min(x0, b.GetLeft())
        y0 = min(y0, b.GetTop())
        x1 = max(x1, b.GetRight())
        y1 = max(y1, b.GetBottom())
    if x0 > x1:
        b = f.GetBoundingBox(False, False)
        return (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())
    return (x0, y0, x1, y1)


def fits(inner, outer, tol=0):
    return (inner[0] >= outer[0] - tol and inner[1] >= outer[1] - tol
            and inner[2] <= outer[2] + tol and inner[3] <= outer[3] + tol)


def census(b):
    keep = collections.Counter()
    hide = collections.Counter()
    for f in b.GetFootprints():
        r = f.Reference()
        if not (r.IsVisible() and r.GetLayer() in SILK):
            continue
        if fits(text_box(r), court_box(f)):
            keep[f.GetReference()[0]] += 1
        else:
            hide[f.GetReference()[0]] += 1
    return keep, hide


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)
    keep, hide = census(b)
    print("reference fields that fit their courtyard  : %d  %s"
          % (sum(keep.values()), dict(keep)))
    print("reference fields that do not fit (hide)   : %d  %s"
          % (sum(hide.values()), dict(hide)))
    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    n = 0
    for f in b.GetFootprints():
        r = f.Reference()
        if r.IsVisible() and r.GetLayer() in SILK and not fits(text_box(r), court_box(f)):
            r.SetVisible(False)
            n += 1
        v = f.Value()
        if v.IsVisible():
            v.SetVisible(False)
            n += 1

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("hid %d field(s)" % n)
    keep2, hide2 = census(b)
    print("after: fitted refs %d, non-fitting refs %d"
          % (sum(keep2.values()), sum(hide2.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())