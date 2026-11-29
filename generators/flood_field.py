"""Flood-fill route_short's OWN Field for one net, per layer.

Why: island mode now targets the MIPI lanes but A* still returns "no path", and
the earlier stamped-mask probe only tested In1.Cu. This reproduces the router's
exact blocking (same SEP inflation, same foreign-pad layer filtering, same
escape discs) and reports, per layer, how large the start component is and
whether the goal cell is inside it. That separates "the geometry has no path"
from "the router's field model has a bug".

Usage: python flood_field.py <board> <net>
"""
import sys
import collections

sys.path.insert(0, r"generators")
import pcbnew  # noqa: E402
import route_short as RS  # noqa: E402


def main():
    board_path, net = sys.argv[1], sys.argv[2]
    b, pads, pad_rect, other_rect, segs, vias = RS.load(board_path)
    nm = [k for k in pads if k.split("/")[-1] == net]
    if not nm:
        print("net %s not found" % net)
        return 1
    nm = nm[0]
    pl = pads[nm]
    print("%s pads %d" % (nm.split("/")[-1], len(pl)))
    if len(pl) != 2:
        return 1
    (ra, na, ax, ay, als), (rc, nc, cx, cy, cls) = pl[0], pl[1]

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
    for L in RS.SIGNAL_LAYERS:
        field.block_edge(L, RS.EDGE + RS.TRACK_W / 2)
    SEP = RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD
    for (hx, hy, hr) in holes:
        field.block_via(hx, hy, hr + RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)
    for L in RS.SIGNAL_LAYERS:
        for (r, onm, ocu) in other_rect:
            if onm == nm or L not in ocu:
                continue
            field.block_rect(L, r[0], r[1], r[2], r[3], SEP)
            field.block_via_rect(r[0], r[1], r[2], r[3],
                                 RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)
        for onm, ss in segs.items():
            if onm == nm:
                continue
            for (sx, sy, ex, ey, lay, hw) in ss:
                if lay != L:
                    continue
                field.block_seg(L, sx, sy, ex, ey,
                                RS.CLR + RS.TRACK_W / 2 + hw / 2 + RS.GRID_PAD)
                field.block_via_seg(sx, sy, ex, ey,
                                    RS.VIA_DIA / 2 + RS.CLR + hw / 2 + RS.GRID_PAD)
        for (vx, vy, dia, vnm) in vias:
            if vnm == nm:
                continue
            field.block_disc(L, vx, vy, RS.CLR + RS.TRACK_W / 2 + dia / 2 + RS.GRID_PAD)
            field.block_via(vx, vy, dia / 2 + RS.VIA_DIA / 2 + RS.CLR + RS.GRID_PAD)

    si, sj = field.ij(ax, ay)
    gi, gj = field.ij(cx, cy)
    hard = {L: [(r[0] - RS.CLR - RS.TRACK_W / 2 - RS.GRID_PAD,
                 r[1] - RS.CLR - RS.TRACK_W / 2 - RS.GRID_PAD,
                 r[2] + RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD,
                 r[3] + RS.CLR + RS.TRACK_W / 2 + RS.GRID_PAD)
                for (r, onm, cu) in other_rect if onm != nm and L in cu]
            for L in RS.SIGNAL_LAYERS}
    for L in RS.SIGNAL_LAYERS:
        field.ok[L][si * field.n + sj] = 1
        field.ok[L][gi * field.n + gj] = 1
        field.unblock_disc(L, ax, ay, RS.ESCAPE_R, keep=hard[L])
        field.unblock_disc(L, cx, cy, RS.ESCAPE_R, keep=hard[L])

    print("start cell (%d,%d)  goal cell (%d,%d)" % (si, sj, gi, gj))
    for L in RS.SIGNAL_LAYERS:
        name = {pcbnew.F_Cu: "F.Cu", pcbnew.In1_Cu: "In1", pcbnew.B_Cu: "B.Cu"}[L]
        free = field.ok[L].count(1)
        print("  %-5s free cells %6d of %d ; start free %s ; goal free %s"
              % (name, free, field.n * field.n,
                 bool(field.ok[L][si * field.n + sj]),
                 bool(field.ok[L][gi * field.n + gj])))
        # flood on this single layer
        if not field.ok[L][si * field.n + sj]:
            continue
        seen = bytearray(field.n * field.n)
        seen[si * field.n + sj] = 1
        q = collections.deque([(si, sj)])
        cnt = 1
        while q:
            i, j = q.popleft()
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ni, nj = i + di, j + dj
                if ni < 0 or nj < 0 or ni >= field.n or nj >= field.n:
                    continue
                k = ni * field.n + nj
                if seen[k] or not field.ok[L][k]:
                    continue
                seen[k] = 1
                cnt += 1
                q.append((ni, nj))
        print("        start component %d cells ; goal in it %s"
              % (cnt, bool(seen[gi * field.n + gj])))
    return 0


if __name__ == "__main__":
    sys.exit(main())