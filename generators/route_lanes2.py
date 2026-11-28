"""Join each MIPI lane's two copper islands with one In1.Cu track plus a
via-in-pad at the connector end.

WHY THIS SHAPE AND NOT A GENERAL ROUTE
    Measured on this board (generators/dbg_lane.py DSI_D0P): In1.Cu is 80.9 %
    free with 143 406 cells reachable from the SoC-side fanout via, and BOTH the
    SoC pad and the FPC finger land inside that region.  F.Cu is 29.8 % free and
    partitions into islands, B.Cu 32.4 %, and only 10.3 % of the board can take a
    through via.  So the lanes do not need a 3-layer search at all: they need one
    track on In1 from the existing fanout via to a via placed in the FPC pad.

    This replaces two wrong attempts, both recorded here because each looked
    plausible:
      1. A 3-layer multi-source Dijkstra.  Blind (I had dropped the goal
         heuristic), 532k cells, hung on the last two nets and closed 0 of 20.
      2. Restricting the general A* to same-layer start/goal pairs.  That
         rejects every real lane, because the SoC side is on In1 after the
         fanout while the connector finger is on F.Cu.
    What the exact verifier then caught in attempt 3 was the real defect: the
    path ended at a GRID CELL, not at the pad centre, so a "connected" lane would
    have stopped up to 0.07 mm short of its pad -- visually routed, electrically
    open.  Ends are now snapped to the true item coordinates and the exact
    clearance test runs on the snapped polyline.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 ^
        generators\\route_lanes2.py kicad\\small-board\\small-board.kicad_pcb [--apply] [--debug]
"""
import collections
import heapq
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_short as R          # noqa: E402

MM = R.MM
GRID = 0.10
LANE_W = 0.12          # docs/stackup-and-impedance.md: MIPI VERTICAL 0.12 / 0.15
LANE_CLR = 0.10        # MIPI netclass clearance
MICRO_DIA = 0.20       # via-in-pad at the FPC finger: 0.20 dia fits a 0.50 pitch
MICRO_DRILL = 0.10
ROUTE_LAYER = pcbnew.In1_Cu

LANES = [
    "DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
    "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN",
    "CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N", "CSI_D2P", "CSI_D2N",
    "CSI_D3P", "CSI_D3N", "CSI_CLK0P", "CSI_CLK0N",
]


