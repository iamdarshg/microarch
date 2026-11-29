"""Reduce silkscreen to what a human actually reads: pin-1 marks and orientation.

WHY: after three silk passes the census is still `silk_overlap 199` and
`silk_over_copper 26`, and the item pairs show why -- `Segment of J901 <-> Segment
of U1` (11), `Segment of TP101 <-> Zone [GND]` (4), `Footprint text of U405 <-> its
own outline` (4). On a 42 x 42 mm board with 322 parts every body outline lands on
a neighbour, and a body outline under a soldered part is read by nobody.

What is genuinely read at assembly and bring-up:
  * the PIN-1 MARK of a connector or IC (which way round the part goes)
  * the designator, where it fits (already handled -- designators are left as the
    previous script placed them)

So this pass removes silk LINES, RECTANGLES and ARCS from footprints and keeps
CIRCLES (pin-1 dots, polarity marks). It does not touch text fields, and it does
not touch courtyards -- those are a separate layer and DRC uses them for
placement.

Two traps it must avoid, both already paid for on this project:
  * `board.Remove(shape)` on a footprint graphic is a SILENT NO-OP -- the footprint
    owns it, so the call is `footprint.Remove(shape)`
  * removing while iterating corrupts the SWIG wrapper -- collect first, remove
    after
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def census(b):
    c = collections.Counter()
    for f in b.GetFootprints():
        for it in f.GraphicalItems():
            if it.GetLayer() in SILK:
                c[type(it).__name__] += 1
    return c


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)
    before = census(b)
    print("silk items before: %s (total %d)" % (dict(before), sum(before.values())))

    targets = []
    for f in b.GetFootprints():
        for it in f.GraphicalItems():
            if it.GetLayer() not in SILK:
                continue
            # keep circles: pin-1 dots and polarity marks
            if type(it).__name__ == "PCB_SHAPE" and it.GetShape() == pcbnew.SHAPE_T_CIRCLE:
                continue
            targets.append((f, it))
    print("silk lines/rects/arcs to remove: %d" % len(targets))

    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    for (f, it) in targets:
        f.Remove(it)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    after = census(b)
    print("silk items after : %s (total %d)" % (dict(after), sum(after.values())))
    if sum(after.values()) >= sum(before.values()):
        print("FAIL: nothing removed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())