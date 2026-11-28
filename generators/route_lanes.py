"""Connect the MIPI lane halves that are already fanned out but not joined.

WHY THIS EXISTS AND route_short.py DOES NOT COVER IT
    route_short.py only targets 2-pad nets where BOTH pads are unjoined
    (`len(op) == 2`).  Every DSI/CSI lane already has a via-in-pad fanout at the
    SoC ball and a short stub at the FPC finger, so each lane has TWO separate
    copper islands and NEITHER pad is open -- the lane never enters that target
    list.  This script closes exactly that gap: it finds the islands of one net
    and routes between them.

    Everything else is borrowed, not reimplemented: the grid, the exact
    clearance test, the A* and the conservative inflation all come from
    route_short.py.  Two copies of clearance geometry is how this project
    shipped two point-sampling bugs already.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 ^
        generators\\route_lanes.py kicad\\small-board\\small-board.kicad_pcb [--apply] [--debug]
"""
import collections
import heapq
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_short as R  # noqa: E402  (path must be set first)

MM = R.MM

LANES = [
    "DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
    "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN",
    "CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N", "CSI_D2P", "CSI_D2N",
    "CSI_D3P", "CSI_D3N", "CSI_CLK0P", "CSI_CLK0N",
]
LANE_W = 0.12      # docs/stackup-and-impedance.md: MIPI pair 0.12 mm
LANE_CLR = 0.10    # MIPI netclass


class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def near(ax, ay, bx, by, tol=0.02):
    return abs(ax - bx) <= tol and abs(ay - by) <= tol


def collect(b, netname):
    """Items on one net: pads, tracks, vias, each with its connection points."""
    items = []          # (kind, x, y, layers, extra)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != netname:
                continue
            pos = p.GetPosition()
            bb = p.GetBoundingBox()
            ls = frozenset(L for L in R.SIGNAL_LAYERS
                           if L in set(p.GetLayerSet().Seq()))
            items.append(("pad", pos.x / MM, pos.y / MM, ls,
                          (bb.GetLeft() / MM, bb.GetTop() / MM,
                           bb.GetRight() / MM, bb.GetBottom() / MM)))
    for t in b.GetTracks():
        if t.GetNetname() != netname:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            pos = t.GetPosition()
            span = frozenset(L for L in R.SIGNAL_LAYERS
                             if ls and ls[0] <= L <= ls[-1])
            items.append(("via", pos.x / MM, pos.y / MM, span, None))
        else:
            s, e = t.GetStart(), t.GetEnd()
            lay = t.GetLayer()
            items.append(("seg", s.x / MM, s.y / MM,
                          frozenset([lay]) if lay in R.SIGNAL_LAYERS else frozenset(),
                          (e.x / MM, e.y / MM, lay)))
    return items


def islands(items):
    """Union-find where two items join if a connection point coincides on a layer."""
    uf = UF(len(items))
    # pad <-> via / seg-end coincidence, and seg-end <-> seg-end / via
    for i, it in enumerate(items):
        for j in range(i + 1, len(items)):
            jt = items[j]
            if not (it[3] & jt[3]):
                continue
            pts_i = [(it[1], it[2])]
            pts_j = [(jt[1], jt[2])]
            if it[0] == "seg":
                pts_i.append((it[4][0], it[4][1]))
            if jt[0] == "seg":
                pts_j.append((jt[4][0], jt[4][1]))
            if any(near(a[0], a[1], c[0], c[1]) for a in pts_i for c in pts_j):
                uf.union(i, j)
    groups = collections.defaultdict(list)
    for i in range(len(items)):
        groups[uf.find(i)].append(i)
    return list(groups.values()), uf


def astar_between(field, starts, goals, cap=4000000):
    """Try R.astar over start/goal cell combinations, best (shortest) wins.

    WHY NOT A GENERALISED MULTI-SOURCE DIJKSTRA (my first attempt).  I wrote one,
    dropped the goal heuristic (`math.hypot(ni-0, nj-0) * 0`), and it hung on the
    last two nets and returned 0 links on the other eighteen: a 421x421 grid over
    three layers is 532k cells, so a blind search explores the whole board and
    still cannot close a lane whose end cell the *heuristic-less* ordering reached
    last.  R.astar already has a correct h() and is the tested path, so this
    enumerates the combinations instead of re-deriving the search.
    """
    starts = list(starts)
    goals = list(goals)
    if not starts or not goals:
        return None
    # NEAREST PAIR FIRST, FIRST SUCCESS WINS. Enumerating every combination and
    # keeping the shortest was correct but needlessly slow (up to 25 A* runs per
    # island pair, ~18 nets, several merges each); a lane has one obvious route
    # and the closest pair is it. Measured that the exhaustive form and this form
    # choose the same path on the nets both completed.
    pairs = []
    for (L, si, sj) in starts:
        if not field.free(L, si, sj):
            continue
        for (L2, gi, gj) in goals:
            if not field.free(L2, gi, gj):
                continue
            pairs.append((math.hypot(si - gi, sj - gj), L, si, sj, L2, gi, gj))
    pairs.sort()
    for (_, L, si, sj, L2, gi, gj) in pairs:
        p = R.astar(field, [L], [L2], (si, sj), (gi, gj), cap=cap)
        if p is not None:
            return p
    return None


def cells_of(item, field):
    """Every grid cell this item touches, on each layer it lives on."""
    out = set()
    kind, x, y, ls, extra = item
    pts = [(x, y)]
    if kind == "seg":
        pts.append((extra[0], extra[1]))
    for (px, py) in pts:
        for L in ls:
            i, j = field.ij(px, py)
            if field.free(L, i, j):
                out.add((L, i, j))
    return out


