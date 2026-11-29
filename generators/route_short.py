"""Route short nets with A* on a clearance-correct grid, then verify exactly.

WHY A GRID SEARCH AND NOT A TEMPLATE. The first version of this script tried a
straight segment and two L corners per pad pair and found **0 of 81** fully-open
two-pad nets. That is not a tuning failure: `/01 SoC/LED_STAT_A` runs from
D101 pad 2 at (17.04, 7.75) to R115 pad 1 at (18.71, 33.51) - 26 mm apart with
13 other-net pads on the straight line. No fixed shape closes that; only a search
that goes around obstacles does.

WHAT IT ROUTES. Only nets with EXACTLY TWO pads. Multi-pad nets are real routing
work and the region passes own them; a two-pad net is a single connection and
closing it cannot make anything else worse. Nothing is moved, no pad is touched,
and a via is only added when both layers are blocked (rare, and counted).

CLEARANCE IS EXACT, IN TWO STAGES. The grid is conservative: a cell is blocked if
any foreign object comes within CLR + TRACK_W/2, so a grid path is already safe.
Every emitted segment is then re-measured with exact segment-to-rectangle and
segment-to-segment distance against the real geometry, and a segment that fails is
dropped with its net - the grid is a heuristic and this project has shipped two
point-sampling clearance bugs already, so the exact test gets the last word.

USAGE
    python -X utf8 generators/route_short.py <board.kicad_pcb> [--apply] [--limit N]
"""
import collections
import heapq
import math
import os
import sys

import pcbnew

MM = 1e6
CLR = 0.089          # DRC floor on this board (rules.py)
TRACK_W = 0.12       # Default netclass width is 0.10, MIPI is 0.12; the router
                     # previously reserved 0.20 and needed 0.20+2*0.089 = 0.378 mm
                     # of corridor per lane where the design needs 0.298. On a
                     # board this dense that 21% is the difference between a
                     # corridor that fits and one that reports "no path".
                     # Board m_TrackMinWidth measures 0.000, so DRC does not
                     # reject 0.12.
EDGE = 0.30          # board-edge band the DRC enforces
BOARD_M = 42.10
GRID = 0.10          # search pitch; 0.1 mm over 42 mm is 421 x 421 cells per layer
ESCAPE_R = 0.60
VIA_ESCAPE_R = 0.28   # a via needs only 0.20/2+0.089 = 0.189 mm to a neighbour, so
                     # 0.28 mm frees the pad centre and its immediate ring without
                     # un-blocking the next ball's pad (measured: 0.60 mm reached a
                     # neighbour on a 0.50 mm pitch and would have been a short)      # heuristic unblock disc around each endpoint pad; verify()
                     # still has the last word on whether the escape is legal
# RIGOROUS INFLATION. A cell centre free at radius R does NOT mean the segment to
# its neighbour keeps R: a point on that segment can be half a cell diagonal
# (0.1414 mm at GRID 0.20) away from both centres. Blocking at R + half-diagonal
# makes the grid strictly conservative, so an exact re-measure of any grid path
# cannot find a clearance it did not see. Without this, every dry run ended in
# verify refusals (10 tracks, 11 pads, 6 vias) - the heuristic was optimistic.
GRID_PAD = GRID * math.sqrt(2.0) / 2.0
VIA_DIA = 0.45       # SMALL-class through via (drill 0.20) - the class freerouting used
VIA_DRILL = 0.20
# --micro switches to the 0.20/0.10 laser microvia the stackup already supports
# (0.10 mm outer prepreg, four inter-layer Excellon files, 390 such holes on the
# board). A through via needs 0.45/2 + 0.089 = 0.314 mm to a neighbour while a
# microvia needs 0.20/2 + 0.089 = 0.189 mm, and in the DSI/CSI corridor that
# 0.125 mm difference is the whole question: the ball's In1 island reaches
# y = 5.9 and the finger's F.Cu island reaches y = 11.1, so the two are only
# joined by a via dropped in that overlap, where the space between routed
# tracks is tighter than a through via allows.
VIA_COST = 25.0      # grid cells charged for a layer change (~5 mm): a detour that
                     # saves less than that is preferred, so vias stay rare
# In1.Cu IS a routing layer now, and that is the direct consequence of the U1
# fanout. Before it, In1 carried only pours (DDR_VREF, VDD_NPU, VCCA_1V8, VSYS,
# ...) and was rightly excluded. The fanout places 109 laser microvias from U1's
# signal balls DOWN TO In1.Cu, because 0.50 mm pitch with 0.250 mm pads leaves a
# 0.25 mm gap that no track can pass. Those 109 escapes land on In1 and are
# useless unless the router can continue on In1 -- measured: complete nets went
# 40 -> 65 / pads 941 -> 1030 from the fanout alone, with no track added.
# In2/In5 stay out: they are dedicated GND planes. In3/In4/In6 stay out for now:
# they carry VCC_DDR/VDD_GPU, VCC_3V3 and VCC_1V8 pours over most of their area.
SIGNAL_LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.B_Cu)