# ------------------------------------------------------------------ 2D grid
class Grid2D:
    """One layer, 0.1 mm cells, conservative inflation (same rule as R.Field)."""

    def __init__(self, size_mm):
        self.n = int(math.ceil(size_mm / GRID)) + 1
        self.ok = bytearray(b"\x01" * (self.n * self.n))
        # Congestion: how many already-routed lanes have passed near this cell.
        # Without it the first lane takes the SHORTEST path, which is the middle
        # of the corridor, and splits the remaining free space into two strips
        # narrower than 0.32 mm -- measured as 1 of 20 lanes routed once the
        # router saw its own output, while the corridor itself is 6.40 mm of
        # free width at every row (generators/corridor.py).  A cost term makes
        # the second lane prefer the edge of the already-used channel.
        self.cong = bytearray(self.n * self.n)

    def xy(self, i, j):
        return i * GRID, j * GRID

    def ij(self, x, y):
        return int(round(x / GRID)), int(round(y / GRID))

    def free(self, i, j):
        return 0 <= i < self.n and 0 <= j < self.n and self.ok[i * self.n + j]

    def block_rect(self, x0, y0, x1, y1, grow):
        i0 = max(0, int((x0 - grow) / GRID))
        i1 = min(self.n - 1, int((x1 + grow) / GRID) + 1)
        j0 = max(0, int((y0 - grow) / GRID))
        j1 = min(self.n - 1, int((y1 + grow) / GRID) + 1)
        for i in range(i0, i1 + 1):
            base = i * self.n
            for j in range(j0, j1 + 1):
                self.ok[base + j] = 0

    def block_seg(self, ax, ay, bx, by, r):
        i0 = max(0, int((min(ax, bx) - r) / GRID))
        i1 = min(self.n - 1, int((max(ax, bx) + r) / GRID) + 1)
        j0 = max(0, int((min(ay, by) - r) / GRID))
        j1 = min(self.n - 1, int((max(ay, by) + r) / GRID) + 1)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                x, y = self.xy(i, j)
                if R.seg_pt_dist(ax, ay, bx, by, x, y) <= r:
                    self.ok[i * self.n + j] = 0

    def mark_congested(self, ax, ay, bx, by, r):
        """Record that a lane runs here; neighbours become more expensive."""
        i0 = max(0, int((min(ax, bx) - r) / GRID))
        i1 = min(self.n - 1, int((max(ax, bx) + r) / GRID) + 1)
        j0 = max(0, int((min(ay, by) - r) / GRID))
        j1 = min(self.n - 1, int((max(ay, by) + r) / GRID) + 1)
        for i in range(i0, i1 + 1):
            base = i * self.n
            for j in range(j0, j1 + 1):
                x, y = self.xy(i, j)
                if R.seg_pt_dist(ax, ay, bx, by, x, y) <= r:
                    if self.cong[base + j] < 255:
                        self.cong[base + j] += 1

    def unblock(self, x, y):
        i, j = self.ij(x, y)
        if 0 <= i < self.n and 0 <= j < self.n:
            self.ok[i * self.n + j] = 1

    def unblock_disc(self, cx, cy, r, keep=()):
        """Free a disc, EXCEPT cells inside any rectangle in `keep`.

        The `keep` guard is not optional: unblocking a foreign pad as a side
        effect is a short circuit, and route_short.py measured exactly that as
        13 verify refusals in one run.
        """
        i0 = max(0, int((cx - r) / GRID))
        i1 = min(self.n - 1, int((cx + r) / GRID) + 1)
        j0 = max(0, int((cy - r) / GRID))
        j1 = min(self.n - 1, int((cy + r) / GRID) + 1)
        r2 = r * r
        for i in range(i0, i1 + 1):
            x = i * GRID
            dx = x - cx
            base = i * self.n
            for j in range(j0, j1 + 1):
                y = j * GRID
                dy = y - cy
                if dx * dx + dy * dy > r2:
                    continue
                blocked = False
                for (kx0, ky0, kx1, ky1) in keep:
                    if kx0 <= x <= kx1 and ky0 <= y <= ky1:
                        blocked = True
                        break
                if not blocked:
                    self.ok[base + j] = 1


def astar2d(g, start, goal, cap=3000000):
    si, sj = start
    gi, gj = goal
    if not g.free(si, sj) or not g.free(gi, gj):
        return None
    openq = [(math.hypot(si - gi, sj - gj), 0.0, si, sj)]
    gsc = {(si, sj): 0.0}
    came = {}
    seen = 0
    while openq:
        _, g0, i, j = heapq.heappop(openq)
        if (i, j) == (gi, gj):
            path = [(i, j)]
            cur = (i, j)
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return path
        seen += 1
        if seen > cap:
            return None
        if g0 > gsc.get((i, j), 1e18):
            continue
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = i + di, j + dj
                if not g.free(ni, nj):
                    continue
                # a diagonal must not clip a blocked orthogonal neighbour
                if di and dj and not (g.free(i + di, j) and g.free(i, j + dj)):
                    continue
                ng = g0 + (1.41421356 if (di and dj) else 1.0)
                # congestion surcharge: a cell one lane-width from an existing
                # lane costs more, so parallel lanes pack instead of crossing.
                # 3.0 is ~3 cells of detour per congested step, enough to push
                # the path sideways but not enough to send it 20 mm around.
                if g.cong[ni * g.n + nj]:
                    ng += 3.0 * min(3, g.cong[ni * g.n + nj])
                if ng < gsc.get((ni, nj), 1e18):
                    gsc[(ni, nj)] = ng
                    came[(ni, nj)] = (i, j)
                    heapq.heappush(openq, (ng + math.hypot(ni - gi, nj - gj), ng, ni, nj))
    return None


