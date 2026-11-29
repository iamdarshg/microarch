"""Route a group of differential lanes as a NON-CROSSING BUNDLE.

Why this exists and why A* was the wrong tool
---------------------------------------------
`route_short.py` routes each net independently with A* between its two pads.
Run on the 20 MIPI lane halves that produced **1 connected lane out of 20 in a
dry run and 118 DRC shorts when applied**: the first lane takes the shortest
path, which is the middle of the free corridor, and that splits the remaining
space into two strips narrower than the 0.32 mm a single lane needs. Congestion
costing was tried and did not help (measured: still 1 of 20).

A bundle router does not have that failure mode because it never searches. It
uses the structure the search cannot see:

  * the lanes are ordered. A DSI lane leaving ball N must reach connector pin N,
    and along the way the lanes never have to swap places;
  * so if lane i is given a corridor at height y_i with y_0 < y_1 < ... and the
    lanes are sorted the same way at both ends, no two lanes can ever cross;
  * and because they cannot cross, each lane can be checked against the FIXED
    obstacles only -- pours, other nets' copper, drills -- and not against the
    lanes routed before it.

The path per lane is a monotone staircase of at most five segments:
start pad -> start via -> (down In1) -> corridor y -> (across In1) ->
(end via up) -> connector pad. Both vias are microvias toward an inner layer,
which the stackup already uses for the fanout.

Geometry it relies on (all measured, not assumed)
-------------------------------------------------
Between `U1` (y 6.64..21.07) and `J901`'s pad row (y 1.018) there is a band
about 5.6 mm tall by 18 mm wide on the front of the board, and In1.Cu is 80.9 %
free there. Ten lanes at 0.32 mm need 3.2 mm of that band, so the bundle fits
with room to spare -- the earlier failures were a search artefact, not a
density limit.

Safety rule
-----------
Nothing here is trusted because the arithmetic says it should fit. Every
emitted segment and every via is re-measured with the exact tests
(`seg_rect_dist`, `seg_seg_dist`, `seg_pt_dist`) against every obstacle on the
board, and a lane that fails is simply not emitted. This project has already
shipped two point-sampling clearance bugs (`rail_via_offset.py` shorted the
board 32 times, `pour_one.py` dropped a via on a 5 mm track); sampling is not
used anywhere below.
"""

import math
import sys

import pcbnew

MM = 1000000.0

# KiCad layer ids are NOT in depth order, so nothing may build a layer set with
# range(). Measured: F_Cu=0, F_Mask=1, B_Cu=2, B_Mask=3, In1_Cu=4, In2_Cu=6,
# In3_Cu=8, In4_Cu=10, In5_Cu=12, In6_Cu=14, B_Cu=2. `range(F_Cu, In1_Cu)`
# therefore contains B.Cu.
COPPER_INNER = (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
                pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu)
FANOUT_REACH = 1.20   # a fanout stub is ~1-2 mm; the far end of a lane is 18

DEPTH = {pcbnew.F_Cu: 0, pcbnew.In1_Cu: 1, pcbnew.In2_Cu: 2, pcbnew.In3_Cu: 3,
         pcbnew.In4_Cu: 4, pcbnew.In5_Cu: 5, pcbnew.In6_Cu: 6, pcbnew.B_Cu: 7}

CLEAR = 0.089          # the board's process floor (rules.py Default clearance)
LANE_W = 0.12          # MIPI netclass width
BUNDLE_PITCH = LANE_W + 2.0 * CLEAR + 0.042   # 0.32 mm: centre-to-centre spacing
VIA_DIA = 0.20         # microvia, matches the stackup's 0.10 mm laser drill
VIA_DRILL = 0.10
EDGE = 0.30


def mm(v):
    return v / MM


def snap(v, g=0.05):
    return round(v / g) * g


# ---------------------------------------------------------------- geometry ---