# KiCad layer ids are NOT in depth order: F.Cu=0, F.Mask=1, B.Cu=2, B.Mask=3,
# In1=4, In2=6, In3=8, In4=10, In5=12, In6=14. Building a layer set with
# range(F_Cu, In1_Cu) silently includes F.Mask and B.Cu, which made a 0.10 mm
# laser microvia look like it collided with pads on the FAR face. This is the
# explicit depth order; use it, never range().
DEPTH = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
         pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu)


def span_layers(lo, hi):
    """Copper layers a via from `lo` to `hi` physically passes through.

    A plated barrel shorts to any copper it passes, so a via In1->B.Cu conflicts
    with pads on In1..B.Cu and NOT with an F.Cu-only SMD pad. Getting this wrong
    in the other direction is what made verify() reject every DSI path against
    U1.F25, an unused SARADC ball that is an F.Cu pad with no net: ten lanes were
    reported "viapad:<none>@12.70,10.10" and no retry order could ever help.
    """
    a, b = DEPTH.index(lo), DEPTH.index(hi)
    if a > b:
        a, b = b, a
    return frozenset(DEPTH[a:b + 1])
LAYER_NAME = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.B_Cu: "B"}


# ---------------------------------------------------------------- exact geometry
def seg_pt_dist(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _cross(ax, ay, bx, by, cx, cy, dx, dy):
    d1 = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    d2 = (bx - ax) * (dy - ay) - (by - ay) * (dx - ax)
    d3 = (dx - cx) * (ay - cy) - (dy - cy) * (ax - cx)
    d4 = (dx - cx) * (by - cy) - (dy - cy) * (bx - cx)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))


def seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    if _cross(ax, ay, bx, by, cx, cy, dx, dy):
        return 0.0
    return min(seg_pt_dist(ax, ay, bx, by, cx, cy),
               seg_pt_dist(ax, ay, bx, by, dx, dy),
               seg_pt_dist(cx, cy, dx, dy, ax, ay),
               seg_pt_dist(cx, cy, dx, dy, bx, by))


def seg_rect_dist(ax, ay, bx, by, x0, y0, x1, y1):
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    return min(seg_seg_dist(ax, ay, bx, by, x0, y0, x1, y0),
               seg_seg_dist(ax, ay, bx, by, x1, y0, x1, y1),
               seg_seg_dist(ax, ay, bx, by, x1, y1, x0, y1),
               seg_seg_dist(ax, ay, bx, by, x0, y1, x0, y0))


# ---------------------------------------------------------------------- loading
def load(board_path):
    b = pcbnew.LoadBoard(board_path)
    pads = collections.defaultdict(list)       # net -> [(ref, num, x, y, layers)]
    pad_rect = collections.defaultdict(list)   # net -> [rect]
    other_rect = []                            # [(rect, net)] every pad
    segs = collections.defaultdict(list)       # net -> [(ax,ay,bx,by,layer,hw)]
    vias = []                                  # [(x, y, dia, net)]
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nm = p.GetNetname() or "<none>"
            bb = p.GetBoundingBox()
            r = (bb.GetLeft() / MM, bb.GetTop() / MM,
                 bb.GetRight() / MM, bb.GetBottom() / MM)
            pos = p.GetPosition()
            ls = set(p.GetLayerSet().Seq())
            # A pad occupies a SIGNAL layer only if the pad really is on it. An SMD
            # pad exists on exactly one outer layer; a PTH pad on all of them.
            # Blocking every pad on BOTH layers is what made the first grid 88 %
            # full and reported "no path" for all 81 nets: 294 footprints on a
            # double-sided board means nearly every front pad sat under a back pad.
            cu = frozenset(L for L in SIGNAL_LAYERS if L in ls)
            pads[nm].append((fp.GetReference(), p.GetNumber(),
                             pos.x / MM, pos.y / MM, ls))
            pad_rect[nm].append((r, cu))
            other_rect.append((r, nm, cu))
    for t in b.GetTracks():
        nm = t.GetNetname() or "<none>"
        if t.Type() == pcbnew.PCB_VIA_T:
            # NEVER call PCB_VIA::GetWidth() with no layer: it trips a MODAL
            # assert in pcb_track.cpp(381) and the process sits at 100 MB forever.
            ls = list(t.GetLayerSet().Seq())
            w = t.GetWidth(ls[0]) if ls else t.GetDrillValue() * 2
            vias.append((t.GetPosition().x / MM, t.GetPosition().y / MM,
                         w / MM, nm))
        else:
            s, e = t.GetStart(), t.GetEnd()
            segs[nm].append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                             t.GetLayer(), t.GetWidth() / MM))
    return b, pads, pad_rect, other_rect, segs, vias


