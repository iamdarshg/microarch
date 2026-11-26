"""Refill every zone on the board, in its own process.

WHY THIS IS SEPARATE. `ZONE_FILLER(...).Fill(...)` raises
STATUS_ACCESS_VIOLATION (exit -1073741819) on this board once it carries ~800
merged segments and ~400 vias. Measured twice inside merge_stage.py, both times
AFTER every add had succeeded and after the plan was printed, which is the worst
possible failure: the merge looked complete and nothing was saved. Splitting the
fill into its own process makes the merge durable first, and if the fill still
crashes the copper survives and only the pour is stale.

Usage: python -X utf8 generators\\fill_zones.py [board.kicad_pcb]
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def main(argv):
    path = argv[0] if argv else BOARD
    b = pcbnew.LoadBoard(path)
    zones = list(b.Zones())
    print("%s: %d zones" % (os.path.basename(path), len(zones)))
    before = 0
    for z in zones:
        for lid in z.GetLayerSet().Seq():
            before += z.GetFilledPolysList(lid).OutlineCount()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    after = 0
    for z in b.Zones():
        for lid in z.GetLayerSet().Seq():
            after += z.GetFilledPolysList(lid).OutlineCount()
    b.Save(path)
    print("outlines before %d, after %d; saved" % (before, after))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))