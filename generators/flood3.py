"""Is the 3-layer graph connected from the DSI ball to the connector finger?

The single-layer floods proved the two islands are DISJOINT on In1 (35 805 cells
at the ball, 12 467 at the finger) and on F.Cu (29 vs 6 140), so any real route
must change layers between them. `route_short.astar` searches exactly that
3-layer graph and returns None, but "A* found nothing" is only meaningful if the
graph really is disconnected -- A* can fail for reasons other than that.

This floods the FULL 3-layer state space (same free masks, same via mask, same
escape discs as the router) and reports whether any state at the goal is
reachable. If it is not, the answer is measured: the copper on In1 currently
severs the corridor, because 409 In1 signal segments (DDR_RZQ 63, PDM_CLK 58,
I2C1_SCL 51, ...) were left there by earlier router passes on a layer that is
also a power plane.

Usage: python flood3.py <board> <net> [--micro]
"""
import sys
import collections

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_short as RS  # noqa: E402


def main():
    board_path, net = sys.argv[1], sys.argv[2]
    if "--micro" in sys.argv:
        RS.VIA_DIA, RS.VIA_DRILL = 0.20, 0.10

    b, pads, pad_rect, other_rect, segs, vias = RS.load(board_path)
    nm = [k for k in pads if k.split("/")[-1] == net][0]
    (ra, na, ax, ay, als) = pads[nm][0]
    (rc, nc, cx, cy, cls) = pads[nm][1]

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / RS.MM, pos.y / RS.MM,
                              (p.GetDrillSize().x / RS.MM) / 2.0))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0))

    f = RS.Field()
    f.clear()
    SEP = RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD
    for (hx, hy, hr) in holes:
        f.block_via(hx, hy, hr + RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)
    for L in RS.SIGNAL_LAYERS:
        f.block_edge(L, RS.EDGE + RS.TRACK_W / 2)
        for (r, onm, ocu) in other_rect:
            if onm == nm or L not in ocu:
                continue
            f.block_rect(L, r[0], r[1], r[2], r[3], SEP)
            f.block_via_rect(r[0], r[1], r[2], r[3],
                             RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)
        for onm, ss in segs.items():
            if onm == nm:
                continue
            for (sx, sy, ex, ey, lay, hw) in ss:
                if lay != L:
                    continue
                f.block_seg(L, sx, sy, ex, ey,
                            RS.CLR + RS.TRACK_W / 2 + hw / 2 + RS.GRID_PAD)
                f.block_via_seg(sx, sy, ex, ey,
                                RS.VIA_DIA / 2 + RS.CLR + hw / 2 + RS.GRID_PAD)
        for (vx, vy, dia, vnm) in vias:
            if vnm == nm:
                continue
            f.block_disc(L, vx, vy, RS.CLR + RS.TRACK_W / 2 + dia / 2 + RS.GRID_PAD)
            f.block_via(vx, vy, dia / 2 + RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)

    si, sj = f.ij(ax, ay)
    gi, gj = f.ij(cx, cy)
    hard = {L: [(r[0] - SEP, r[1] - SEP, r[2] + SEP, r[3] + SEP)
                for (r, onm, cu) in other_rect if onm != nm and L in cu]
            for L in RS.SIGNAL_LAYERS}
    for L in RS.SIGNAL_LAYERS:
        f.ok[L][si * f.n + sj] = 1
        f.ok[L][gi * f.n + gj] = 1
        f.unblock_disc(L, ax, ay, RS.ESCAPE_R, keep=hard[L])
        f.unblock_disc(L, cx, cy, RS.ESCAPE_R, keep=hard[L])

    n = f.n
    start = [(L, si, sj) for L in RS.SIGNAL_LAYERS if f.ok[L][si * n + sj]]
    goals = {(L, gi, gj) for L in RS.SIGNAL_LAYERS}
    seen = set(start)
    q = collections.deque(start)
    layers = tuple(RS.SIGNAL_LAYERS)
    while q:
        L, i, j = q.popleft()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + di, j + dj
            if not f.ok[L][ni * n + nj]:
                continue
            st = (L, ni, nj)
            if st not in seen:
                seen.add(st)
                q.append(st)
        if f.via_ok[i * n + j]:
            for L2 in layers:
                if L2 == L:
                    continue
                st = (L2, i, j)
                if st not in seen and f.ok[L2][i * n + j]:
                    seen.add(st)
                    q.append(st)

    hit = [g for g in goals if g in seen]
    per = collections.Counter(L for (L, _, _) in seen)
    names = {pcbnew.F_Cu: "F.Cu", pcbnew.In1_Cu: "In1", pcbnew.B_Cu: "B.Cu"}
    print("%s  via %s/%.2f mm" % (net, RS.VIA_DIA, RS.VIA_DRILL))
    print("  reachable states %d  %s" % (len(seen),
                                         {names[k]: v for k, v in per.items()}))
    print("  start states %d, goal reachable: %s"
          % (len(start), bool(hit) or str(hit)))
    if not hit:
        print("  VERDICT: the 3-layer graph is DISCONNECTED for this net")
    return 0 if hit else 1


if __name__ == "__main__":
    sys.exit(main())