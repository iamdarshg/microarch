"""Find what separates the two In1 islands between the FPC finger and the SoC ball.

Measured: on In1 the finger-side component is x 0.40..41.70, y 0.40..10.60 and the
SoC-side component is x 0.40..21.60, y 8.20..41.70. They overlap in y 8.20..10.60, so
the separator is not a horizontal band. This tool names the individual objects that
form the boundary, which is what a hand-route has to move.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew

import route_short as R

MM = 1000000.0
CELL = 0.05


def flood(f, L, sx, sy):
    """Flood from the nearest free cell to (sx, sy).

    The exact endpoint cell is often blocked -- it sits inside the ring of the DSI
    fanout vias, or under the finger stub -- so searching from the endpoint itself
    reports "blocked" and hides the real question. Snapping to the nearest free
    cell within 0.6 mm asks what the geometry actually allows.
    """
    n = f.n
    si, sj = f.ij(sx, sy)
    if not f.ok[L][si * n + sj]:
        best = None
        rad = int(round(0.60 / R.GRID))
        for di in range(-rad, rad + 1):
            for dj in range(-rad, rad + 1):
                a, b = si + di, sj + dj
                if a < 1 or b < 1 or a >= n - 1 or b >= n - 1:
                    continue
                if not f.ok[L][a * n + b]:
                    continue
                d = di * di + dj * dj
                if best is None or d < best[0]:
                    best = (d, a, b)
        if best is None:
            return None, None
        si, sj = best[1], best[2]
    seen = bytearray(n * n)
    st = [si * n + sj]
    seen[si * n + sj] = 1
    while st:
        q = st.pop()
        i, j = divmod(q, n)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                a, b = i + di, j + dj
                if a < 0 or b < 0 or a >= n or b >= n:
                    continue
                k = a * n + b
                if seen[k] or not f.ok[L][k]:
                    continue
                seen[k] = 1
                st.append(k)
    return seen, (si * R.GRID, sj * R.GRID)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "kicad/small-board/small-board.kicad_pcb"
    b, pads, pad_rect, other_rect, segs, vias = R.load(path)
    n = R.Field().n

    f = R.Field()
    L = pcbnew.In1_Cu
    f.block_edge(L, R.EDGE + R.TRACK_W / 2)
    SEP = R.CLR + R.TRACK_W / 2 + R.GRID_PAD
    for (r, onm, cu) in other_rect:
        if L in cu:
            f.block_rect(L, r[0], r[1], r[2], r[3], SEP)
    for onm, ss in segs.items():
        for (ax, ay, bx, by, lay, hw) in ss:
            if lay != L:
                continue
            f.block_seg(L, ax, ay, bx, by, R.CLR + R.TRACK_W / 2 + hw / 2 + R.GRID_PAD)
    for (vx, vy, dia, vnm) in vias:
        f.block_disc(L, vx, vy, R.CLR + R.TRACK_W / 2 + dia / 2 + R.GRID_PAD)

    A, a_at = flood(f, L, 7.20, 2.018)      # finger side
    B, b_at = flood(f, L, 7.47, 20.47)      # SoC side
    if A is None or B is None:
        print("no free cell within 0.60 mm of an endpoint on In1")
        return 1
    print("finger island %d cells (from %s)" % (sum(A), a_at))
    print("SoC    island %d cells (from %s)" % (sum(B), b_at))

    # every free cell of A that touched a blocked cell, grouped by the object
    # nearest to it -- that object is part of the wall
    touch = collections.Counter()

    def nearest_owner(x, y):
        best = (1e9, "?")
        for (r, onm, cu) in other_rect:
            if L not in cu:
                continue
            d = R.seg_rect_dist(x, y, x, y, r[0], r[1], r[2], r[3])
            if d < best[0]:
                best = (d, "pad " + onm.split("/")[-1])
        for onm, ss in segs.items():
            for (ax, ay, bx, by, lay, hw) in ss:
                if lay != L:
                    continue
                d = R.seg_pt_dist(ax, ay, bx, by, x, y) - hw / 2
                if d < best[0]:
                    best = (d, "track " + onm.split("/")[-1])
        for (vx, vy, dia, vnm) in vias:
            d = ((vx - x) ** 2 + (vy - y) ** 2) ** 0.5 - dia / 2
            if d < best[0]:
                best = (d, "via " + vnm.split("/")[-1])
        return best

    # sample the frontier of A: free cells with a blocked 4-neighbour
    for i in range(1, n - 1):
        for j in range(1, n - 1):
            k = i * n + j
            if not A[k]:
                continue
            if (not f.ok[L][k - 1] or not f.ok[L][k + 1]
                    or not f.ok[L][k - n] or not f.ok[L][k + n]):
                d, who = nearest_owner(i * R.GRID, j * R.GRID)
                if d < 0.30:
                    touch[who] += 1
    print("\nwall objects on the finger island's frontier (nearest, within 0.30 mm):")
    for who, c in touch.most_common(24):
        print("  %5d  %s" % (c, who))

    # where is the narrowest blocked band between the two islands at each x?
    print("\nper-x: does a free column connect A to B?")
    xs = sorted(set(i * R.GRID for i in range(n)))
    for x in (4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 18.0, 20.0):
        i = f.ij(x, 0)[0]
        colA = [j for j in range(n) if A[i * n + j]]
        colB = [j for j in range(n) if B[i * n + j]]
        if not colA or not colB:
            print("  x=%5.1f  A:%d  B:%d" % (x, len(colA), len(colB)))
            continue
        a_hi = max(colA) * R.GRID
        b_lo = min(colB) * R.GRID
        print("  x=%5.1f  A tops at y=%5.2f  B starts at y=%5.2f  gap %.2f mm"
              % (x, a_hi, b_lo, b_lo - a_hi))
    return 0


if __name__ == "__main__":
    sys.exit(main())