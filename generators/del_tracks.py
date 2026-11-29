"""Delete tracks of one net on one layer inside a bounding box.

Written to undo a single routed segment without a full re-route. The victim list
is resolved BEFORE any Remove() call: removing inside a live iteration corrupts
this pcbnew build's SWIG wrapper (third time on this project), which turns the
next GetTracks() into `TypeError: 'SwigPyObject' object is not iterable`.
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"


def main():
    net = sys.argv[1]
    layer = int(sys.argv[2])
    x0, y0, x1, y1 = (float(v) for v in sys.argv[3:7])
    b = pcbnew.LoadBoard(BOARD)

    victims = []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        if (t.GetNetname() or "").split("/")[-1] != net:
            continue
        if t.GetLayer() != layer:
            continue
        s, e = t.GetStart(), t.GetEnd()
        mx = (s.x + e.x) / 2.0 / MM
        my = (s.y + e.y) / 2.0 / MM
        if x0 <= mx <= x1 and y0 <= my <= y1:
            victims.append(t)

    if not victims:
        print("nothing to delete")
        return 0
    for t in victims:
        b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("deleted %d %s track(s) on layer %d" % (len(victims), net, layer))
    return 0


if __name__ == "__main__":
    sys.exit(main())