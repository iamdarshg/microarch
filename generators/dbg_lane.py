"""Why did route_lanes.py add 0 links? Measure the grid, do not guess.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\dbg_lane.py DSI_D0P
"""
import collections
import sys
import os

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_short as R          # noqa: E402
import route_lanes as L          # noqa: E402

MM = R.MM


def main():
    nm = sys.argv[1] if len(sys.argv) > 1 else "DSI_D0P"
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "kicad", "small-board", "small-board.kicad_pcb")
    b, pads, pad_rect, other_rect, segs, vias = R.load(path)

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM, (p.GetDrillSize().x / MM) / 2.0))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0))

    items = L.collect(b, nm)
    print(f"net {nm}: {len(items)} items")
    for it in items:
        print("  ", it)

    TRACK_W, CLR = L.LANE_W, L.LANE_CLR
    SEP = CLR + TRACK_W / 2 + R.GRID_PAD
    print(f"SEP = {SEP:.4f} mm, GRID_PAD = {R.GRID_PAD:.4f}")

    field = R.Field()
    field.clear()
    for L2 in R.SIGNAL_LAYERS:
        field.block_edge(L2, R.EDGE + TRACK_W / 2)
    for (hx, hy, hr) in holes:
        field.block_via(hx, hy, hr + R.VIA_DIA / 2 + CLR + R.GRID_PAD)
    for LL in R.SIGNAL_LAYERS:
        for (r, onm, ocu) in other_rect:
            if onm == nm or LL not in ocu:
                continue
            field.block_rect(LL, r[0], r[1], r[2], r[3], SEP)
            field.block_via_rect(r[0], r[1], r[2], r[3],
                                 R.VIA_DIA / 2 + CLR + R.GRID_PAD)
        for onm, ss in segs.items():
            if onm == nm:
                continue
            for (sx, sy, ex, ey, lay, hw) in ss:
                if lay != LL:
                    continue
                field.block_seg(LL, sx, sy, ex, ey, CLR + TRACK_W / 2 + hw / 2 + R.GRID_PAD)
                field.block_via_seg(sx, sy, ex, ey,
                                    R.VIA_DIA / 2 + CLR + hw / 2 + R.GRID_PAD)
        for (vx, vy, dia, vnm) in vias:
            if vnm == nm:
                continue
            field.block_disc(LL, vx, vy, CLR + TRACK_W / 2 + dia / 2 + R.GRID_PAD)
            field.block_via(vx, vy, dia / 2 + R.VIA_DIA / 2 + CLR + R.GRID_PAD)

    n = field.n
    for LL in R.SIGNAL_LAYERS:
        free = sum(field.ok[LL])
        print(f"  {R.LAYER_NAME[LL]:<4} free {free}/{n*n} = {100.0*free/(n*n):.1f}%")
    vfree = sum(field.via_ok)
    print(f"  via  free {vfree}/{n*n} = {100.0*vfree/(n*n):.1f}%")

    # the start cells before restoring own copper
    for it in items:
        kind, x, y, ls, extra = it
        for LL in ls:
            i, j = field.ij(x, y)
            print(f"  start-candidate {kind:<3} ({x:.3f},{y:.3f}) "
                  f"{R.LAYER_NAME.get(LL,LL):<4} cell({i},{j}) free={field.ok[LL][i*n+j]}")

    # restore own copper, as the router does
    for (r, cu) in pad_rect[nm]:
        for LL in cu:
            field.block_rect(LL, r[0], r[1], r[2], r[3], -1e-6)
    for it in items:
        for (LL, i, j) in L.cells_of(it, field):
            field.ok[LL][i * n + j] = 1
            field.via_ok[i * n + j] = 1

    # flood fill from the SoC-side via on In1 and report which islands are reached
    start = None
    for it in items:
        if it[0] == "via":
            start = (it[1], it[2])
    if start:
        for LL in R.SIGNAL_LAYERS:
            si, sj = field.ij(*start)
            if not field.free(LL, si, sj):
                print(f"  flood {R.LAYER_NAME[LL]}: start cell blocked")
                continue
            seen = {(si, sj)}
            stack = [(si, sj)]
            while stack:
                i, j = stack.pop()
                for di in (-1, 0, 1):
                    for dj in (-1, 0, 1):
                        ni, nj = i + di, j + dj
                        if (ni, nj) in seen:
                            continue
                        if not field.free(LL, ni, nj):
                            continue
                        seen.add((ni, nj))
                        stack.append((ni, nj))
            print(f"  flood {R.LAYER_NAME[LL]}: {len(seen)} cells reachable")
            for it in items:
                if it[0] == "pad":
                    pi, pj = field.ij(it[1], it[2])
                    hit = (pi, pj) in seen
                    print(f"      pad ({it[1]:.2f},{it[2]:.2f}) cell free="
                          f"{field.free(LL, pi, pj)} reachable={hit}")


if __name__ == "__main__":
    main()