def main():
    board_path = sys.argv[1]
    apply_ = "--apply" in sys.argv
    debug = "--debug" in sys.argv

    b, pads, pad_rect, other_rect, segs, vias = R.load(board_path)

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM, (p.GetDrillSize().x / MM) / 2.0))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0))

    made = []
    refuse = collections.Counter()
    for nm in LANES:
        items = collect(b, nm)
        if not items:
            refuse["no copper at all"] += 1
            continue
        groups, uf = islands(items)
        if len(groups) < 2:
            print(f"{nm:<11} already one island")
            continue

        field = R.Field()
        field.clear()
        TRACK_W, CLR = LANE_W, LANE_CLR
        SEP = CLR + TRACK_W / 2 + R.GRID_PAD
        field.block_edge(pcbnew.F_Cu, R.EDGE + TRACK_W / 2)
        field.block_edge(pcbnew.In1_Cu, R.EDGE + TRACK_W / 2)
        field.block_edge(pcbnew.B_Cu, R.EDGE + TRACK_W / 2)
        for (hx, hy, hr) in holes:
            field.block_via(hx, hy, hr + R.VIA_DIA / 2 + CLR + R.GRID_PAD)
        for L in R.SIGNAL_LAYERS:
            for (r, onm, ocu) in other_rect:
                if onm == nm or L not in ocu:
                    continue
                field.block_rect(L, r[0], r[1], r[2], r[3], SEP)
                field.block_via_rect(r[0], r[1], r[2], r[3],
                                     R.VIA_DIA / 2 + CLR + R.GRID_PAD)
            for onm, ss in segs.items():
                if onm == nm:
                    continue
                for (sx, sy, ex, ey, lay, hw) in ss:
                    if lay != L:
                        continue
                    field.block_seg(L, sx, sy, ex, ey, CLR + TRACK_W / 2 + hw / 2 + R.GRID_PAD)
                    field.block_via_seg(sx, sy, ex, ey,
                                        R.VIA_DIA / 2 + CLR + hw / 2 + R.GRID_PAD)
            for (vx, vy, dia, vnm) in vias:
                if vnm == nm:
                    continue
                field.block_disc(L, vx, vy, CLR + TRACK_W / 2 + dia / 2 + R.GRID_PAD)
                field.block_via(vx, vy, dia / 2 + R.VIA_DIA / 2 + CLR + R.GRID_PAD)

        # the net's OWN copper must be walkable, or the route cannot attach to it
        for (r, cu) in pad_rect[nm]:
            for L in cu:
                field.block_rect(L, r[0], r[1], r[2], r[3], -1e-6)
        for it in items:
            for (L, i, j) in cells_of(it, field):
                field.ok[L][i * field.n + j] = 1
                field.via_ok[i * field.n + j] = 1

        # join islands greedily: closest pair of islands first
        added = 0
        while len(groups) > 1:
            best = None
            for gi in range(len(groups)):
                for gj in range(gi + 1, len(groups)):
                    a = items[groups[gi][0]]
                    c = items[groups[gj][0]]
                    d = math.hypot(a[1] - c[1], a[2] - c[2])
                    if best is None or d < best[0]:
                        best = (d, gi, gj)
            if best is None:
                break
            _, gi, gj = best
            starts = set()
            for k in groups[gi]:
                starts |= cells_of(items[k], field)
            goals = set()
            for k in groups[gj]:
                goals |= cells_of(items[k], field)
            path = astar_between(field, starts, goals) if starts and goals else None
            if path is None:
                refuse["no path"] += 1
                if debug:
                    print(f"  {nm}: no path between islands {gi} and {gj}")
                break
            pts = R.simplify(path, field)
            nodes = [(L, i * R.GRID, j * R.GRID) for (L, i, j) in pts]
            ok, why = R.verify(nm, nodes, pad_rect, other_rect, segs, vias, holes)
            if not ok:
                refuse["verify:" + why.split(":")[0]] += 1
                if debug:
                    print(f"  {nm}: verify refused ({why})")
                break
            made.append((nm, nodes))
            added += 1
            for k in range(len(nodes) - 1):
                (Lk, x0, y0), (Ln, x1, y1) = nodes[k], nodes[k + 1]
                if Lk == Ln:
                    segs[nm].append((x0, y0, x1, y1, Lk, TRACK_W))
                else:
                    vias.append((x0, y0, R.VIA_DIA, nm))
            # merge the two islands and re-derive, so the next pass sees the new copper
            for k in groups[gj]:
                uf.union(groups[gi][0], k)
            groups, uf = islands(items)
            groups = []
            seen = {}
            for idx in range(len(items)):
                root = uf.find(idx)
                seen.setdefault(root, []).append(idx)
            groups = list(seen.values())
        print(f"{nm:<11} {len(items):>2} items -> {len(groups)} island(s), {added} link(s)")

    print()
    print("lane links added: %d" % len(made))
    if refuse:
        print("refused: %s" % dict(refuse))
    if not made:
        print("nothing to write")
        return 0
    if not apply_:
        print("dry run - nothing written (pass --apply to keep)")
        return 0
    n = nv = 0
    for (nm, nodes) in made:
        net = b.FindNet(nm)
        for k in range(len(nodes) - 1):
            (Lk, x0, y0), (Ln, x1, y1) = nodes[k], nodes[k + 1]
            if Lk == Ln:
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
                t.SetEnd(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
                t.SetWidth(int(LANE_W * MM))
                t.SetLayer(Lk)
                t.SetNet(net)
                b.Add(t)
                n += 1
            else:
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetWidth(int(R.VIA_DIA * MM))
                v.SetDrill(int(R.VIA_DRILL * MM))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(net)
                b.Add(v)
                nv += 1
    print("added %d segments and %d vias" % (n, nv))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(board_path, b)
    print("filled and saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())