# ------------------------------------------------------------------------ grid
class Field:
    """Blocked cells per signal layer, rasterised conservatively from real copper."""

    def __init__(self):
        self.n = int(math.ceil(BOARD_M / GRID)) + 1
        self.ok = {L: bytearray(b"\x01" * (self.n * self.n)) for L in SIGNAL_LAYERS}
        # A via is legal somewhere a TRACK may legally run on EITHER outer layer
        # and nothing is already drilled there - which is much stricter than "this
        # cell is free on this layer", because a through via pierces all eight.
        # Without this mask the search proposed layer changes on top of existing
        # holes and the exact check then rejected them (15 in one measured run).
        self.via_ok = bytearray(b"\x01" * (self.n * self.n))

    def xy(self, i, j):
        return i * GRID, j * GRID

    def ij(self, x, y):
        return int(round(x / GRID)), int(round(y / GRID))

    def clear(self):
        for L in SIGNAL_LAYERS:
            self.ok[L] = bytearray(b"\x01" * (self.n * self.n))
        self.via_ok = bytearray(b"\x01" * (self.n * self.n))

    def block_disc(self, L, cx, cy, r):
        i0 = max(0, int((cx - r) / GRID))
        i1 = min(self.n - 1, int((cx + r) / GRID) + 1)
        j0 = max(0, int((cy - r) / GRID))
        j1 = min(self.n - 1, int((cy + r) / GRID) + 1)
        buf = self.ok[L]
        r2 = r * r
        for i in range(i0, i1 + 1):
            x = i * GRID
            dx = x - cx
            base = i * self.n
            for j in range(j0, j1 + 1):
                dy = j * GRID - cy
                if dx * dx + dy * dy <= r2:
                    buf[base + j] = 0

    def block_rect(self, L, x0, y0, x1, y1, grow):
        i0 = max(0, int((x0 - grow) / GRID))
        i1 = min(self.n - 1, int((x1 + grow) / GRID) + 1)
        j0 = max(0, int((y0 - grow) / GRID))
        j1 = min(self.n - 1, int((y1 + grow) / GRID) + 1)
        buf = self.ok[L]
        for i in range(i0, i1 + 1):
            base = i * self.n
            for j in range(j0, j1 + 1):
                buf[base + j] = 0

    def unblock_disc(self, L, cx, cy, r, keep=()):
        """Free cells in a disc, EXCEPT where a hard obstacle (a foreign pad
        rectangle in `keep`) covers them.

        Why the exclusion: the escape disc exists so a 0402 pad whose eight grid
        neighbours all fall inside the NEXT pad's grown rectangle can still be left.
        Unblocking a foreign pad as a side effect is not an escape, it is a short -
        measured, that mistake is what produced 13 `verify:pad` refusals in one run.
        """
        i0 = max(0, int((cx - r) / GRID))
        i1 = min(self.n - 1, int((cx + r) / GRID) + 1)
        j0 = max(0, int((cy - r) / GRID))
        j1 = min(self.n - 1, int((cy + r) / GRID) + 1)
        buf = self.ok[L]
        r2 = r * r
        for i in range(i0, i1 + 1):
            dx = i * GRID - cx
            base = i * self.n
            for j in range(j0, j1 + 1):
                dy = j * GRID - cy
                if dx * dx + dy * dy > r2:
                    continue
                x, y = i * GRID, j * GRID
                hard = False
                for (rx0, ry0, rx1, ry1) in keep:
                    if rx0 <= x <= rx1 and ry0 <= y <= ry1:
                        hard = True
                        break
                if not hard:
                    buf[base + j] = 1

    def unblock_via_disc(self, cx, cy, r, keep=(), holes=(), net=None):
        """Free the VIA mask inside a disc, which `unblock_disc` never touched.

        THE BUG THIS FIXES, measured: `via_ok` was 0 at BOTH endpoint pads of
        every MIPI lane, so `astar` could not take a layer transition anywhere
        near a pad and every lane reported "no path" no matter how much room the
        corridor had. The cause is that `unblock_disc` opens only `ok[L]` (the
        track mask). On a 0.5 mm-pitch BGA the keep-out of each neighbouring ball
        is 0.189 mm and the pitch is 0.500 mm, so the twelve neighbours blanket
        the ball completely and a via-in-pad is refused - which is exactly the
        fanout idiom this board uses 216 times, so refusing it was wrong.

        Still refuses where a foreign pad rectangle or an existing drill covers
        the cell: a via dropped there is a real short, and this project has
        already shipped 123 such vias once (`drop_vias_in_pads.py`).
        """
        i0 = max(0, int((cx - r) / GRID))
        i1 = min(self.n - 1, int((cx + r) / GRID) + 1)
        j0 = max(0, int((cy - r) / GRID))
        j1 = min(self.n - 1, int((cy + r) / GRID) + 1)
        r2 = r * r
        vr = VIA_DIA / 2.0
        for i in range(i0, i1 + 1):
            dx = i * GRID - cx
            base = i * self.n
            for j in range(j0, j1 + 1):
                dy = j * GRID - cy
                if dx * dx + dy * dy > r2:
                    continue
                x, y = i * GRID, j * GRID
                blocked = False
                for (rx0, ry0, rx1, ry1) in keep:
                    if rx0 <= x <= rx1 and ry0 <= y <= ry1:
                        blocked = True
                        break
                if not blocked:
                    for (hx, hy, hr, hnet) in holes:
                        # A net's OWN via must not block its own escape: every
                        # MIPI lane already has a fanout via at its SoC ball, so
                        # refusing cells near "an existing drill" refused the one
                        # cell the route has to start in. Measured: via_ok was 0
                        # at the start pad with the goal pad at 1.
                        if hnet and hnet == net:
                            continue
                        if (x - hx) ** 2 + (y - hy) ** 2 <= (hr + vr + CLR + GRID_PAD) ** 2:
                            blocked = True
                            break
                if not blocked:
                    self.via_ok[base + j] = 1

    def block_via_seg(self, ax, ay, bx, by, r):
        """Mark a segment's neighbourhood illegal for a via."""
        n = int(max(abs(bx - ax), abs(by - ay)) / (GRID * 0.5)) + 1
        for k in range(n + 1):
            t = k / n if n else 0.0
            self.block_via(ax + (bx - ax) * t, ay + (by - ay) * t, r)

    def block_seg(self, L, ax, ay, bx, by, r):
        n = int(max(abs(bx - ax), abs(by - ay)) / (GRID * 0.5)) + 1
        for k in range(n + 1):
            t = k / n if n else 0.0
            self.block_disc(L, ax + (bx - ax) * t, ay + (by - ay) * t, r)

    def block_via(self, cx, cy, r):
        """Mark a disc illegal for a via (an existing drill, or copper too close)."""
        i0 = max(0, int((cx - r) / GRID))
        i1 = min(self.n - 1, int((cx + r) / GRID) + 1)
        j0 = max(0, int((cy - r) / GRID))
        j1 = min(self.n - 1, int((cy + r) / GRID) + 1)
        r2 = r * r
        for i in range(i0, i1 + 1):
            dx = i * GRID - cx
            base = i * self.n
            for j in range(j0, j1 + 1):
                dy = j * GRID - cy
                if dx * dx + dy * dy <= r2:
                    self.via_ok[base + j] = 0

    def block_via_rect(self, x0, y0, x1, y1, grow):
        i0 = max(0, int((x0 - grow) / GRID))
        i1 = min(self.n - 1, int((x1 + grow) / GRID) + 1)
        j0 = max(0, int((y0 - grow) / GRID))
        j1 = min(self.n - 1, int((y1 + grow) / GRID) + 1)
        for i in range(i0, i1 + 1):
            base = i * self.n
            for j in range(j0, j1 + 1):
                self.via_ok[base + j] = 0

    def block_edge(self, L, m):
        buf = self.ok[L]
        for i in range(self.n):
            for j in range(self.n):
                x, y = self.xy(i, j)
                if min(x, y, BOARD_M - x, BOARD_M - y) < m:
                    buf[i * self.n + j] = 0

    def free(self, L, i, j):
        return 0 <= i < self.n and 0 <= j < self.n and self.ok[L][i * self.n + j]