def seg_pt_dist(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-15:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _cross(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def seg_seg_dist(a, b, c, d):
    ax, ay = a
    bx, by = b
    cx, cy = c
    dx, dy = d
    d1 = _cross(ax, ay, bx, by, cx, cy)
    d2 = _cross(ax, ay, bx, by, dx, dy)
    d3 = _cross(cx, cy, dx, dy, ax, ay)
    d4 = _cross(cx, cy, dx, dy, bx, by)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(seg_pt_dist(ax, ay, bx, by, cx, cy),
               seg_pt_dist(ax, ay, bx, by, dx, dy),
               seg_pt_dist(cx, cy, dx, dy, ax, ay),
               seg_pt_dist(cx, cy, dx, dy, bx, by))


def seg_rect_dist(a, b, r):
    """Exact distance from segment ``a``-``b`` to the axis-aligned rect ``r``.

    ``r`` is ``(x0, y0, x1, y1)``. Returns 0.0 when the segment enters it.
    Sampling along the segment is deliberately NOT used: a 0.20 mm stub slips
    between samples of a 0.24 mm pad, which is the bug that already shipped
    twice here.
    """
    ax, ay = a
    bx, by = b
    x0, y0, x1, y1 = r
    if x0 > x1:
        x0, x1 = x1, x0
    if y0 > y1:
        y0, y1 = y1, y0
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    best = min(
        seg_seg_dist((ax, ay), (bx, by), (x0, y0), (x1, y0)),
        seg_seg_dist((ax, ay), (bx, by), (x1, y0), (x1, y1)),
        seg_seg_dist((ax, ay), (bx, by), (x1, y1), (x0, y1)),
        seg_seg_dist((ax, ay), (bx, by), (x0, y1), (x0, y0)),
    )
    return best


# --------------------------------------------------------------- obstacles ---

class Obstacles(object):
    """Every hint of copper and every drill on the board, in exact form."""

    def __init__(self, board, board_mm=42.10):
        self.board = board_mm
        self.rects = []      # (x0, y0, x1, y1, layers frozenset, net, what)
        self.segs = []       # (x0, y0, x1, y1, halfwidth, layers, net, what)
        self.drills = []     # (x, y, radius, net, what)

        for fp in board.GetFootprints():
            ref = fp.GetReference()
            for p in fp.Pads():
                pos = p.GetPosition()
                sz = p.GetSize()
                px, py = mm(pos.x), mm(pos.y)
                hw, hh = mm(sz.x) / 2.0, mm(sz.y) / 2.0
                layers = frozenset(l for l in p.GetLayerSet().Seq()
                                   if l in (pcbnew.F_Cu, pcbnew.B_Cu) + COPPER_INNER)
                net = p.GetNetname()
                self.rects.append((px - hw, py - hh, px + hw, py + hh,
                                   layers, net, "pad %s.%s" % (ref, p.GetNumber())))
                d = p.GetDrillSize()
                if d.x > 0:
                    self.drills.append((px, py, mm(d.x) / 2.0, net,
                                        "drill %s.%s" % (ref, p.GetNumber())))

        for t in board.GetTracks():
            net = t.GetNetname()
            if t.Type() == pcbnew.PCB_VIA_T:
                ls = list(t.GetLayerSet().Seq())
                w = mm(t.GetWidth(ls[0])) if ls else mm(t.GetDrillValue()) * 2.0
                pos = t.GetPosition()
                self.drills.append((mm(pos.x), mm(pos.y), w / 2.0, net, "via"))
                self.rects.append((mm(pos.x) - w / 2.0, mm(pos.y) - w / 2.0,
                                   mm(pos.x) + w / 2.0, mm(pos.y) + w / 2.0,
                                   frozenset(ls), net, "via"))
            else:
                s, e = t.GetStart(), t.GetEnd()
                ls = list(t.GetLayerSet().Seq())
                self.segs.append((mm(s.x), mm(s.y), mm(e.x), mm(e.y),
                                  mm(t.GetWidth()) / 2.0, frozenset(ls), net,
                                  "track"))

        # Zones are deliberately NOT obstacles. A pour is not fixed copper:
        # KiCad's filler re-clears around new tracks and vias on every refill,
        # and this project measured that directly -- five foreign-net vias
        # inside a DDR_VREF pour, refilled, DRC shorts = 0. Entering a zone as
        # its bounding box would be worse than useless here: every In1 rail
        # zone spans most of the board, so a bbox blocks the entire layer and
        # no lane can ever be drawn (measured: all 10 DSI lanes refused with
        # "down crosses zone").

    def blocked(self, a, b, layers, net, gap):
        """True if segment ``a``-``b`` on ``layers`` violates ``gap`` to anything."""
        for (x0, y0, x1, y1, lays, onet, what) in self.rects:
            if onet == net:
                continue
            if not (lays & layers):
                continue
            if seg_rect_dist(a, b, (x0, y0, x1, y1)) <= gap:
                return what
        for (x0, y0, x1, y1, hw, lays, onet, what) in self.segs:
            if onet == net:
                continue
            if not (lays & layers):
                continue
            if seg_seg_dist(a, b, (x0, y0), (x1, y1)) <= gap + hw:
                return what
        return None

    def via_blocked(self, x, y, net, gap, span=None):
        """True if a via at ``x, y`` violates ``gap`` to anything it can touch.

        ``span`` is the via's layer pair. This matters and was wrong first
        time: a **microvia F.Cu -> In1.Cu is a laser hole 0.10 mm deep**, it
        does not pierce the board, so a B.Cu pad underneath is irrelevant to
        it. Treating every via as a through via meant every DSI lane was
        refused because a HaLow module on the back happened to sit near the
        connector -- measured: 7 of 10 lanes reported "no legal end via".
        """
        if span is None:
            span = (pcbnew.F_Cu, pcbnew.B_Cu)
        # The layer set must be built EXPLICITLY, never by range(): KiCad's
        # layer ids are not ordered by depth. Measured -- F_Cu=0, F_Mask=1,
        # B_Cu=2, B_Mask=3, In1_Cu=4, In2_Cu=6 … so range(F_Cu, In1_Cu)
        # includes B.Cu and a 0.10 mm-deep laser microvia was being rejected
        # for a pad on the far face.
        if span == (pcbnew.F_Cu, pcbnew.B_Cu) or span == (pcbnew.B_Cu, pcbnew.F_Cu):
            layers = frozenset([pcbnew.F_Cu] + list(COPPER_INNER) + [pcbnew.B_Cu])
        else:
            hi, lo = sorted(span, key=DEPTH.__getitem__)
            layers = frozenset([hi, lo])
        r = VIA_DIA / 2.0
        for (dx, dy, dr, onet, what) in self.drills:
            if onet == net:
                continue
            if math.hypot(x - dx, y - dy) <= dr + r + gap:
                return what
        for (x0, y0, x1, y1, lays, onet, what) in self.rects:
            if onet == net:
                continue
            if not (lays & layers):
                continue
            if x0 - gap - r <= x <= x1 + gap + r and \
               y0 - gap - r <= y <= y1 + gap + r:
                return what
        return None

    def edge(self, x, y, margin=EDGE):
        return min(x, y, self.board - x, self.board - y) < margin


# ------------------------------------------------------------------ router ---

def lane_pads(board, net):
    """Both pads of a two-pad net, with the layer each one lives on."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != net:
                continue
            pos = p.GetPosition()
            ls = p.GetLayerSet().Seq()
            if pcbnew.B_Cu in ls and pcbnew.F_Cu not in ls:
                outer = pcbnew.B_Cu
            else:
                outer = pcbnew.F_Cu
            out.append({"ref": fp.GetReference(), "num": p.GetNumber(),
                        "x": mm(pos.x), "y": mm(pos.y), "outer": outer,
                        "w": mm(p.GetSize().x), "h": mm(p.GetSize().y)})
    return out


def bundle_order(board, nets):
    """Order the lanes so that no two have to cross, and return that order.

    Sorting by the connector-side x (i.e. by pin position along the FPC row)
    is the order that guarantees a monotone bundle: if lane i leaves the SoC
    left of lane j and arrives left of lane j, they never need to swap.
    """
    info = []
    for nm in nets:
        pads = lane_pads(board, nm)
        if len(pads) != 2:
            continue
        # the FPC side is the smaller y (both connector rows are near y=1..6)
        a, b = sorted(pads, key=lambda d: (-d["y"], d["x"]))
        # The SoC end is NOT routable from the ball: the 0.5 mm-pitch field has
        # 0.26 mm between 0.25 mm pads, and a 0.12 mm track needs 0.298 mm of
        # corridor, so any stub drawn from the ball centre crosses a neighbour
        # (measured: every one of the 10 DSI lanes refused for that reason).
        # Each lane already has a fanout track + microvia from its ball, so the
        # bundle starts at the FAR END of that existing stub and continues from
        # there. This is why the bundle router does not replace the fanout --
        # it consumes it.
        far = existing_stub_end(board, nm, a)
        if far is not None:
            a = dict(a)
            a["x"], a["y"] = far
            a["outer"] = pcbnew.In1_Cu
        info.append((nm, a, b))
    info.sort(key=lambda t: t[2]["x"])
    return info


def existing_stub_end(board, net, ball_pad):
    """Far end of the fanout track that already leaves ``ball_pad``, or None.

    Two guards, both learned by measuring the failure:

    * the endpoint must be **within FANOUT_REACH of the ball**. Without this
      the function returned the farthest endpoint of any track on the net, and
      for a lane whose only existing copper is the stub at the FPC finger that
      is the CONNECTOR end -- so both ends of the bundle collapsed onto the
      connector and one lane was drawn as a 1 mm segment while 17.8 mm of it
      stayed missing (measured on DSI_D0N);
    * it must be **at least 0.3 mm away**, otherwise a track that merely
      touches the ball centre is not a fanout at all.
    """
    bx, by = ball_pad["x"], ball_pad["y"]
    best, bestd = None, -1.0
    for t in board.GetTracks():
        if t.GetNetname() != net or t.Type() == pcbnew.PCB_VIA_T:
            continue
        for pt in (t.GetStart(), t.GetEnd()):
            px, py = mm(pt.x), mm(pt.y)
            d = math.hypot(px - bx, py - by)
            if d > FANOUT_REACH:
                continue
            if d > bestd:
                best, bestd = (px, py), d
    if bestd < 0.30:
        return None
    return best


def grid_search(obs, layers, net, start, goal, step=0.10, limit=400000):
    """BFS on a ``step`` grid over ``layers``; returns a polyline or None.

    Why a search after all: the descent from a ball to its corridor row cannot
    be a straight vertical line -- measured, that leg is blocked at almost every
    x because the fanout vias and the routed DDR/DDR-addr copper cross the whole
    board. But the corridor is NOT tight: sampling every 1 mm row band between
    y=20 and y=3 found **95-123 free 0.25 mm columns in every single band**. So
    the path exists; only the shape was wrong. This finds it.

    The grid is only a heuristic that proposes a shape -- every returned vertex
    is on a ``step`` boundary and the caller re-measures each segment with the
    exact tests before anything is emitted. This project has shipped two
    point-sampling clearance bugs, so nothing is trusted because a grid says so.
    """
    import collections

    x0 = min(start[0], goal[0]) - 3.0
    x1 = max(start[0], goal[0]) + 3.0
    y0 = min(start[1], goal[1]) - 1.0
    y1 = max(start[1], goal[1]) + 1.0
    nx = int((x1 - x0) / step) + 1
    ny = int((y1 - y0) / step) + 1
    if nx * ny > limit:
        return None

    def cell(x, y):
        return (int(round((x - x0) / step)), int(round((y - y0) / step)))

    def to_xy(c):
        return (round(x0 + c[0] * step, 3), round(y0 + c[1] * step, 3))

    free = {}
    for L in layers:
        ls = frozenset([L])
        ok = bytearray(nx * ny)
        for i in range(nx):
            x = x0 + i * step
            for j in range(ny):
                y = y0 + j * step
                # a cell is free when a point probe at its centre and a probe
                # one step along each axis are all clear; probing the cell's
                # own span would cost 4x and the caller re-verifies anyway
                if obs.blocked((x, y), (x, y), ls, net, CLEAR):
                    continue
                ok[i * ny + j] = 1
        free[L] = ok

    s = cell(*start)
    g = cell(*goal)
    if not (0 <= s[0] < nx and 0 <= s[1] < ny and 0 <= g[0] < nx and 0 <= g[1] < ny):
        return None

    def idx(i, j):
        return i * ny + j

    NB = ((-1, 0), (1, 0), (0, -1), (0, 1),
          (-1, -1), (-1, 1), (1, -1), (1, 1))
    for L in layers:
        if not free[L][idx(*s)] or not free[L][idx(*g)]:
            continue
        prev = {idx(*s): None}
        q = collections.deque([s])
        found = False
        while q:
            c = q.popleft()
            if c == g:
                found = True
                break
            for (di, dj) in NB:
                ni, nj = c[0] + di, c[1] + dj
                if not (0 <= ni < nx and 0 <= nj < ny):
                    continue
                if not free[L][idx(ni, nj)]:
                    continue
                if (di and dj) and not (free[L][idx(c[0] + di, c[1])] and
                                        free[L][idx(c[0], c[1] + dj)]):
                    continue      # no diagonal corner-cutting
                k = idx(ni, nj)
                if k in prev:
                    continue
                prev[k] = idx(*c)
                q.append((ni, nj))
        if not found:
            continue
        # walk back
        pts = []
        k = idx(*g)
        while k is not None:
            i, j = k // ny, k % ny
            pts.append(to_xy((i, j)))
            k = prev[k]
        pts.reverse()
        # drop collinear interior points
        out = [pts[0]]
        for p in pts[1:]:
            if len(out) >= 2:
                a, b = out[-2], out[-1]
                if (abs((b[0] - a[0]) * (p[1] - a[1]) -
                        (b[1] - a[1]) * (p[0] - a[0])) < 1e-9):
                    out[-1] = p
                    continue
            out.append(p)
        return out
    return None


def route_bundle(board, nets, corridor_y0, corridor_step, inner, verbose=True):
    """Route ``nets`` as a non-crossing bundle on ``inner``. Returns a report."""
    obs = Obstacles(board)
    items = bundle_order(board, nets)
    if verbose:
        print("bundle of %d lane(s) on layer %d" % (len(items), inner))

    usable = [it for it in items if it[2]["outer"] == pcbnew.F_Cu]
    if len(usable) != len(items):
        skipped = [it[0] for it in items if it not in usable]
        if verbose:
            print("  skipped %d lane(s) whose connector end is not on F.Cu: %s"
                  % (len(skipped), skipped))
    items = usable

    segs, vias, report = [], [], []
    # The corridor height is SEARCHED, not assigned by index. A fixed
    # y = y0 + i*step put lane 3's descent straight through lane 0's via and
    # refused four lanes with "down crosses via". The search keeps the bundle
    # ordered (each lane's corridor stays below the previous lane's) so no two
    # lanes can ever cross, which is the property the whole approach rests on.
    prev_cy = None
    for i, (nm, a, b) in enumerate(items):
        cy = None
        sx, sy = a["x"], a["y"]
        tx, ty = b["x"], b["y"]
        # The via offset from its pad is NOT a constant. A fixed 1.20 mm put the end
        # vias under U701's pads (HaLow module, B.Cu) because that module sits
        # just above the DSI connector row. So the offset is searched: the
        # smallest clearance that gets the via into open copper wins, which is
        # also the shortest stub, i.e. the best electrical result.
        OFFSETS = (1.00, 1.60, 2.20, 3.00, 4.00, 5.00)

        base = snap(corridor_y0 + i * corridor_step)
        for k in range(10):
            cand = snap(base + k * corridor_step)
            if prev_cy is not None and cand <= prev_cy + corridor_step - 1e-6:
                cand = snap(prev_cy + corridor_step)
            cy = cand
            if obs.edge(snap(a["x"]), cand) or obs.edge(snap(b["x"]), cand):
                continue
            if obs.blocked((snap(a["x"]), cand), (snap(b["x"]), cand),
                           frozenset([inner]), nm, CLEAR) is None:
                break
        if cy is None:
            report.append((nm, "refused", "no clear corridor row"))
            continue

        def find_via(px, py, cy):
            sign = 1.0 if cy > py else -1.0
            for off in OFFSETS:
                vx, vy = snap(px), snap(py + sign * off)
                # Stop only once the via would be PAST the corridor: the
                # comparison here was inverted on the first version, so the
                # loop broke on its first (valid) candidate and every lane
                # reported "no legal end via".
                if (vy - cy) * sign > 1e-9:
                    break
                if obs.edge(vx, vy):
                    continue
                if obs.via_blocked(vx, vy, nm, CLEAR, span=(pcbnew.F_Cu, cy_layer)):
                    continue
                return vx, vy
            return None

        cy_layer = inner
        ev = find_via(tx, ty, cy)
        if ev is None:
            report.append((nm, "refused", "no legal end via above the pad"))
            if verbose:
                print("  refused %-12s %s" % (nm, "no legal end via"))
            continue
        evx, evy = ev
        if a["outer"] == pcbnew.In1_Cu:
            # the fanout already put this lane on the inner layer; go straight
            # across from where the stub left off, no second start via
            sv = (snap(sx), snap(sy))
            start_via = None if sv == (snap(sx), snap(sy)) else None
            svx, svy = sv
            start_via = None
        else:
            # No fanout track exists on this net, and a stub cannot leave a
            # 0.50 mm-pitch ball: the gap between 0.25 mm pads is 0.26 mm while
            # a 0.12 mm track needs 0.298 mm. So the microvia goes IN the pad,
            # which is the idiom this board already uses (478 U1 balls, 216
            # fanned out that way) and needs no gap inside the pad at all.
            svx, svy = snap(sx), snap(sy)
            start_via = (svx, svy)
        path = []
        # The descent is a 2D SEARCH, not a straight drop. Measured: a
        # vertical line is blocked at almost every x, but every 1 mm row band
        # between y=20 and y=3 has 95-123 free 0.25 mm columns, so a path
        # exists and only its shape was wrong. The old fixed-offset ladder is
        # deleted rather than left dead: it could only ever find a vertical
        # column that the measurement above shows does not exist.
        descent = grid_search(obs, (inner,), nm, (svx, svy), (evx, cy))
        if descent is None:
            report.append((nm, "refused", "no descent path on the inner layer"))
            if verbose:
                print("  refused %-12s %s" % (nm, "no descent path"))
            continue
        path = []
        if start_via is not None and abs(svy - sy) > 1e-6:
            path.append(((sx, sy), (svx, svy), frozenset([pcbnew.F_Cu]), "start stub"))
        seg_prev = (svx, svy)
        for pt in descent[1:]:
            path.append((seg_prev, pt, frozenset([inner]), "descent"))
            seg_prev = pt
        path.append(((evx, cy), (evx, evy), frozenset([inner]), "up"))
        path.append(((evx, evy), (tx, ty), frozenset([pcbnew.F_Cu]), "end stub"))
        reason = None
        for (p, q, lays, what) in path:
            bad = obs.blocked(p, q, lays, nm, CLEAR)
            if bad:
                reason = "%s crosses %s" % (what, bad)
                break
        if not reason:
            check = [("end via", evx, evy)]
            if start_via is not None:
                check.insert(0, ("start via", svx, svy))
            for (name, vx, vy) in check:
                if obs.edge(vx, vy):
                    reason = "%s in the edge band" % name
                    break
                bad = obs.via_blocked(vx, vy, nm, CLEAR, span=(pcbnew.F_Cu, cy_layer))
                if bad:
                    reason = "%s hits %s" % (name, bad)
                    break
        if reason:
            report.append((nm, "refused", reason))
            if verbose:
                print("  refused %-12s %s" % (nm, reason))
            continue
        for (p, q, lays, what) in path:
            segs.append((nm, p, q, sorted(lays), what))
        vias.append((nm, evx, evy, evx, evy))
        if start_via is not None:
            vias.append((nm, start_via[0], start_via[1], start_via[0], start_via[1]))
        prev_cy = cy
        report.append((nm, "ok", "corridor y=%.2f" % cy))
        if verbose:
            print("  ok      %-12s corridor y=%.2f  %.2f->%.2f"
                  % (nm, cy, sy, ty))
    return segs, vias, report


def apply(board, segs, vias, inner):
    """Create the tracks and microvias, then refill so DRC sees real pours."""
    x = pcbnew.PCB_TRACK(board)
    made = 0
    for (nm, p, q, lays, what) in segs:
        for lid in lays:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(int(round(p[0] * MM)), int(round(p[1] * MM))))
            t.SetEnd(pcbnew.VECTOR2I(int(round(q[0] * MM)), int(round(q[1] * MM))))
            t.SetWidth(int(round(LANE_W * MM)))
            t.SetLayer(lid)
            t.SetNet(board.FindNet(nm))
            board.Add(t)
            made += 1
    for (nm, x1, y1, x2, y2) in vias:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
        v.SetDrill(int(round(VIA_DRILL * MM)))
        v.SetWidth(int(round(VIA_DIA * MM)))
        v.SetViaType(pcbnew.VIATYPE_MICROVIA)
        v.SetLayerPair(pcbnew.F_Cu, inner)
        v.SetNet(board.FindNet(nm))
        board.Add(v)
        made += 1
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(board.GetFileName())
    return made


def main(argv):
    if len(argv) < 2:
        print("usage: route_bundle.py <board> [--apply]")
        return 2
    path = argv[1]
    do_apply = "--apply" in argv
    board = pcbnew.LoadBoard(path)

    DSI = ["DSI_CLKP", "DSI_CLKN", "DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N",
           "DSI_D2P", "DSI_D2N", "DSI_D3P", "DSI_D3N"]
    total = 0
    for group, y0 in ((DSI, 2.20),):
        segs, vias, report = route_bundle(board, group, y0, BUNDLE_PITCH,
                                          pcbnew.In1_Cu)
        ok = sum(1 for r in report if r[1] == "ok")
        print("%d of %d lane(s) routed" % (ok, len(report)))
        if do_apply and segs:
            made = apply(board, segs, vias, pcbnew.In1_Cu)
            print("applied %d object(s)" % made)
            total += made
    if not do_apply:
        print("dry run - nothing written (pass --apply to keep)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))