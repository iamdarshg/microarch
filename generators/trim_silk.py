"""Trim silkscreen outlines from passives.

WHY: silk_overlap 199 + silk_over_copper 66 + silk_edge_clearance 15 = 280 of the
342 non-routing DRC violations, and the 3D render shows body outlines colliding
on a board packed with 0402s. Silk under a soldered component is read by nobody,
so on a dense board only informative silk is kept: connectors, ICs, switches and
test points keep outline + pin-1 mark; R/C/L lose their outline (their designators
are already hidden, since "R236" cannot fit a 1.4 mm courtyard at 0.8 mm).

TWO pcbnew traps this script now avoids, both of which cost a cycle:

1. `board.Remove(shape)` on a footprint's graphic is a SILENT NO-OP. The file came
   back byte-identical (3201957 before and after) while the script printed as if it
   had worked. A footprint owns its graphics, so the call must be
   `footprint.Remove(shape)`.

2. Removing while iterating corrupts this build's SWIG wrapper: the NEXT
   `f.GraphicalItems()` raises `TypeError: 'SwigPyObject' object is not iterable`,
   even for a different footprint. So every (footprint, shape) pair is collected
   first and the removals happen afterwards. This is the same family of failure as
   `board.Remove()` inside a delete loop (documented three times already).
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
PASSIVE = ("R", "C", "L")


def cls(ref):
    if ref.startswith(PASSIVE):
        return "passive"
    if ref.startswith(("J", "SW", "TP", "Y", "D", "FB")):
        return "connector"
    return "ic"


def counts(b):
    c = collections.Counter()
    for f in b.GetFootprints():
        for it in f.GraphicalItems():
            if it.GetLayer() in SILK:
                c[cls(f.GetReference())] += 1
    return c


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)
    before = counts(b)
    print("silk graphics before: %s (total %d)"
          % (dict(before), sum(before.values())))

    # COLLECT FIRST -- see trap 2 in the docstring.
    pairs = []
    for f in b.GetFootprints():
        if cls(f.GetReference()) != "passive":
            continue
        for it in f.GraphicalItems():
            if it.GetLayer() in SILK:
                pairs.append((f, it, f.GetReference()))
    print("passive silk items targeted: %d" % len(pairs))

    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    for (f, it, _ref) in pairs:
        f.Remove(it)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    after = counts(b)
    print("silk graphics after : %s (total %d)"
          % (dict(after), sum(after.values())))
    if sum(after.values()) >= sum(before.values()):
        print("FAIL: nothing was removed -- the save did not take")
        return 1
    print("removed %d item(s)"
          % (sum(before.values()) - sum(after.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())