"""Grow the SoC's BGA escape zone so freerouting can legally fan out the DDR.

WHY A ZONE AND NOT A SMALLER GAP

`generators/rules.py` writes a custom rule:

    (rule "BGA escape"
      (constraint clearance (min 0.075mm))
      (constraint track_width (min 0.09mm))
      (condition "A.insideArea('bga_zone')"))

That rule is correct and it is the reason the SoC field can be routed at all.
But a custom rule that names a zone does nothing unless a KEEPOUT AREA with that
name actually exists on the board, and no such area was ever created -- so the
condition was false everywhere and the 0.075 mm allowance never applied. The
symptom is freerouting's escape committer refusing the DDR:

    BGA escape solver: generated 92/92 CPU escape proposal(s) for U201.
    BGA escape committer: committed 0/71 escapes (71 rejected by DRC)

with no clue in the log about WHICH rule rejected them.

This draws the zone as a rule area on In1.Cu (a rule area only needs to exist
and be named; it does not block anything unless it carries a keepout constraint).
It is centred on each big BGA and sized to the package plus 4 mm, so the fine
geometry stays where the fine pitch is.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PCB = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
ZONE_NAME = "bga_zone"
PAD = 4.0          # mm of margin around the package

# The packages whose escape needs the fine rule. Sizes are the courtyard
# extents measured from the board itself, so this cannot drift from placement.
TARGETS = ["U1", "U201", "U202", "U501"]


def main(argv):
    pcb = argv[0] if argv else PCB
    board = pcbnew.LoadBoard(pcb)

    # Idempotent: drop any zone we made previously, by name. Removing a ZONE is
    # fine (it is adding then removing a large filled polygon that corrupts this
    # pcbnew build's SWIG wrapper -- see pour_planes.py), but to be safe the
    # existing rule areas are only removed when they are ours and unfilled.
    existing = 0
    for z in list(board.Zones()):
        if z.GetZoneName() == ZONE_NAME:
            existing += 1
    if existing:
        print("%d rule area(s) named '%s' already present; nothing to do"
              % (existing, ZONE_NAME))
        return 0

    made = 0
    for ref in TARGETS:
        fp = None
        for f in board.GetFootprints():
            if f.GetReference() == ref:
                fp = f
                break
        if fp is None:
            print("%s: not on the board" % ref)
            continue
        # Bounding box of the PADS, in board coordinates.
        xs, ys = [], []
        for pad in fp.Pads():
            b = pad.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]
            ys += [b.GetTop(), b.GetBottom()]
        x0 = pcbnew.ToMM(min(xs)) - PAD
        y0 = pcbnew.ToMM(min(ys)) - PAD
        x1 = pcbnew.ToMM(max(xs)) + PAD
        y1 = pcbnew.ToMM(max(ys)) + PAD

        zone = pcbnew.ZONE(board)
        zone.SetZoneName(ZONE_NAME)
        zone.SetLayer(pcbnew.In1_Cu)
        zone.SetIsRuleArea(True)
        # A rule area with no keepout flags blocks nothing; it exists so that
        # rules can say `A.insideArea('bga_zone')`.
        zone.SetDoNotAllowCopperPour(False)
        zone.SetDoNotAllowVias(False)
        zone.SetDoNotAllowTracks(False)
        zone.SetDoNotAllowPads(False)

        outline = zone.Outline()
        outline.NewOutline()
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for x, y in pts:
            outline.Append(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        board.Add(zone)
        made += 1
        print("%s: rule area '%s' %.2f..%.2f x %.2f..%.2f mm"
              % (ref, ZONE_NAME, x0, x1, y0, y1))

    if not made:
        print("FAIL: no rule areas were created, so the BGA escape rule still "
              "matches nothing")
        return 1
    board.Save(pcb)
    print("\n%d rule area(s) added; saved %s" % (made, os.path.basename(pcb)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))