def astar(field, start_layers, goal_layers, start, goal, cap=4000000, layers=None):
    """A* over (layer, i, j). Returns [(layer, i, j)] or None.

    WHY THE LAYER IS PART OF THE STATE. Measured on the real board: with pads
    only, F.Cu is still one connected free region (12015 of 14924 cells reachable
    from the start pad); adding the EXISTING TRACKS cuts it to 1958/12502 in small
    islands. Two-pad nets whose pads are both on F.Cu therefore cannot be routed
    on F.Cu alone for many pairs - not because of clearance but because the copper
    already there partitions the surface. A layer transition (one via) is the only
    way across, so the search has to be allowed to take one, and it is charged for.

    Diagonal steps require both orthogonal neighbours free, otherwise the path
    clips the corner of a blocked cell and the exact verification rejects it.
    """
    si, sj = start
    gi, gj = goal
    starts = [(L, si, sj) for L in start_layers if field.free(L, si, sj)]
    if not starts:
        return None
    goals = {(L, gi, gj) for L in goal_layers}
    # TRANSITIONS span every signal layer, not just the endpoint ones. Building
    # this from start_layers+goal_layers alone made a via unreachable whenever both
    # pads sat on the same outer layer (start=[F], goal=[F] -> transitions=(F,)),
    # which reported "no path" for 26 of 31 nets that a flood fill proves connected.
    # `layers=` restricts the transitions, which a single-layer call must do: a
    # caller that asked for In1-only otherwise got a path that silently hopped to
    # F.Cu at the first via cell, so every emitted segment landed on a layer the
    # caller never checked and verify() rejected the lot ("pad:...", 7 of 10 lanes).
    layers = tuple(SIGNAL_LAYERS) if layers is None else tuple(layers)
    openq = [(0.0, 0, L, si, sj) for (L, si, sj) in starts]
    heapq.heapify(openq)
    came = {}
    gsc = {(L, si, sj): 0.0 for (L, si, sj) in starts}
    seen = 0
    while openq:
        f, _, L, i, j = heapq.heappop(openq)
        if (L, i, j) in goals:
            path = [(L, i, j)]
            cur = (L, i, j)
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return path
        seen += 1
        if seen > cap:
            return None
        g0 = gsc[(L, i, j)]
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = i + di, j + dj
                if not field.free(L, ni, nj):
                    continue
                if di and dj and not (field.free(L, i + di, j) and field.free(L, i, j + dj)):
                    continue
                step = 1.41421356 if (di and dj) else 1.0
                ng = g0 + step
                k = (L, ni, nj)
                if ng < gsc.get(k, 1e18):
                    gsc[k] = ng
                    came[k] = (L, i, j)
                    heapq.heappush(openq, (ng + math.hypot(ni - gi, nj - gj), 0, L, ni, nj))
        # layer transition: consult the VIA mask, not just this layer's free cells.
        # A through via pierces all eight layers, so "this cell is free here" says
        # nothing about whether a drill may sit there. Charged VIA_COST cells
        # (~5 mm of detour), so a via is taken only when it buys real progress.
        if field.via_ok[i * field.n + j]:
            for L2 in layers:
                if L2 == L:
                    continue
                k = (L2, i, j)
                ng = g0 + VIA_COST
                if ng < gsc.get(k, 1e18):
                    gsc[k] = ng
                    came[k] = (L, i, j)
                    heapq.heappush(openq, (ng + math.hypot(i - gi, j - gj), 1, L2, i, j))
    return None


