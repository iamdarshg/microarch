"""Full-board search for a legal site for the I2S microphone, by raster.

WHY A RASTER AND NOT THE DIRECT SEARCH. `swap_mic2.py` tests every candidate
against all 1796 foreign pads and all nearby tracks with exact geometry. That is
correct but too slow to run over the WHOLE board (421 x 421 positions x 4
rotations x ~1000 objects). This script inverts the problem: it rasterises the
foreign copper ONCE into a per-layer occupancy grid at 0.05 mm, then a candidate
is legal if every one of the mic's copper pads sits in free cells. A pad needs
`pad_rect grown by CLEAR` to be empty, which the grown test below does by
expanding the pad rectangle and reading the grid.

The result is a list of legal sites ordered by distance from the old capsule, so
the caller can pick the closest one and verify it exactly with swap_mic2.py.

NPTH pads are skipped: the acoustic port is a drill with no copper, and treating
it as copper made an earlier search report zero sites (its layer set is every
layer, 0..62).
"""
import math
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0
LIB = os.path.join(ROOT, "kicad", "parts", "ics43434.pretty")
FP = "MIC-SMD_6P-L3.5-W2.7-P0.90-BL"

BOARD_W = 42.10
EDGE = 0.50
CLEAR = 0.089
CELL = 0.05
DEAD = ("PDM_CLK", "PDM_DATA", "MIC_SELECT")
COPPER = [pcbnew.F_Cu, pcbnew.B_Cu] + [l for l in range(4, 15, 2)]


def main():
    board = pcbnew.LoadBoard(os.path.join(ROOT, "kicad", "small-board",
                                          "small-board.kicad_pcb"))
    n = int(BOARD_W / CELL) + 1

    # per-layer occupancy, one bytearray each
    occ = {L: bytearray(n * n) for L in COPPER}

    def fill_rect(L, x0, y0, x1, y1, grow):
        i0 = max(0, int((x0 - grow) / CELL))
        i1 = min(n - 1, int((x1 + grow) / CELL))
        j0 = max(0, int((y0 - grow) / CELL))
        j1 = min(n - 1, int((y1 + grow) / CELL))
        g = occ[L]
        for i in range(i0, i1 + 1):
            base = i * n
            for j in range(j0, j1 + 1):
                g[base + j] = 1

    def fill_seg(L, ax, ay, bx, by, hw, grow):
        # stamp along the segment at CELL/2 steps -- conservative for a grid whose
        # cell is 0.05 mm and whose minimum feature is 0.089 mm
        L2 = (bx - ax) ** 2 + (by - ay) ** 2
        steps = max(1, int(math.sqrt(L2) / (CELL * 0.5)) + 1)
        r = grow + hw
        for k in range(steps + 1):
            t = k / steps
            fill_rect(L, ax + t * (bx - ax), ay + t * (by - ay),
                      ax + t * (bx - ax), ay + t * (by - ay), r)

    # pads
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                continue
            nm = p.GetNetname().split("/")[-1]
            if nm in DEAD:
                continue
            b = p.GetBoundingBox()
            for L in p.GetLayerSet().Seq():
                if L in occ:
                    fill_rect(L, b.GetLeft() / MM, b.GetTop() / MM,
                              b.GetRight() / MM, b.GetBottom() / MM, CLEAR)
    # tracks and vias
    for t in board.GetTracks():
        nm = t.GetNetname().split("/")[-1]
        if nm in DEAD:
            continue
        b = t.GetBoundingBox()
        s, e = t.GetStart(), t.GetEnd()
        for L in t.GetLayerSet().Seq():
            if L not in occ:
                continue
            if t.GetClass() == "PCB_VIA":
                fill_rect(L, b.GetLeft() / MM, b.GetTop() / MM,
                          b.GetRight() / MM, b.GetBottom() / MM, CLEAR)
            else:
                try:
                    w = t.GetWidth(L) / 2.0 / MM
                except TypeError:
                    w = t.GetWidth() / 2.0 / MM
                fill_seg(L, s.x / MM, s.y / MM, e.x / MM, e.y / MM, w, CLEAR)

    old = None
    for fp in board.GetFootprints():
        if fp.GetReference() == "U1102":
            old = fp
    if old is None:
        print("FAIL: U1102 not on the board")
        return 1
    oc = old.GetPosition()
    ox, oy = oc.x / MM, oc.y / MM
    print("old capsule centre (%.3f, %.3f); grid %d x %d at %.2f mm"
          % (ox, oy, n, n, CELL))

    found = []
    for rot in (0, 90, 180, 270):
        fp = pcbnew.FootprintLoad(LIB, FP)
        fp.SetOrientationDegrees(rot)
        for i in range(n):
            for j in range(n):
                px, py = i * CELL, j * CELL
                fp.SetPosition(pcbnew.VECTOR2I(int(px * MM), int(py * MM)))
                ok = True
                for p in fp.Pads():
                    if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        continue
                    b = p.GetBoundingBox()
                    x0, x1 = b.GetLeft() / MM, b.GetRight() / MM
                    y0, y1 = b.GetTop() / MM, b.GetBottom() / MM
                    if x0 < EDGE or y0 < EDGE or x1 > BOARD_W - EDGE or y1 > BOARD_W - EDGE:
                        ok = False
                        break
                    i0, i1 = int(x0 / CELL), int(x1 / CELL)
                    j0, j1 = int(y0 / CELL), int(y1 / CELL)
                    for L in p.GetLayerSet().Seq():
                        g = occ.get(L)
                        if g is None:
                            continue
                        for ii in range(i0, i1 + 1):
                            base = ii * n
                            for jj in range(j0, j1 + 1):
                                if g[base + jj]:
                                    ok = False
                                    break
                            if not ok:
                                break
                        if not ok:
                            break
                    if not ok:
                        break
                if ok:
                    found.append((math.hypot(px - ox, py - oy), px, py, rot))
    print("legal sites: %d" % len(found))
    found.sort()
    for d, px, py, rot in found[:10]:
        print("   (%.2f, %.2f) rot %d   %.2f mm from the old centre"
              % (px, py, rot, d))
    return 0


if __name__ == "__main__":
    sys.exit(main())