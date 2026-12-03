"""Dump footprint pose from two boards side by side, to identify the transform.

coord_check.py proved the frames differ, but not how: the delta is not constant
across parts (dx -8.25..9.75), so it is not a plain origin shift. Two candidate
mechanisms remain, and they need different fixes:

  (a) the writer snaps positions to a grid, so each part moves by its own
      rounding residue;
  (b) the writer emits a different origin per footprint (for example the pad
      bounding-box centre instead of the library origin), in which case the
      body has not moved at all and only the reference point has.

Distinguishing them matters: under (b) the copper is still correctly placed and
my transplant was fine; under (a) every track is off by up to the grid step.
Printing position, orientation, and the pad-bbox centre for the same handful of
refs from both files separates the two.
"""
import sys

import pcbnew

MM = 1000000.0
REFS = ["C101", "C102", "U1", "U201", "J401", "R101", "C305", "U301"]


def dump(path, refs):
    b = pcbnew.LoadBoard(path)
    out = {}
    for fp in b.GetFootprints():
        r = fp.GetReference()
        if r not in refs:
            continue
        p = fp.GetPosition()
        bb = fp.GetBoundingBox(False, False)
        pads = fp.Pads()
        px = sorted({round(pad.GetPosition().x / MM, 3) for pad in pads})
        py = sorted({round(pad.GetPosition().y / MM, 3) for pad in pads})
        out[r] = dict(
            pos=(round(p.x / MM, 4), round(p.y / MM, 4)),
            orient=fp.GetOrientationDegrees(),
            bbox=(round(bb.GetX() / MM, 3), round(bb.GetY() / MM, 3),
                  round(bb.GetWidth() / MM, 3), round(bb.GetHeight() / MM, 3)),
            npads=len(pads),
            padx=(px[0], px[-1]) if px else None,
            pady=(py[0], py[-1]) if py else None,
        )
    return out


def main(a, b):
    da, db = dump(a, REFS), dump(b, REFS)
    for r in REFS:
        if r not in da or r not in db:
            print("%s missing (%s/%s)" % (r, r in da, r in db))
            continue
        A, B = da[r], db[r]
        print("== %s" % r)
        print("   pos   A %-22s B %s" % (A["pos"], B["pos"]))
        print("   dpos  dx %+8.4f  dy %+8.4f"
              % (B["pos"][0] - A["pos"][0], B["pos"][1] - A["pos"][1]))
        print("   ori   A %-8s B %s" % (A["orient"], B["orient"]))
        print("   bbox  A %s\n         B %s" % (A["bbox"], B["bbox"]))
        print("   npads A %-4d B %-4d" % (A["npads"], B["npads"]))
        print("   padx  A %-24s B %s" % (A["padx"], B["padx"]))
        print("   pady  A %-24s B %s" % (A["pady"], B["pady"]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])