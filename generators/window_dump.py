"""Dump B.Cu copper and every pad inside a window, for judging a mic site.

GetWidth() differs by type -- PCB_TRACK takes no argument, PCB_VIA requires a
layer id (and trips a MODAL assert if you omit it, which hangs the process).
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"
x0, x1, y0, y1 = (float(v) for v in sys.argv[1:5])
layer = int(sys.argv[5]) if len(sys.argv) > 5 else pcbnew.B_Cu


def width(t):
    ls = list(t.GetLayerSet().Seq())
    if t.Type() == pcbnew.PCB_VIA_T:
        return t.GetWidth(ls[0]) / MM
    return t.GetWidth() / MM


b = pcbnew.LoadBoard(BOARD)
print("--- layer %d copper in x %.2f..%.2f y %.2f..%.2f ---" % (layer, x0, x1, y0, y1))
for t in b.GetTracks():
    if layer not in set(t.GetLayerSet().Seq()):
        continue
    bb = t.GetBoundingBox()
    l, r, tp, bm = (bb.GetLeft() / MM, bb.GetRight() / MM,
                    bb.GetTop() / MM, bb.GetBottom() / MM)
    if r < x0 or l > x1 or bm < y0 or tp > y1:
        continue
    print("  %-10s %-14s x %.2f..%.2f y %.2f..%.2f w %.2f"
          % (t.GetClass(), (t.GetNetname() or "-").split("/")[-1],
             l, r, tp, bm, width(t)))

print("--- pads in the window ---")
for f in b.GetFootprints():
    for p in f.Pads():
        c = p.GetPosition()
        px, py = c.x / MM, c.y / MM
        if not (x0 - 0.3 <= px <= x1 + 0.3 and y0 - 0.3 <= py <= y1 + 0.3):
            continue
        print("  %-7s pad %-2s (%6.3f,%6.3f) %s"
              % (f.GetReference(), p.GetNumber(), px, py,
                 (p.GetNetname() or "-").split("/")[-1]))