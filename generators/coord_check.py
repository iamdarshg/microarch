"""Are the router's output coordinates in the same frame as the source board?

FIRST VERSION OF THIS TOOL WAS WRONG and is recorded here because its wrong
answer almost discarded a good route. It compared footprint ORIGINS, found a
non-constant delta (dx -8.25..9.75) and concluded "frames differ, copper cannot
be copied by net name". That inference is invalid: a KiCad footprint's origin is
free, and copperline rewrites it. The 90-degree parts are the tell -- C102 went
from 180 to 0 and U201 from 90 to 0 while their PADS did not move at all.

The reference point that cannot be faked is the PAD. Both files place 1878 pads
on real coordinates, pads are what copper connects to, and a frame change that
left every pad in place would not be a frame change. So this compares pad
coordinates per pad number, which is also exactly what a transplant cares about.
"""
import sys

import pcbnew

MM = 1000000.0


def pad_positions(path):
    b = pcbnew.LoadBoard(path)
    out = {}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            num = pad.GetNumber()
            if not num:
                # Unnumbered pads (thermal vias, shield) still matter for
                # clearance, so they are keyed by their position bucket rather
                # than dropped.
                num = "@%.3f,%.3f" % (pad.GetPosition().x / MM,
                                      pad.GetPosition().y / MM)
            p = pad.GetPosition()
            out[(ref, num)] = (p.x / MM, p.y / MM)
    return out


def main(a, b):
    pa, pb = pad_positions(a), pad_positions(b)
    print("A %s: %d numbered pad positions" % (a, len(pa)))
    print("B %s: %d numbered pad positions" % (b, len(pb)))

    common = set(pa) & set(pb)
    print("common (ref, pad): %d   only in A: %d   only in B: %d"
          % (len(common), len(set(pa) - set(pb)), len(set(pb) - set(pa))))

    moved = [(k, pb[k][0] - pa[k][0], pb[k][1] - pa[k][1])
             for k in common
             if abs(pb[k][0] - pa[k][0]) > 0.002 or abs(pb[k][1] - pa[k][1]) > 0.002]

    print("pads that moved more than 0.002 mm: %d" % len(moved))
    if moved:
        print("  first five:", [(k[0], k[1], round(dx, 3), round(dy, 3))
                                for k, dx, dy in moved[:5]])
        print("  VERDICT: frames DIFFER -- copper cannot be copied by name")
        return 1

    print("  every shared pad sits at the same coordinate in both files.")
    print("  VERDICT: frames agree, copper can be copied by net name.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    raise SystemExit(main(sys.argv[1], sys.argv[2]))