def astar2d_goalset(g, start, goal_cells, cap=3000000):
    """A* from one cell to ANY cell in goal_cells.

    A single-cell goal is wrong for a via-in-pad: the terminal via may go
    anywhere along a 0.300 x 1.300 mm finger, and pinning it to the centre cell
    left that cell walled in by the inflated blocked field -- measured as 17 of
    20 lanes reporting "no In1 path" although In1 is 80.9 % free.
    """
    si, sj = start
    if not g.free(si, sj):
        return None

    def h(i, j):
        # distance to the nearest goal cell; cheap because the set is a rectangle
        return min(math.hypot(i - gi, j - gj) for (gi, gj) in goal_cells)

    openq = [(h(si, sj), 0.0, si, sj)]
    gsc = {(si, sj): 0.0}
    came = {}
    seen = 0
    while openq:
        _, g0, i, j = heapq.heappop(openq)
        if (i, j) in goal_cells:
            path = [(i, j)]
            cur = (i, j)
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return path
        seen += 1
        if seen > cap:
            return None
        if g0 > gsc.get((i, j), 1e18):
            continue
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = i + di, j + dj
                if not g.free(ni, nj):
                    continue
                if di and dj and not (g.free(i + di, j) and g.free(i, j + dj)):
                    continue
                ng = g0 + (1.41421356 if (di and dj) else 1.0)
                # congestion surcharge: a cell one lane-width from an existing
                # lane costs more, so parallel lanes pack instead of crossing.
                # 3.0 is ~3 cells of detour per congested step, enough to push
                # the path sideways but not enough to send it 20 mm around.
                if g.cong[ni * g.n + nj]:
                    ng += 3.0 * min(3, g.cong[ni * g.n + nj])
                if ng < gsc.get((ni, nj), 1e18):
                    gsc[(ni, nj)] = ng
                    came[(ni, nj)] = (i, j)
                    heapq.heappush(openq, (ng + h(ni, nj), ng, ni, nj))
    return None


def simplify_collinear(pts):
    """Merge consecutive collinear grid steps; never collapse to a chord.

    A greedy line-of-sight collapse was measured to break two-pad routing
    earlier (it cut the corner of an inflated cell and the exact test rejected
    the result), so this only ever removes a point that lies on the line.
    """
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for k in range(1, len(pts) - 1):
        (ax, ay), (bx, by), (cx, cy) = pts[k - 1], pts[k], pts[k + 1]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) == 0:
            continue
        out.append((bx, by))
    out.append(pts[-1])
    return out


# ------------------------------------------------------------------ islands
def lane_items(b, nm):
    """Pads, track endpoints and vias on one net, as connection points."""
    pads, segs, vias = [], [], []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != nm:
                continue
            pos = p.GetPosition()
            pads.append((fp.GetReference(), p.GetNumber(),
                         pos.x / MM, pos.y / MM, p.GetLayer()))
    for t in b.GetTracks():
        if t.GetNetname() != nm:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            pos = t.GetPosition()
            ls = list(t.GetLayerSet().Seq())
            vias.append((pos.x / MM, pos.y / MM, ls[0], ls[-1]))
        else:
            s, e = t.GetStart(), t.GetEnd()
            segs.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetLayer()))
    return pads, segs, vias


def on_in1(pads, segs, vias):
    """Every point of this net that is already copper on In1.Cu."""
    pts = []
    for (vx, vy, lo, hi) in vias:
        if lo <= ROUTE_LAYER <= hi:
            pts.append((vx, vy))
    for (ax, ay, bx, by, lay) in segs:
        if lay == ROUTE_LAYER:
            pts.append((ax, ay))
            pts.append((bx, by))
    return pts


