"""Where can a lane cross the horizontal barrier that separates the SoC from J901?

Measured context: the start component on In1 spans y 5.90..41.70 while the DSI
connector pad sits at y 1.018, so the wall is HORIZONTAL, not vertical -- the
lanes must cross a band of horizontal tracks (the DDR bundle runs along y 6..12).
And the DSI balls are at the TOP of U1 (y 19.97-20.47) while J901 is at the
BOTTOM of the board, so every lane has to traverse the whole part.

This tool finds, row by row, how much of In1 is still free at each y, and which
nets make up the barrier at the thinnest crossing. That is the only way to know
whether a channel can be opened cheaply or whether the floorplan is the problem.

Usage: python barrier_scan.py <board> [--net DSI_D0P]
"""
import sys
import collections

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_short as RS  # noqa: E402

STEP = 0.10


def main():
    board_path = sys.argv[1]
    net = "DSI_D0P"
    if "--net" in sys.argv:
        net = sys.argv[sys.argv.index("--net") + 1]
    b, pads, pad_rect, other_rect, segs, vias = RS.load(board_path)
    nm = [k for k in pads if k.split("/")[-1] == net][0]
    L = pcbnew.In1_Cu
    grow = RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD

    n = int(round(RS.BOARD_M / STEP)) + 1
    ok = bytearray(b"\x01" * (n * n))

    def kill_rect(x0, y0, x1, y1):
        i0 = max(0, int(x0 / STEP) - 1)
        i1 = min(n - 1, int(x1 / STEP) + 1)
        j0 = max(0, int(y0 / STEP) - 1)
        j1 = min(n - 1, int(y1 / STEP) + 1)
        for i in range(i0, i1 + 1):
            x = i * STEP
            if not (x0 <= x <= x1):
                continue
            base = i * n
            for j in range(j0, j1 + 1):
                y = j * STEP
                if y0 <= y <= y1:
                    ok[base + j] = 0

    m = RS.EDGE + RS.TRACK_W / 2
    kill_rect(-1, -1, RS.BOARD_M + 1, m)
    kill_rect(-1, RS.BOARD_M - m, RS.BOARD_M + 1, RS.BOARD_M + 1)
    kill_rect(-1, -1, m, RS.BOARD_M + 1)
    kill_rect(RS.BOARD_M - m, -1, RS.BOARD_M + 1, RS.BOARD_M + 1)
    for (r, onm, cu) in other_rect:
        if onm == nm or L not in cu:
            continue
        kill_rect(r[0] - grow, r[1] - grow, r[2] + grow, r[3] + grow)
    for (vx, vy, dia, vnm) in vias:
        if vnm == nm:
            continue
        rr = RS.CLR + RS.TRACK_W / 2 + dia / 2 + RS.GRID_PAD
        kill_rect(vx - rr, vy - rr, vx + rr, vy + rr)
    # tracks: keep them, but remember which net each blocking cell belongs to
    owner = {}
    for onm, ss in segs.items():
        if onm == nm:
            continue
        for (sx, sy, ex, ey, lay, hw) in ss:
            if lay != L:
                continue
            rr = RS.CLR + RS.TRACK_W / 2 + hw / 2 + RS.GRID_PAD
            i0 = max(0, int((min(sx, ex) - rr) / STEP) - 1)
            i1 = min(n - 1, int((max(sx, ex) + rr) / STEP) + 1)
            j0 = max(0, int((min(sy, ey) - rr) / STEP) - 1)
            j1 = min(n - 1, int((max(sy, ey) + rr) / STEP) + 1)
            for i in range(i0, i1 + 1):
                x = i * STEP
                base = i * n
                for j in range(j0, j1 + 1):
                    y = j * STEP
                    k = base + j
                    if not ok[k]:
                        continue
                    if RS.seg_rect_dist(sx, sy, ex, ey,
                                        x - 0.01, y - 0.01,
                                        x + 0.01, y + 0.01) < rr:
                        ok[k] = 0
                        owner[k] = onm.split("/")[-1]

    print("free fraction per 1 mm row on In1 (x 0..42):")
    print("   y      mm free   blocker nets at that row")
    for ymm in range(3, 23):
        j = int(round(ymm / STEP))
        row = [ok[i * n + j] for i in range(n)]
        free = sum(row) * STEP
        blk = collections.Counter(owner.get(i * n + j) for i in range(n)
                                  if not ok[i * n + j])
        top = [k for k, _ in blk.most_common(3) if k]
        # longest contiguous free run
        best = run = 0
        runx = bestx = None
        for i in range(n):
            if ok[i * n + j]:
                if run == 0:
                    runx = i * STEP
                run += 1
                if run > best:
                    best = run
                    bestx = runx
            else:
                run = 0
        print("  y=%2d  %5.1f mm  longest run %4.1f mm @x %5.1f  blockers %s"
              % (ymm, free, best * STEP,
                 (bestx or 0), top))
    return 0


if __name__ == "__main__":
    sys.exit(main())