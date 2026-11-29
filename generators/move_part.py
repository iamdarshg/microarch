"""Move an already-placed footprint to a new position on the board.

Written because `swap_mic2.py` removes the OLD reference and adds the new one --
correct for a first placement, wrong for a nudge. Re-running it now that U1103 is
already present would either fail or leave a duplicate, so moving in place is the
right operation here.

The board is saved to the path given, so the caller decides whether this is the
project board or a scratch copy.
"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def main():
    ref = sys.argv[1]
    x, y = float(sys.argv[2]), float(sys.argv[3])
    rot = float(sys.argv[4]) if len(sys.argv) > 4 else None
    out = sys.argv[5] if len(sys.argv) > 5 else BOARD

    b = pcbnew.LoadBoard(BOARD)
    hit = None
    for f in b.GetFootprints():
        if f.GetReference() == ref:
            hit = f
            break
    if hit is None:
        print("FAIL: %s is not on the board" % ref)
        return 1
    old = hit.GetPosition()
    hit.SetPosition(pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM))))
    if rot is not None:
        hit.SetOrientationDegrees(rot)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    print("%s moved (%.3f, %.3f) -> (%.3f, %.3f) rot %s"
          % (ref, old.x / MM, old.y / MM, x, y,
             "%.0f" % hit.GetOrientationDegrees()))
    print("saved %s (%d zones refilled)" % (out, len(b.Zones())))
    return 0


if __name__ == "__main__":
    sys.exit(main())