def main():
    board_path = sys.argv[1]
    apply_ = "--apply" in sys.argv
    debug = "--debug" in sys.argv

    b, pads_all, pad_rect, other_rect, segs_all, vias_all = R.load(board_path)

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM, (p.GetDrillSize().x / MM) / 2.0))
    for (vx, vy, dia, vnm) in vias_all:
        holes.append((vx, vy, dia / 2.0))
    # A via-in-pad may sit ON an existing drill of the SAME net (that is what a
    # fanout is), so the hole list is filtered per net below rather than globally.

    made = []
    refuse = collections.Counter()
    for nm in LANES:
        pads, segs, vias = lane_items(b, nm)
        have_in1 = on_in1(pads, segs, vias)
        if not have_in1:
            refuse["no In1 copper at all"] += 1
            continue
        # every point of this net that is already In1 copper is a legal start
        start_pts = have_in1

        # Where may the via-in-pad go?  EVERYWHERE INSIDE THE PAD, not just at
        # its centre.  Unblocking one centre cell left 17 of 20 lanes reporting
        # "no In1 path": the goal cell was free but walled in, because a single
        # freed cell inside a 0.2307 mm-inflated blocked field is an island.  A
        # 0.300 x 1.300 mm finger has room for a 0.20 mm microvia anywhere along
        # it, so the goal is the whole pad rectangle.
        goal_rects = []
        for fp in b.GetFootprints():
            if not fp.GetReference().startswith("J"):
                continue
            for p in fp.Pads():
                if p.GetNetname() != nm:
                    continue
                bb = p.GetBoundingBox()
                goal_rects.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                                   bb.GetRight() / MM, bb.GetBottom() / MM))
        goals = [((r[0] + r[2]) / 2.0, (r[1] + r[3]) / 2.0) for r in goal_rects]

        # keep a via-in-pad legal: remove this net's own drills from the blocker
        # list, and block everything else at MICRO radius, not VIA radius.
        own_holes = {(round(vx, 3), round(vy, 3)) for (vx, vy, lo, hi) in vias}
        g = Grid2D(R.BOARD_M)
        SEP = LANE_CLR + LANE_W / 2 + GRID * math.sqrt(2.0) / 2.0
        for (r, onm, cu) in other_rect:
            if onm == nm or ROUTE_LAYER not in cu:
                continue
            g.block_rect(r[0], r[1], r[2], r[3], SEP)
        for onm, ss in segs_all.items():
            if onm == nm:
                continue
            for (sx, sy, ex, ey, lay, hw) in ss:
                if lay != ROUTE_LAYER:
                    continue
                g.block_seg(sx, sy, ex, ey, LANE_CLR + LANE_W / 2 + hw / 2 +
                            GRID * math.sqrt(2.0) / 2.0)
        for (vx, vy, dia, vnm) in vias_all:
            if vnm == nm:
                continue
            if (round(vx, 3), round(vy, 3)) in own_holes:
                continue
            r = MICRO_DIA / 2 + LANE_CLR + GRID * math.sqrt(2.0) / 2.0
            i, j = g.ij(vx, vy)
            g.block_rect(vx - r, vy - r, vx + r, vy + r, 0)
        for (hx, hy, hr) in holes:
            if (round(hx, 3), round(hy, 3)) in own_holes:
                continue
            r = hr + MICRO_DIA / 2 + LANE_CLR + GRID * math.sqrt(2.0) / 2.0
            g.block_rect(hx - r, hy - r, hx + r, hy + r, 0)
        # board edge
        for i in range(g.n):
            for j in range(g.n):
                x, y = g.xy(i, j)
                if min(x, y, R.BOARD_M - x, R.BOARD_M - y) < R.EDGE + LANE_W / 2:
                    g.ok[i * g.n + j] = 0
        # The cells a start-side disc must NOT free, or freeing it would put this
        # net's copper inside somebody else's pad.  Grown by the full track
        # radius plus one cell diagonal: keeping only the raw rectangle leaves
        # the clearance ring walkable, which route_short.py measured as 12
        # verify refusals in a single run.
        GROW = LANE_CLR + LANE_W / 2 + GRID * math.sqrt(2.0) / 2.0
        hard = []
        for (r, onm, cu) in other_rect:
            if onm == nm or ROUTE_LAYER not in cu:
                continue
            hard.append((r[0] - GROW, r[1] - GROW, r[2] + GROW, r[3] + GROW))

        # WHY 0.60 mm AND NOT MICRO/2: measured three ways, and only the widest
        # disc lets a lane leave the ball field at all.  But this is exactly the
        # variant that produced 118 shorts, so route_lanes2.py is NOT the router
        # that ships -- the finding is recorded here and in
        # reports/routing-status.md rather than left as a working default.
        for (px, py) in start_pts:
            g.unblock_disc(px, py, 0.60, keep=())
        # The via may sit anywhere ALONG the finger (Y), but almost nowhere ACROSS it
        # (X).  Arithmetic, not preference: a 0.20 mm microvia needs
        # MICRO_DIA/2 + LANE_CLR = 0.189 mm to a foreign pad, the neighbouring
        # finger pad edge is only 0.200 mm away (0.500 pitch, 0.300 pad), so the
        # via centre has 0.011 mm of X freedom.  Unblocking the whole pad
        # rectangle therefore produced the eight "verify refused (viapad:...)"
        # refusals -- the search happily put the via on a grid cell 0.1 mm off
        # centre, which is inside the neighbour's clearance ring.  Restricting
        # the goal to the pad's own centre column keeps the 1.300 mm of Y travel
        # while making every candidate cell legal.
        goal_cells = set()
        for (x0, y0, x1, y1) in goal_rects:
            cx = (x0 + x1) / 2.0
            i0, j0 = g.ij(x0, y0)
            i1, j1 = g.ij(x1, y1)
            for i in range(min(i0, i1) - 1, max(i0, i1) + 2):
                x = i * GRID
                if abs(x - cx) > 0.02:
                    continue
                for j in range(min(j0, j1), max(j0, j1) + 1):
                    y = j * GRID
                    if not (min(y0, y1) <= y <= max(y0, y1)):
                        continue
                    if any(hx0 <= x <= hx1 and hy0 <= y <= hy1
                           for (hx0, hy0, hx1, hy1) in hard):
                        continue
                    g.unblock(x, y)
                    goal_cells.add((i, j))
        if not goal_cells:
            refuse["no walkable goal cell"] += 1
            continue

        best = None
        # Start from the In1 copper, finish anywhere in the finger rectangle.
        # Ordering by straight-line distance is only a preference: A* explores
        # properly, so the first start that has a path wins.
        for (sx, sy) in sorted(
                start_pts,
                key=lambda p: min(math.hypot(p[0] - (r[0] + r[2]) / 2.0,
                                             p[1] - (r[1] + r[3]) / 2.0)
                                  for r in goal_rects)):
            p = astar2d_goalset(g, g.ij(sx, sy), goal_cells)
            if p is not None:
                best = (sx, sy, p)
                break

        if best is None:
            refuse["no path on In1"] += 1
            if debug:
                print(f"  {nm}: no In1 path ({len(start_pts)} starts, "
                      f"{len(goal_cells)} goal cells)")
            continue
        sx, sy, path = best
        gi, gj = path[-1]
        gx, gy = gi * GRID, gj * GRID
        pts = simplify_collinear(path)
        # SNAP THE ENDS to the real copper coordinates.  Leaving them on grid
        # cells is what made attempt 3 electrically open: the nearest cell centre
        # is up to 0.07 mm from the pad, which the eye cannot see and the
        # netlist cannot forgive.
        poly = [(sx, sy)] + [(i * GRID, j * GRID) for (i, j) in pts[1:-1]] + [(gx, gy)]

        ok, why = check_exact(nm, poly, pad_rect, other_rect, segs_all, vias_all, holes)
        if not ok:
            refuse["verify:" + why] += 1
            if debug:
                print(f"  {nm}: verify refused ({why})")
            continue
        made.append((nm, poly, (gx, gy)))
        # REGISTER THIS LANE AS AN OBSTACLE FOR THE NEXT ONE.  Without this the
        # verifier only ever saw the pre-existing copper, so the ten lanes that
        # succeeded in the first dry run were free to cross each other: 952
        # segments applied produced 118 shorts and 159 crossings.  A router that
        # does not see its own output is not routing, it is drawing.
        for k in range(len(poly) - 1):
            (x0, y0), (x1, y1) = poly[k], poly[k + 1]
            segs_all.setdefault(nm, []).append((x0, y0, x1, y1, ROUTE_LAYER, LANE_W))
        vias_all.append((gx, gy, MICRO_DIA, nm))
        # mark the channel this lane used, so the next one packs beside it
        # instead of taking the same middle line
        for k in range(len(poly) - 1):
            (x0, y0), (x1, y1) = poly[k], poly[k + 1]
            g.mark_congested(x0, y0, x1, y1, LANE_W + 2 * LANE_CLR)
        print(f"{nm:<11} {len(poly)-1:>2} seg  "
              f"{sum(math.hypot(poly[k+1][0]-poly[k][0], poly[k+1][1]-poly[k][1]) for k in range(len(poly)-1)):.2f} mm")

    print()
    print("lanes routed: %d / %d" % (len(made), len(LANES)))
    if refuse:
        print("refused: %s" % dict(refuse))
    if not made:
        return 0
    if not apply_:
        print("dry run - nothing written (pass --apply)")
        return 0

    n = nv = 0
    for (nm, poly, (gx, gy)) in made:
        net = b.FindNet(nm)
        for k in range(len(poly) - 1):
            (x0, y0), (x1, y1) = poly[k], poly[k + 1]
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
            t.SetEnd(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
            t.SetWidth(int(LANE_W * MM))
            t.SetLayer(ROUTE_LAYER)
            t.SetNet(net)
            b.Add(t)
            n += 1
        # via-in-pad at the connector finger, F.Cu -> In1.Cu
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(int(round(gx * MM)), int(round(gy * MM))))
        v.SetViaType(pcbnew.VIATYPE_MICROVIA)
        v.SetWidth(int(MICRO_DIA * MM))
        v.SetDrill(int(MICRO_DRILL * MM))
        v.SetLayerPair(pcbnew.F_Cu, ROUTE_LAYER)
        v.SetNet(net)
        b.Add(v)
        nv += 1
    print("added %d segments and %d microvias" % (n, nv))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(board_path, b)
    print("filled and saved")
    return 0


