"""What exactly walls off the SoC side of In1 from the connector side?

The flood fill shows a 35 805-cell start component that never reaches the
connector, and `open_channel.py` shows a 1.2 mm band at x 15.1..16.3 with ZERO
vias crossing it. So the wall is not vias. This tool floods from the ball and
then reports, for every blocked cell on the component's growing edge, WHICH
record blocks it -- pad, track or via -- grouped by net and sorted. That is the
only way to know whether the wall can be moved at all.

Usage: python wall_report.py <board> <net> [--layer In1]
"""
import sys
import collections

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_short as RS  # noqa: E402


def main():
    board_path, net = sys.argv[1], sys.argv[2]
    layer = pcbnew.In1_Cu
    if "--layer" in sys.argv:
        layer = {"F.Cu": pcbnew.F_Cu, "In1": pcbnew.In1_Cu,
                 "B.Cu": pcbnew.B_Cu}[sys.argv[sys.argv.index("--layer") + 1]]

    b, pads, pad_rect, other_rect, segs, vias = RS.load(board_path)
    nm = [k for k in pads if k.split("/")[-1] == net][0]
    pl = pads[nm]
    (ra, na, ax, ay, als) = pl[0]
    (rc, nc, cx, cy, cls) = pl[1]

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / RS.MM, pos.y / RS.MM,
                              (p.GetDrillSize().x / RS.MM) / 2.0))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0))

    field = RS.Field()
    field.clear()
    field.block_edge(layer, RS.EDGE + RS.TRACK_W / 2)
    SEP = RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD
    for (hx, hy, hr) in holes:
        field.block_via(hx, hy, hr + RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)
    for (r, onm, ocu) in other_rect:
        if onm == nm or layer not in ocu:
            continue
        field.block_rect(layer, r[0], r[1], r[2], r[3], SEP)
    for onm, ss in segs.items():
        if onm == nm:
            continue
        for (sx, sy, ex, ey, lay, hw) in ss:
            if lay != layer:
                continue
            field.block_seg(layer, sx, sy, ex, ey,
                            RS.CLR + RS.TRACK_W / 2 + hw / 2 + RS.GRID_PAD)

    si, sj = field.ij(ax, ay)
    hard = [(r[0] - SEP, r[1] - SEP, r[2] + SEP, r[3] + SEP)
            for (r, onm, cu) in other_rect if onm != nm and layer in cu]
    field.ok[layer][si * field.n + sj] = 1
    field.unblock_disc(layer, ax, ay, RS.ESCAPE_R, keep=hard)

    n = field.n
    ok = field.ok[layer]
    seen = bytearray(n * n)
    seen[si * n + sj] = 1
    q = collections.deque([(si, sj)])
    xs, ys = [si], [sj]
    edge = []
    while q:
        i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + di, j + dj
            if ni < 0 or nj < 0 or ni >= n or nj >= n:
                continue
            k = ni * n + nj
            if seen[k]:
                continue
            if ok[k]:
                seen[k] = 1
                xs.append(ni)
                ys.append(nj)
                q.append((ni, nj))
            else:
                edge.append((ni, nj))
    print("component %d cells, bbox x %.2f..%.2f  y %.2f..%.2f"
          % (len(xs), min(xs) * RS.GRID, max(xs) * RS.GRID,
             min(ys) * RS.GRID, max(ys) * RS.GRID))
    print("goal at (%.2f, %.2f)" % (cx, cy))

    # classify the blocking edge cells
    tally = collections.Counter()
    detail = {}
    seenedge = set()
    for (i, j) in edge:
        if (i, j) in seenedge:
            continue
        seenedge.add((i, j))
        x, y = i * RS.GRID, j * RS.GRID
        why = None
        for (r, onm, cu) in other_rect:
            if onm == nm or layer not in cu:
                continue
            g = SEP
            if r[0] - g <= x <= r[2] + g and r[1] - g <= y <= r[3] + g:
                why = "pad:" + onm.split("/")[-1]
                break
        if why is None:
            for onm, ss in segs.items():
                if onm == nm:
                    continue
                for (sx, sy, ex, ey, lay, hw) in ss:
                    if lay != layer:
                        continue
                    if RS.seg_rect_dist(sx, sy, ex, ey, x - 0.05, y - 0.05,
                                        x + 0.05, y + 0.05) < RS.CLR + RS.TRACK_W / 2 + hw / 2:
                        why = "track:" + onm.split("/")[-1]
                        break
                if why:
                    break
        if why is None:
            for (vx, vy, dia, vnm) in vias:
                if vnm == nm:
                    continue
                if ((x - vx) ** 2 + (y - vy) ** 2) ** 0.5 < RS.CLR + RS.TRACK_W / 2 + dia / 2 + RS.GRID_PAD:
                    why = "via:" + vnm.split("/")[-1]
                    break
        if why is None:
            why = "edge/other"
        tally[why.split(":")[0]] += 1
        detail.setdefault(why, []).append((round(x, 2), round(y, 2)))
    print("\nblocking edge cells by kind:", dict(tally))
    print("\ntop blockers:")
    for why, pts in sorted(detail.items(), key=lambda kv: -len(kv[1]))[:12]:
        ys_ = [p[1] for p in pts]
        print("  %-34s %4d cells  y %.2f..%.2f"
              % (why, len(pts), min(ys_), max(ys_)))
    return 0


if __name__ == "__main__":
    sys.exit(main())