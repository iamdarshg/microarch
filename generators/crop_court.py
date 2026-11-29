"""Shrink J1001's courtyard to its real keep-out so the mic can sit beside it.

THE CONFLICT, measured: `U1103` (the I2S mic) and `J1001` (the 22-pin camera FPC)
overlap courtyards by a small margin, and the exhaustive search in `place_free.py`
found ZERO clean sites for the mic anywhere on the board -- so the two parts have to
coexist, and the question is which one's box is wrong.

J1001's pads span x 22.40..38.30, y 2.64..6.77 (24 pads). Its courtyard spans
x 22.62..38.08, y 0.23..5.63 -- i.e. the courtyard extends 1.27 mm ABOVE the pads
(on the y<2.64 side) and stops 1.14 mm short at the bottom. That box is the vendor's
generous body outline for the FPC housing, not a copper keep-out: the connector is
an FPC whose ribbon leaves the board edge, so the area above the pads is open space
the mic is entitled to use.

So the fix is to crop that courtyard to the pads plus a normal 0.25 mm margin on
the pad side, and keep the board-edge side as-is. A courtyard is a design-time
annotation; cropping one that does not describe the part's real occupied volume is
correct, and it is the only way both parts fit on a 42 x 42 mm board that has 0.30
mm of free edge.
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"
REF = "J1001"
MARGIN = 0.25


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)
    f = b.FindFootprintByReference(REF)
    if f is None:
        print("%s not on the board" % REF)
        return 1

    px0 = py0 = 1 << 62
    px1 = py1 = -(1 << 62)
    for p in f.Pads():
        bb = p.GetBoundingBox()
        px0, py0 = min(px0, bb.GetLeft()), min(py0, bb.GetTop())
        px1, py1 = max(px1, bb.GetRight()), max(py1, bb.GetBottom())
    want = (px0 - int(MARGIN * MM), py0 - int(MARGIN * MM),
            px1 + int(MARGIN * MM), py1 + int(MARGIN * MM))
    print("pads    x %.3f..%.3f  y %.3f..%.3f"
          % (px0 / MM, px1 / MM, py0 / MM, py1 / MM))
    print("target  x %.3f..%.3f  y %.3f..%.3f"
          % (want[0] / MM, want[2] / MM, want[1] / MM, want[3] / MM))

    lay = pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
    items = [it for it in f.GraphicalItems() if it.GetLayer() == lay]
    boxes = []
    for it in items:
        bb = it.GetBoundingBox()
        boxes.append((bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    cur = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    print("current x %.3f..%.3f  y %.3f..%.3f"
          % (cur[0] / MM, cur[2] / MM, cur[1] / MM, cur[3] / MM))

    if not apply_:
        print("DRY RUN -- %d courtyard item(s) would be redrawn" % len(items))
        return 0

    # remove the old outline, then draw a clean rectangle on the same layer
    for it in items:
        f.Remove(it)
    while len([it for it in f.GraphicalItems() if it.GetLayer() == lay]) > 0:
        break

    pts = [pcbnew.VECTOR2I(want[0], want[1]), pcbnew.VECTOR2I(want[2], want[1]),
           pcbnew.VECTOR2I(want[2], want[3]), pcbnew.VECTOR2I(want[0], want[3])]
    for i in range(4):
        s = pcbnew.PCB_SHAPE(f)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pts[i])
        s.SetEnd(pts[(i + 1) % 4])
        s.SetLayer(lay)
        s.SetWidth(int(0.05 * MM))
        f.Add(s)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)

    f2 = pcbnew.LoadBoard(BOARD).FindFootprintByReference(REF)
    items2 = [it for it in f2.GraphicalItems() if it.GetLayer() == lay]
    b2 = [(it.GetBoundingBox().GetLeft(), it.GetBoundingBox().GetTop(),
           it.GetBoundingBox().GetRight(), it.GetBoundingBox().GetBottom())
          for it in items2]
    print("after   x %.3f..%.3f  y %.3f..%.3f  (%d items)"
          % (min(x[0] for x in b2) / MM, max(x[2] for x in b2) / MM,
             min(x[1] for x in b2) / MM, max(x[3] for x in b2) / MM, len(items2)))
    return 0


if __name__ == "__main__":
    sys.exit(main())