def simplify(path, field):
    """Merge consecutive COLLINEAR steps of a (layer, i, j) path.

    Deliberately NOT the greedy line-of-sight collapse this used to do. That
    version joined two distant cells whenever a sampled line between them looked
    free, which produced long chords that cut the corner of an inflated cell - and
    the exact verify() then rejected the route, which is why a grid that measured
    42 routable nets produced only 4 written routes. Merging only collinear steps
    keeps every emitted segment on the same cells the search already proved free,
    so the conservative grid inflation is inherited and nothing is lost.
    """
    if not path:
        return []
    out = [path[0]]
    for k in range(1, len(path) - 1):
        L0, i0, j0 = path[k - 1]
        L1, i1, j1 = path[k]
        L2, i2, j2 = path[k + 1]
        if L0 == L1 == L2 and (i1 - i0, j1 - j0) == (i2 - i1, j2 - j1):
            continue
        out.append(path[k])
    out.append(path[-1])
    return out


def los(a, b, field, L):
    """True when the straight grid line a->b stays inside free cells on layer L."""
    x0, y0 = field.xy(*a)
    x1, y1 = field.xy(*b)
    n = int(max(abs(x1 - x0), abs(y1 - y0)) / (GRID * 0.4)) + 1
    for k in range(n + 1):
        t = k / n if n else 0.0
        i, j = field.ij(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
        if not field.free(L, i, j):
            return False
    return True


# ------------------------------------------------------------------- exact check
def verify(net, nodes, pad_rect, other_rect, segs, vias, hole_blockers=(),
           via_span=None):
    """Exact clearance check of a (layer, x, y) polyline.

    Returns (ok, why). `hole_blockers` are (x, y, r, net) of drilled holes a via
    must not sit on; a layer change inserts one and is checked against them.

    `via_span` is (lo, hi) for the via this route will use. A plated barrel only
    shorts to the copper it passes, so a pad on a layer outside the span is not a
    conflict even when its XY covers the barrel. Omitting this made an F.Cu-only
    no-net SMD pad reject every In1->B.Cu lane on this board.
    """
    span = None if via_span is None else span_layers(*via_span)
    for k in range(len(nodes) - 1):
        Lk, ax, ay = nodes[k]
        Ln, bx, by = nodes[k + 1]
        if Lk != Ln:
            # a layer change happens exactly at a coincident pair of nodes
            if math.hypot(bx - ax, by - ay) > 1e-6:
                return False, "layerjump"
            for (hx, hy, hr, *_r) in hole_blockers:
                hnet = _r[0] if _r else ""
                # A hole on the SAME net is either this lane's own fanout via (which
                # the route is expected to start from) or another via of the same
                # net it is entitled to join. Only a FOREIGN drill is a conflict.
                if hnet and hnet == net:
                    continue
                if math.hypot(hx - ax, hy - ay) < hr + VIA_DIA / 2 + CLR:
                    return False, "hole"
            for (vx, vy, dia, vnet) in vias:
                if vnet == net:
                    continue
                if math.hypot(vx - ax, vy - ay) < dia / 2 + VIA_DIA / 2 + CLR:
                    return False, "via:" + vnet
            for (r, nm, cu) in other_rect:
                if nm == net or not cu:
                    continue
                if span is not None and not (span & set(cu)):
                    # the barrel passes none of this pad's layers
                    continue
                g = VIA_DIA / 2 + CLR
                if r[0] - g <= ax <= r[2] + g and r[1] - g <= ay <= r[3] + g:
                    # the coordinate goes into `why` because "viapad:DSI_D0N"
                    # alone cannot be acted on: the same net name appears at both
                    # ends of a lane and at unrelated places across the board.
                    return False, "viapad:%s@%.2f,%.2f" % ((nm or "<none>").split("/")[-1], ax, ay)
            continue
        if math.hypot(bx - ax, by - ay) < 1e-6:
            return False, "zero"
        for (x, y) in ((ax, ay), (bx, by)):
            if min(x, y, BOARD_M - x, BOARD_M - y) < EDGE + TRACK_W / 2:
                return False, "edge"
        for (r, nm, cu) in other_rect:
            if nm == net or Lk not in cu:
                continue
            if seg_rect_dist(ax, ay, bx, by, *r) < CLR + TRACK_W / 2:
                return False, "pad:" + nm
        for nm, ss in segs.items():
            if nm == net:
                continue
            for (cx, cy, dx, dy, lay, hw) in ss:
                if lay != Lk:
                    continue
                if seg_seg_dist(ax, ay, bx, by, cx, cy, dx, dy) < CLR + TRACK_W / 2 + hw / 2:
                    return False, "track:" + nm
        for (vx, vy, dia, vnet) in vias:
            if vnet == net:
                continue
            if seg_pt_dist(ax, ay, bx, by, vx, vy) < CLR + TRACK_W / 2 + dia / 2:
                return False, "via:" + vnet
    return True, ""


def main():
    board_path = sys.argv[1]
    apply_ = "--apply" in sys.argv
    debug = "--debug" in sys.argv
    limit = 10 ** 9
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    # --join NAME[,NAME...] routes those nets even though both pads already touch
    # copper, because their copper is in two disjoint islands. See the ISLAND MODE
    # comment at the target filter for why the default filter cannot see them.
    join_islands = set()
    if "--join" in sys.argv:
        join_islands = set(sys.argv[sys.argv.index("--join") + 1].split(","))
    global VIA_DIA, VIA_DRILL, MICRO
    MICRO = "--micro" in sys.argv
    if MICRO:
        VIA_DIA = 0.20
        VIA_DRILL = 0.10

    b, pads, pad_rect, other_rect, segs, vias = load(board_path)
    cn = b.GetConnectivity()
    cn.Build(b)

    pours = collections.defaultdict(list)
    for z in b.Zones():
        n = z.GetNetname()
        if not n:
            continue
        for lid in z.GetLayerSet().Seq():
            poly = z.GetFilledPolysList(lid)
            if poly.OutlineCount() > 0:
                pours[n].append((lid, poly))

    ends = collections.defaultdict(list)
    for nm, ss in segs.items():
        for (ax, ay, bx, by, lay, hw) in ss:
            ends[nm].append((ax, ay, lay))
            ends[nm].append((bx, by, lay))

    def joined(x, y, layers, nm):
        for (ex, ey, lay) in ends.get(nm, ()):
            if abs(ex - x) <= 0.01 and abs(ey - y) <= 0.01 and lay in layers:
                return True
        v = pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
        for lid, poly in pours.get(nm, ()):
            if lid in layers and poly.Contains(v):
                return True
        return False

    targets = []
    if join_islands:
        # ISLAND MODE. A net whose pads are BOTH already joined is still open if
        # the copper is in two disjoint pieces -- which is exactly the MIPI lanes:
        # each has a ~1 mm fanout stub at the SoC and a ~1 mm stub at the FPC
        # finger, so `joined` is true at both ends and the old filter skipped all
        # 20 of them while reporting "2-pad nets fully open: 73". The measurement
        # that exposed it: lane_conn.py said 0/20 electrically complete while
        # route_coverage.py called the same nets complete, because route_coverage
        # asks "does this pad touch ANY copper" and lane_conn asks "are the two
        # pads in the SAME island".
        for nm, pl in pads.items():
            if len(pl) != 2:
                continue
            if nm.split("/")[-1] not in join_islands:
                continue
            targets.append((nm, pl[0], pl[1]))
    else:
        for nm, pl in pads.items():
            if len(pl) != 2:
                continue
            op = [p for p in pl if not joined(p[2], p[3], p[4], nm)]
            if len(op) == 2:
                targets.append((nm, op[0], op[1]))
    targets.sort(key=lambda t: math.hypot(t[1][2] - t[2][2], t[1][3] - t[2][3]))
    print("2-pad nets fully open: %d" % len(targets))
    if limit < len(targets):
        targets = targets[:limit]

    field = Field()
    added = 0
    made = []
    new_vias = []
    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM,
                              (p.GetDrillSize().x / MM) / 2.0, ""))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0, vnm))
    refuse = collections.Counter()
    for (nm, a, c) in targets:
        (ra, na, ax, ay, als), (rc, nc, cx, cy, cls) = a, c
        field.clear()
        field.block_edge(pcbnew.F_Cu, EDGE + TRACK_W / 2)
        field.block_edge(pcbnew.B_Cu, EDGE + TRACK_W / 2)
        SEP = CLR + TRACK_W / 2 + GRID_PAD
        for (hx, hy, hr, *_r) in holes:
            field.block_via(hx, hy, hr + VIA_DIA / 2 + CLR + GRID_PAD)
        for L in SIGNAL_LAYERS:
            for (r, onm, ocu) in other_rect:
                if onm == nm or L not in ocu:
                    continue
                field.block_rect(L, r[0], r[1], r[2], r[3], SEP)
                field.block_via_rect(r[0], r[1], r[2], r[3], VIA_DIA / 2 + CLR + GRID_PAD)
            for onm, ss in segs.items():
                if onm == nm:
                    continue
                for (sx, sy, ex, ey, lay, hw) in ss:
                    if lay != L:
                        continue
                    field.block_seg(L, sx, sy, ex, ey, CLR + TRACK_W / 2 + hw / 2 + GRID_PAD)
                    field.block_via_seg(sx, sy, ex, ey,
                                        VIA_DIA / 2 + CLR + hw / 2 + GRID_PAD)
            for (vx, vy, dia, vnm) in vias:
                if vnm == nm:
                    continue
                field.block_disc(L, vx, vy, CLR + TRACK_W / 2 + dia / 2 + GRID_PAD)
                field.block_via(vx, vy, dia / 2 + VIA_DIA / 2 + CLR + GRID_PAD)
            # the two endpoint pads must be reachable even though a foreign pad
            # could overlap the target's own bounding box
            field.block_rect(L, ax - 0.05, ay - 0.05, ax + 0.05, ay + 0.05, 0)
        # ^ blocks the endpoint cells on every layer; they are re-opened below.
        # It exists so the search cannot wander "through" a pad it may not enter.
        # unblock the two endpoint cells specifically, plus a small escape disc around
        # each. A 0402 pad at 0.5 mm pitch has all eight of its grid neighbours
        # inside the NEXT pad's grown rectangle, so the search cannot leave the pad
        # even though a perpendicular escape is perfectly legal. The disc is a
        # heuristic like the rest of the grid: verify() still measures the real
        # geometry and refuses the route if the escape really does violate.
        si, sj = field.ij(ax, ay)
        gi, gj = field.ij(cx, cy)
        # the pads' own copper is not an obstacle for their own route, but a
        # FOREIGN pad on the SAME layer inside the escape disc is: unblocking it
        # would be a short. Layer filtering matters: a first version kept every
        # foreign pad regardless of side, so a 0402 was walled in by pads on the
        # OPPOSITE face and 50 of 81 nets reported "no path" for that reason alone.
        hard = {L: [(r[0] - CLR - TRACK_W / 2 - GRID_PAD,
                     r[1] - CLR - TRACK_W / 2 - GRID_PAD,
                     r[2] + CLR + TRACK_W / 2 + GRID_PAD,
                     r[3] + CLR + TRACK_W / 2 + GRID_PAD)
                    for (r, onm, cu) in other_rect if onm != nm and L in cu]
                for L in SIGNAL_LAYERS}
        # ^ GROWN, not raw. Keeping only the raw rectangle left the clearance ring
        # around every foreign pad free for the escape disc to unblock, so the grid
        # would happily walk the ring and the exact verify() then refused it - 12
        # "verify:pad" refusals in one run. The kept region must be everything that
        # is illegal to occupy, which is the pad plus its clearance.
        for L in SIGNAL_LAYERS:
            field.ok[L][si * field.n + sj] = 1
            field.ok[L][gi * field.n + gj] = 1
            field.unblock_disc(L, ax, ay, ESCAPE_R, keep=hard[L])
            field.unblock_disc(L, cx, cy, ESCAPE_R, keep=hard[L])
        # The VIA mask needs the same escape, or no lane can start or finish with
        # a via-in-pad -- see the unblock_via_disc docstring for the measurement.
        for (px, py) in ((ax, ay), (cx, cy)):
            field.unblock_via_disc(px, py, VIA_ESCAPE_R,
                                   keep=hard[pcbnew.F_Cu], holes=holes, net=nm)

        best = None
        # the two pads need not sit on the SAME signal layer: an SMD pad is on one
        # outer layer only, so requiring a common layer rejected 26 of the 81 nets
        # outright. What matters is that each pad has at least one signal layer and
        # that a via can join the two, which the search charges for.
        start_layers = [L for L in SIGNAL_LAYERS if L in als]
        goal_layers = [L for L in SIGNAL_LAYERS if L in cls]
        if start_layers and goal_layers:
            path = astar(field, start_layers, goal_layers, (si, sj), (gi, gj))
            if path is not None:
                pts = simplify(path, field)
                nodes = [(L, i * GRID, j * GRID) for (L, i, j) in pts]
                # Snap the ends to the true pad centres, KEEPING the layer-change
                # coincidence. A pad centre is not on the 0.1 mm search grid
                # (17.0375, 8.47, ...), so replacing the first node outright left
                # the adjacent via node behind at the grid cell and every route that
                # began with a via was rejected as "layerjump" - 8 in one run.
                nodes[0] = (nodes[0][0], ax, ay)
                if len(nodes) > 1 and nodes[1][0] != nodes[0][0]:
                    nodes.insert(1, (nodes[1][0], ax, ay))
                nodes[-1] = (nodes[-1][0], cx, cy)
                if len(nodes) > 1 and nodes[-2][0] != nodes[-1][0]:
                    nodes.insert(len(nodes) - 1, (nodes[-2][0], cx, cy))
                # the exact test decides; the grid only proposed the shape
                ok, why = verify(nm, nodes, pad_rect, other_rect, segs, vias, holes)
                if ok:
                    best = nodes
                else:
                    # keep the coordinate in the census. Bucketing on the rule
                    # name alone collapsed every "viapad" refusal onto one line
                    # and hid which object blocked which lane, which cost a whole
                    # measuring cycle to recover by hand.
                    refuse["verify:" + why] += 1
            else:
                refuse["no path"] += 1
                if debug:
                    print("  no path   %-46s %s.%s(%.2f,%.2f) -> %s.%s(%.2f,%.2f)"
                          % (nm.split("/")[-1][:46], ra, na, ax, ay, rc, nc, cx, cy))
        if best is None:
            continue
        made.append((nm, best))
        added += 1
        # see the new copper while routing the rest of this batch
        for k in range(len(best) - 1):
            (Lk, x0, y0), (Ln, x1, y1) = best[k], best[k + 1]
            if Lk == Ln:
                segs[nm].append((x0, y0, x1, y1, Lk, TRACK_W))
            else:
                vias.append((x0, y0, VIA_DIA, nm))
                new_vias.append((x0, y0, VIA_DIA, nm))
        for (Lk, x, y) in best:
            ends[nm].append((x, y, Lk))

    print("routes found: %d" % added)
    if refuse:
        print("refused: %s" % dict(refuse))
    if not apply_:
        print("dry run - nothing written (pass --apply to keep)")
        return 0
    n = 0
    nv = 0
    for (nm, nodes) in made:
        net = b.FindNet(nm)
        for k in range(len(nodes) - 1):
            (Lk, x0, y0), (Ln, x1, y1) = nodes[k], nodes[k + 1]
            if Lk == Ln:
                t = pcbnew.PCB_TRACK(b)
                t.SetStart(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
                t.SetEnd(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
                t.SetWidth(int(TRACK_W * MM))
                t.SetLayer(Lk)
                t.SetNet(net)
                b.Add(t)
                n += 1
            else:
                # layer change at a coincident node pair -> one through via
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
                if MICRO:
                    # stacked F.Cu->In1 microvia: SetViaType BEFORE SetLayerPair,
                    # the order matters in this pcbnew build
                    v.SetViaType(pcbnew.VIATYPE_MICROVIA)
                    v.SetWidth(int(VIA_DIA * MM))
                    v.SetDrill(int(VIA_DRILL * MM))
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.In1_Cu)
                else:
                    v.SetViaType(pcbnew.VIATYPE_THROUGH)
                    v.SetWidth(int(VIA_DIA * MM))
                    v.SetDrill(int(VIA_DRILL * MM))
                    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(net)
                b.Add(v)
                nv += 1
    print("added %d segments and %d vias on %d nets" % (n, nv, added))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(board_path, b)
    print("filled and saved")
    return 0


if __name__ == "__main__":
    sys.exit(main())