def check_exact(nm, poly, pad_rect, other_rect, segs_all, vias_all, holes):
    """Exact clearance of the polyline plus the via that terminates it."""
    for k in range(len(poly) - 1):
        (ax, ay), (bx, by) = poly[k], poly[k + 1]
        if math.hypot(bx - ax, by - ay) < 1e-9:
            return False, "zero"
        for (x, y) in ((ax, ay), (bx, by)):
            if min(x, y, R.BOARD_M - x, R.BOARD_M - y) < R.EDGE + LANE_W / 2:
                return False, "edge"
        for (r, onm, cu) in other_rect:
            if onm == nm or ROUTE_LAYER not in cu:
                continue
            if R.seg_rect_dist(ax, ay, bx, by, *r) < LANE_CLR + LANE_W / 2:
                return False, "pad:" + onm.split("/")[-1]
        for onm, ss in segs_all.items():
            if onm == nm:
                continue
            for (cx, cy, dx, dy, lay, hw) in ss:
                if lay != ROUTE_LAYER:
                    continue
                if R.seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy) < \
                        LANE_CLR + LANE_W / 2 + hw / 2:
                    return False, "track:" + onm.split("/")[-1]
        for (vx, vy, dia, vnm) in vias_all:
            if vnm == nm:
                continue
            if R.seg_pt_dist(ax, ay, bx, by, vx, vy) < LANE_CLR + LANE_W / 2 + dia / 2:
                return False, "via:" + vnm.split("/")[-1]
    # the terminating microvia pierces F.Cu..In1.Cu, so it sees pads on either
    # THOSE TWO LAYERS ONLY.  My first version tested every pad regardless of
    # layer and so refused routes for landing on the HaLow module, which is on
    # B.Cu and physically nowhere near a F.Cu->In1 microvia.  This is the same
    # layer-filtering defect already recorded twice in this project ("a 0402
    # walled in by pads on the OPPOSITE face"), so it is fixed at the source:
    # a pad is an obstacle only if it shares a layer with the via's span.
    VIA_SPAN = (pcbnew.F_Cu, ROUTE_LAYER)
    gx, gy = poly[-1]
    for (r, onm, cu) in other_rect:
        if onm == nm or not (cu & set(VIA_SPAN)):
            continue
        gg = MICRO_DIA / 2 + LANE_CLR
        if r[0] - gg <= gx <= r[2] + gg and r[1] - gg <= gy <= r[3] + gg:
            return False, "viapad:" + onm.split("/")[-1]
    for (hx, hy, hr) in holes:
        if math.hypot(hx - gx, hy - gy) < hr + MICRO_DIA / 2 + LANE_CLR:
            # an existing drill within reach is fine only if it is this net's
            # own fanout, which shares the coordinate exactly
            if math.hypot(hx - gx, hy - gy) > 1e-6:
                return False, "holenear"
    return True, ""


if __name__ == "__main__":
    sys.exit(main())