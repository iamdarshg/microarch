"""Measure how much free courtyard area each side has, and for what.

WHY: `add_missing_parts.py` refused 9 of 26 parts with "no free courtyard on
either side". That is only a useful statement if the shortfall is quantified --
"the board is full" and "my search lattice is too coarse or too fussy" look
identical from a refusal message, and this project has already been burned twice
by a tool that drew the wrong conclusion from a geometric model (pooled pad
boxes said 40 collisions where there were none; the point-sampled clearance test
shorted a board 32 times).

Method: rasterise every courtyard on each side, exactly as the adder does, and
count free area. Then, for each refused part, print the courtyard size it needs
so the numbers can be compared rather than argued about.

    python generators/free_area.py
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import add_missing_parts as A  # noqa: E402

BOARD = A.BOARD
CELL = 0.25          # raster cell, mm


def main():
    board = pcbnew.LoadBoard(BOARD)
    bb = board.GetBoardEdgesBoundingBox()
    W, H = A.mm(bb.GetWidth()), A.mm(bb.GetHeight())
    print("board %.2f x %.2f mm" % (W, H))

    occ = {"F": [], "B": []}
    for fp in board.GetFootprints():
        occ[A.side_of(fp)].append((fp.GetReference(), A.court_rect(fp)))

    nx, ny = int(W / CELL), int(H / CELL)
    for side in ("F", "B"):
        grid = bytearray(nx * ny)
        for _ref, r in occ[side]:
            i0 = max(0, int(r[0] / CELL))
            i1 = min(nx, int(r[2] / CELL) + 1)
            j0 = max(0, int(r[1] / CELL))
            j1 = min(ny, int(r[3] / CELL) + 1)
            for j in range(j0, j1):
                base = j * nx
                for i in range(i0, i1):
                    grid[base + i] = 1
        used = sum(grid)
        print("%s side: %d courtyards, %.1f mm2 of %.1f used (%.1f%% free)"
              % (side, len(occ[side]), used * CELL * CELL, W * H,
                 100.0 * (nx * ny - used) / (nx * ny)))

        # Largest free AXIS-ALIGNED RECTANGLE, by the classic histogram sweep.
        # Cheaper and more meaningful than the total: a part needs one
        # contiguous hole, not 400 scattered square millimetres.
        heights = [0] * nx
        best = (0, 0, 0, 0, 0)   # area, i0, i1, j0, j1
        for j in range(ny):
            for i in range(nx):
                heights[i] = 0 if grid[j * nx + i] else heights[i] + 1
            stack = []
            for i in range(nx + 1):
                h = heights[i] if i < nx else 0
                start = i
                while stack and stack[-1][1] >= h:
                    si, sh = stack.pop()
                    area = sh * (i - si)
                    if area > best[0]:
                        best = (area, si, i, j - sh + 1, j + 1)
                    start = si
                stack.append((start, h))
        area, i0, i1, j0, j1 = best
        print("   largest free rectangle: %.2f x %.2f mm at (%.2f, %.2f)"
              % ((i1 - i0) * CELL, (j1 - j0) * CELL, i0 * CELL, j0 * CELL))

    print("\ncourtyard each refused part needs:")
    bom = A.load_bom(A.BOM)
    for ref in ("J1201", "SW1301", "U1201", "U1202", "R425", "R426",
                "TP805", "TP806", "TP807"):
        info = bom.get(ref)
        if not info:
            print("  %-7s not in BOM" % ref)
            continue
        try:
            d, n = A.resolve_fp(info["fp"])
            fp = pcbnew.FootprintLoad(d, n)
            if not fp:
                print("  %-7s footprint would not load" % ref)
                continue
            c = A.court_rect(fp)
            print("  %-7s %.2f x %.2f mm  (%s)"
                  % (ref, c[2] - c[0], c[3] - c[1], info["fp"]))
        except Exception as exc:                      # noqa: BLE001
            print("  %-7s %s" % (ref, exc))


if __name__ == "__main__":
    main()