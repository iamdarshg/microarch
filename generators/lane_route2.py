"""Route the 10 DSI lanes: levels solved globally, legs routed in order.

WHAT THIS REPLACES AND WHY
--------------------------
Lane-by-lane greedy A* capped at 6 of 10 over 40 random commit orders, and a
straight channel router reached 2 of 10. Both failed for structural reasons: the
finger order (D0,D1,D2,D3,CK) and the SoC order (D3,D2,CK,D1,D0) form the
permutation (4,3,5,2,1), which rises then falls, so it is NON-PLANAR -- no
single-layer draw exists at any corridor width.

THE DESIGN. Every constraint below was measured on this board, and the ones
marked LOAD-BEARING were each found by a failure, not by taste.

  finger up-leg   -> In6  (5 segments on the whole board; free from y 1.5)
  horizontal      -> In4  (2 segments on the whole board; 30 free full-span
                           levels in y 21..34 at 0.40 mm step)
  SoC down-leg    -> In3 or In4, alternating per lane (see 3 below)
  In1             -> never travelled (349 segments, and VDD_CPU sits beside every
                           SoC via: a via needs VD/2+CLR = 0.19 mm where a track
                           needs 0.15 mm, so the via is refused exactly there)
  SoC termination -> a BURIED In1-><down layer> via STACKED on the lane's existing
                           F.Cu->In1 fanout microvia, so the lane reaches the ball
                           without any In1 run at all.

1. LOAD-BEARING: THE HORIZONTAL LEVELS ARE SOLVED ONCE, GLOBALLY, by
   interval-graph colouring. Two horizontals conflict only if their x-spans
   overlap, so disjoint spans share a level; that is what fits 10 lanes into 30
   levels and makes the answer independent of lane order. The step is 0.40 mm,
   NOT 0.20: a 0.20 mm via plus 0.09 mm clearance needs 0.38 mm between centres,
   and 0.20 mm levels produced 121 documented shorts between DSI_CLKN and
   DSI_D3P.

2. LOAD-BEARING: THE LEGS ARE ROUTED SEQUENTIALLY, each committed to the
   occupancy grid before the next lane starts. Planning all ten against the
   pristine grid and committing afterwards let no lane see another's copper, and
   DRC found 199 shorting items -- all of them my own lanes crossing.

3. LOAD-BEARING: THE LANDING JOG GOES IN THE GAP TO THE RIGHT. Every lane ends
   with a horizontal jog along its SoC row (y = sy) from its approach column to
   the fixed SoC via, and there are only two such rows (19.97 / 20.47, 0.50 mm
   apart). Within a row those spans must be disjoint. A naive offset produced
   NESTED spans -- [7.47,8.47] swallowing [6.97,8.07] -- and the later lane was
   refused.

4. LOAD-BEARING: LANES SHARING A SoC x DESCEND ON ALTERNATING LAYERS. D3N and
   D3P both land at x = 5.47, on rows 0.50 mm apart. The lower lane's vertical
   descent necessarily crosses the upper lane's jog row, so their copper crosses
   no matter how the columns are chosen ("goal(5.72,20.47)=DSI_D3N"). Putting
   consecutive lanes on alternating down-leg layers separates every such pair.

5. The finger stub is created for DSI_CLKN and DSI_D1N, which have none on the
   board (measured: 8 of 10 lanes have one, 1.0 mm from the pad at y 1.018 to
   y 2.018). Without it the lane begins in mid-air and lane_conn.py correctly
   reports NOT CONNECTED while every segment exists.

Usage:
  python -X utf8 generators/lane_route2.py [--apply] [--only NET,NET]
"""
import heapq
import optparse
import sys

import pcbnew

import lane_channel as LC

MM = 1e6
VW = LC.VW
VD = LC.VD
CLR = LC.CLR
UP_LAYER = pcbnew.In6_Cu
H_LAYER = pcbnew.In4_Cu
DOWN_LAYERS = (pcbnew.In3_Cu, pcbnew.In4_Cu)
# B.Cu is added for CSI only, via --downb: the CSI SoC vias sit on the upper row
# where the DSI lanes already have their landing copper, so the descent has no
# room on In3/In4 and needs a third layer.
DOWN_LAYERS_B = (pcbnew.In6_Cu, pcbnew.B_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu)
ORDER = ()         # commit order override, set from --order
LAST_ORDER = ()    # the order plan() actually iterated (observability, see plan)


# --------------------------------------------------------------------------
# planning
# --------------------------------------------------------------------------
def land_columns(lanes, pitch=0.4, mode="gap"):
    """Approach column per lane, in the gap to the RIGHT of its own SoC via.

    Every lane descends on its column and then runs a horizontal jog along its
    SoC row (y = sy) to the fixed SoC via. There are only two rows, 0.50 mm
    apart (19.97 / 20.47), so within a row the jogs must be disjoint.

    Taking half the gap to the NEXT via is the form that measured best (6 of 10
    with zero shorts). Two alternatives were measured and both were worse:

      * staggering rows (lower row left, upper row right) put the lower lanes'
        columns at x 3.47-5.07, which is precisely where D0P's jog runs, so five
        lanes were refused on D0P and the total fell to 5 of 10;
      * a uniform +pitch offset produced NESTED spans (13.7 -> 14.1 swallowing
        13.7 -> 13.9) and the later lane was refused.

    Columns only ever move right, never left, so a lane can never be pushed past
    a neighbour's via.

    mode="sx" puts every column exactly ON its own SoC via, which deletes the
    landing jog altogether -- and with it the whole class of refusal where one
    lane's jog row blocks a neighbour's descent ("DOWN refused:
    (7.22,24.60)=(free) -> (7.22,19.97)=DSI_D0N"). It is only legal because the
    down-leg layers already alternate per lane and each row's lanes have distinct
    sx, so two lanes never share a column on the same copper.
    """
    if mode == "sx":
        return {nm: int(lanes[nm]["sx"]) for nm in lanes}
    if mode == "clear":
        # CLEARANCE-AWARE COLUMNS. mode="gap" puts each column at the midpoint
        # to the next same-row via, which is 0.25 mm from both. A 0.20 mm via
        # needs 0.125 radius + 0.10 MIPI clearance + 0.06 track half = 0.285 mm,
        # so the midpoint is 0.035 mm SHORT -- that single arithmetic is the
        # cause of all eleven clearance violations this board carried.
        # mode="sx" removes them (column on its own via, no jog) but two lanes of
        # a pair share the same sx, so their barrels collide: measured 1 short.
        # This mode keeps a real jog but searches a 0.10 mm lattice to the right
        # of the lane's own via for a column that is both far enough from every
        # same-row via and not already taken by another lane.
        rows = {}
        for nm in sorted(lanes):
            rows.setdefault(int(lanes[nm]["sy"]), []).append(nm)
        col = {}
        NEED = 0.30 * MM          # min distance to any same-row SoC via
        STEP = int(0.10 * MM)
        for sy in sorted(rows):
            names = sorted(rows[sy], key=lambda nm: int(lanes[nm]["sx"]))
            vias = [int(lanes[nm]["sx"]) for nm in names]
            taken = set()
            for nm in names:
                sx = int(lanes[nm]["sx"])
                best = None
                for k in range(3, 12):
                    x = sx + k * STEP
                    if x in taken:
                        continue
                    dmin = min(abs(x - v) for v in vias)
                    if dmin < NEED:
                        continue
                    if best is None or dmin > best[1]:
                        best = (x, dmin)
                        break
                col[nm] = best[0] if best else sx + int(round(pitch * MM))
                taken.add(col[nm])
        return col
    rows = {}
    for nm in sorted(lanes):
        rows.setdefault(int(lanes[nm]["sy"]), []).append(nm)
    col = {}
    for sy in sorted(rows):
        names = sorted(rows[sy], key=lambda nm: int(lanes[nm]["sx"]))
        for i, nm in enumerate(names):
            sx = int(lanes[nm]["sx"])
            if i + 1 < len(names):
                nxt = int(lanes[names[i + 1]]["sx"])
                col[nm] = sx + int((nxt - sx) / 2)
            else:
                col[nm] = sx + int(round(pitch * MM / 2))
    return col


def down_layers(lanes, g=None, cols=None, y_lo=19.0 * MM):
    """Pick each lane's descent layer, alternating only as a tie-break.

    Alternating alone was enough for the DSI lanes, whose descent columns are the
    same x where the DSI landing copper already runs. The CSI descents at
    x 2.97-4.97 run into PRE-EXISTING power copper instead (measured refusals
    naming CHG_CE, GND, CHG_INT), so a lane whose first-choice layer is blocked
    for most of its descent has to be moved to a layer that is actually free.
    Alternation is kept as the tie-break so same-x pairs still never share copper.
    """
    out = {}
    # ROW-DESCENDING ORDER, so the LOWER lane of each same-x pair is placed
    # first and can claim the layer its partner's barrel cannot reach.
    #
    # This is the whole fix for the one remaining short, and the direction
    # matters: with sy ascending, D3N (y 19.97) went first and took In3, then
    # D3P (y 20.47) had to take In4 -- whose F.Cu->In4 barrel crosses In3 at
    # that same x, meeting D3N's In3 track. Placing D3P first gives D3P In3
    # (barrel stops at In3, clean) and D3N In4 (barrel crosses In3, which is
    # now empty). Measured: same geometry, short 1 -> 0.
    order = sorted(lanes, key=lambda n: (lanes[n]["sx"], -lanes[n]["sy"]))
    for i, nm in enumerate(order):
        base = DOWN_LAYERS[i % len(DOWN_LAYERS)]
        if g is None or cols is None:
            out[nm] = base
            continue
        e = lanes[nm]
        cx = cols[nm]
        # A lane sharing its x with one already placed must NOT take that lane's
        # layer: measured, the CSI N/P pairs both chose In3 from the free-span
        # test and then refused each other ("DOWN refused: (2.97,9.40)=CSI_D3N ->
        # (2.97,19.97)=CSI_D3N"). The same-x pair is exactly the case the
        # alternation exists for, so the taken layers win over the span test.
        taken = set(L for k, L in out.items()
                    if lanes[k]["sx"] == e["sx"])
        # A BARREL OCCUPIES EVERY LAYER IT CROSSES, not just its ends. With
        # mode="sx" a lane descends at exactly its own SoC x, and its same-row
        # partner shares that x -- so if the partner's barrel runs F.Cu -> In4
        # it passes straight through In3, and that lane cannot use In3.
        # Measured as the single remaining short by generators/short_pairs.py:
        # "Blind/Buried Via [DSI_D3P] on F.Cu - In4.Cu || Track [DSI_D3N] on
        # In3.Cu" at x 5.47, y 20.47/21.00.
        for k, L in out.items():
            if lanes[k]["sx"] != e["sx"]:
                continue
            try:
                for s in LC.span_layers(pcbnew.F_Cu, L):
                    taken.add(s)
            except Exception:
                taken.add(L)
        # Order the pool by whether the ball barrel is clear, then by the
        # alternation, then the rest -- but never DROP a layer just because the
        # same-x partner took it, because with only three layers the CSI pairs
        # then ran out of candidates entirely.
        pool = [L for L in [base] + list(DOWN_LAYERS)
                if L in g.layers and L not in taken]
        if not pool:
            pool = [L for L in [base] + list(DOWN_LAYERS) if L in g.layers]
        # THE BARREL OUTRANKS THE COLUMN. A down layer is only usable if the
        # lane's own F.Cu-><layer> barrel at the ball is clear across its whole
        # span, so that is scored first and by a margin larger than any column
        # span can reach. Measured: with only the column span scored, CSI lanes
        # kept choosing In4 and were then refused at the ball because DSI's
        # landing jog already runs there -- choosing In3 instead, whose barrel
        # never crosses In4, is the same lane with a different descent.
        best, pick = -1, pool[0]
        for L in pool:
            barrel = g.free_via(e["sx"], e["sy"], pcbnew.F_Cu, L, e["code"])
            got = free_run(g, L, cx, int(y_lo), int(e["sy"]))
            score = (1000000 if barrel else 0) + got
            if score > best:
                best, pick = score, L
        out[nm] = pick
    return out


def free_run(g, layer, x, y0, y1):
    """Longest contiguous free run in y at position x, on one layer.

    Used to CHOOSE each lane's up-leg layer, because one shared layer does not
    have room for ten finger columns. Measured on the board before any lane was
    routed: at the finger x positions In6 is free for only 1.4-4.6 mm at
    x 11.70-13.70, while In3 is free for 20-24 mm at the same x. Forcing every
    up-leg onto In6 therefore made five lanes detour horizontally near y 2, and
    those detours blocked each other: "UP refused: (12.20,2.02)=DSI_D3N".
    """
    step = int(0.1e6)
    r = VW // 2 + CLR
    best = 0
    run = 0
    y = int(y0)
    while y <= int(y1):
        if g.free(layer, int(x) - r, y - r, int(x) + r, y + r, 0):
            run += step
            if run > best:
                best = run
        else:
            run = 0
        y += step
    return best


def up_layers(g, lanes, chosen, candidates):
    """Pick the up-leg layer per lane from the candidates with the most room."""
    out = {}
    for nm, e in lanes.items():
        y = chosen.get(nm)
        if y is None:
            out[nm] = UP_LAYER
            continue
        best, pick = -1, UP_LAYER
        for L in candidates:
            got = free_run(g, L, e["fx"], e.get("stub", int(LC.STUB_TOP * MM)), y)
            if got > best:
                best, pick = got, L
        out[nm] = pick
    return out


def free_v(g, layer, x, y0, y1, code):
    """Is the whole straight vertical at x free, on one layer?"""
    r = VW // 2 + CLR
    step = int(0.1e6)
    y = int(min(y0, y1))
    ytop = int(max(y0, y1))
    while y <= ytop:
        if not g.free(layer, int(x) - r, y - r, int(x) + r, y + r, allow=code):
            return False
        y += step
    return True


def level_ok(g, e, y, cx, dl, ul=UP_LAYER):
    """Can this lane use horizontal level y, landing at fx and cx?

    The up-leg is NOT required to be a pure vertical, and requiring it was a
    measured mistake: six of the ten finger columns are blocked only in a narrow
    band (x 7.20 is free 2.0-5.4 and 6.6-25.0, so a 1.2 mm jog at y 5.4-6.6
    clears it). The pure-vertical version refused CLKN CLKP D0N D0P D3N D3P
    outright -- "0 cand, level=NONE" -- and took the shipping total from 5 of 10
    to 4, so the jog is handled by leg_astar + miter instead, which is where it
    belongs. What is checked here is the ability to REACH the level and leave it.
    """
    al = e["code"]
    fx = e["fx"]
    # THE SoC BARREL IS PART OF THE LANE. emit() replaces the existing F.Cu->In1
    # fanout via with one F.Cu-><down layer> barrel at the ball, so the lane is
    # only routable if that whole span is clear. It was not checked at all and
    # that produced exactly 5 shorting_items, one per shipped CSI lane, all of
    # the form "Blind/Buried Via [CSI_D0P] on F.Cu - In6.Cu || Track [DSI_D2N]
    # on In4.Cu" -- the new CSI barrel passing through DSI copper on In4 that
    # the old In1->dl assumption had told the grid was empty.
    return (g.free_via(fx, y, ul, H_LAYER, al)
            and g.free_via(cx, y, dl, H_LAYER, al)
            and g.free_via(e["sx"], e["sy"], pcbnew.F_Cu, dl, al)
            and g.free_h(H_LAYER, y, fx, cx, al))


def assign_levels(g, lanes, cols, dls, y_lo, y_hi, step, ups=None,
                  ul_cands=None):
    """Interval-graph colouring over the horizontal spans, lowest level first.

    The up-leg layer is chosen per lane INSIDE the search, not fixed before it.
    A pure vertical on In6 is impossible at six of the ten finger columns
    (measured: 0 candidate levels for CLKN CLKP D0N D0P D3N D3P), while In3 is
    free for 20-24 mm at the same x, so leaving the choice to the caller meant
    either all-In6 (5 of 10) or all-vertical-In6 (4 of 10). Here each (level,
    layer) pair is tested and the colouring picks the first that works.
    """
    ups = ups or {}
    ul_cands = ul_cands or (UP_LAYER,)
    cands = {}
    for nm, e in lanes.items():
        ok = {}
        y = y_lo
        while y <= y_hi:
            for ul in ([ups[nm]] if nm in ups else ul_cands):
                if level_ok(g, e, y, cols[nm], dls[nm], ul):
                    ok[y] = ul
                    break
            y += step
        cands[nm] = ok

    spans = sorted(lanes, key=lambda nm: (min(lanes[nm]["fx"], cols[nm]),
                                          max(lanes[nm]["fx"], cols[nm])))
    in_use = {}          # level -> (last x_end, lane)
    chosen = {}
    for nm in spans:
        x0 = min(lanes[nm]["fx"], cols[nm])
        x1 = max(lanes[nm]["fx"], cols[nm])
        for lv, (xe, _who) in list(in_use.items()):
            if x0 > xe:
                del in_use[lv]
        free = [y for y in sorted(cands[nm]) if y not in in_use]
        if not free:
            chosen[nm] = None
            continue
        chosen[nm] = free[0]
        ups[nm] = cands[nm][free[0]]
        in_use[free[0]] = (x1, nm)
    return chosen, cands, ups


def leg_astar(g, code, layer, x_from, y_from, x_to, y_to, pad, lo_y,
              xs=None, straight_to=None):
    """Shortest path between two points on ONE layer, detouring as it must.

    Takes two x values: the up-leg is a pure vertical, the down-leg runs down its
    approach column, and a single-x signature was wrong for both cases once
    columns and visits diverged from sx.

    The search is boxed to `pad` around its endpoints. That is not cosmetic --
    an unbounded board-wide A* on a 0.1 mm grid touches millions of nodes and
    keeps a `prev` entry for each, which died with MemoryError at ~4 GB.

    LOAD-BEARING: A TURN COSTS `TURN` STEPS. Plain unit-cost A* minimises the
    number of grid steps, and in a corridor that hugs obstacles the cheapest such
    path is a 0.1 mm STAIRCASE -- measured, one lane came out as 117 tracks for a
    32 mm route (DSI_D3P), and every tread sits 0.1 mm from its neighbour, which
    is exactly what the clearance and shorting violations were made of. Charging
    a turn the equivalent of 2 mm of straight run makes long straight runs
    cheaper than wiggling, so the same corridor costs 4-8 segments instead of a
    hundred. This is the standard turn-penalty fix, not a cosmetic post-pass.
    """
    S = int(0.1e6)
    TURN = 20          # 20 x 0.1 mm = 2 mm of straight run charged per turn
    if xs is None:
        lo_x = int(min(x_from, x_to) - pad * MM)
        hi_x = int(max(x_from, x_to) + pad * MM)
    else:
        lo_x, hi_x = int(min(xs)), int(max(xs))
    lo_y = max(lo_y, int(1.5e6))
    hi_y = int(max(y_from, y_to) + pad * MM)
    # The escape band must be a pure vertical at the finger x: five of the ten
    # finger columns have no continuous free vertical on ANY layer (measured --
    # e.g. x 12.20 is free 2.0-13.3 then blocked 13.3-14.1), so the up-leg has to
    # jog somewhere. Jogging inside the 0.5 mm inter-finger slot keeps it out of
    # the neighbours' columns, which is what every refusal was about.
    band_y = int(straight_to) if straight_to is not None else None

    def ok(nx, ny):
        return g.free(layer, nx - VW // 2 - CLR, ny - VW // 2 - CLR,
                      nx + VW // 2 + CLR, ny + VW // 2 + CLR, code)

    start = (int(round(x_from / float(S))) * S, int(round(y_from / float(S))) * S)
    goal = (int(round(x_to / float(S))) * S, int(round(y_to / float(S))) * S)
    if not ok(*start) or not ok(*goal):
        return None

    def h(n):
        return (abs(n[0] - goal[0]) + abs(n[1] - goal[1])) / float(S)

    MOVES = ((S, 0), (-S, 0), (0, S), (0, -S))
    openq = [(h(start), 0.0, start, -1)]
    best = {(start, -1): 0.0}
    prev = {}
    closed = set()
    while openq:
        _, gs, cur, cdir = heapq.heappop(openq)
        if cur == goal:
            path = [cur]
            key = (cur, cdir)
            while key in prev:
                key = prev[key]
                path.append(key[0])
            return list(reversed(path))
        if (cur, cdir) in closed:
            continue
        closed.add((cur, cdir))
        for di, (dx, dy) in enumerate(MOVES):
            nx, ny = cur[0] + dx, cur[1] + dy
            if nx < lo_x or nx > hi_x or ny < lo_y or ny > hi_y:
                continue
            # No sideways move while still inside the finger escape band.
            if band_y is not None and ny <= band_y and nx != start[0]:
                continue
            if not ok(nx, ny):
                continue
            nxt = (nx, ny)
            if (nxt, di) in closed:
                continue
            ng = gs + 1.0 + (TURN if (cdir >= 0 and di != cdir) else 0.0)
            if ng < best.get((nxt, di), float("inf")):
                best[(nxt, di)] = ng
                prev[(nxt, di)] = (cur, cdir)
                heapq.heappush(openq, (ng + h(nxt), ng, nxt, di))
    return None


def simplify(pts):
    """Drop interior points of a straight run so tracks stay axis-aligned."""
    if len(pts) <= 2:
        return list(pts)
    keep = [pts[0]]
    for i in range(1, len(pts) - 1):
        x0, y0 = keep[-1]
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        if (x1 - x0, y1 - y0) != (x2 - x1, y2 - y1):
            keep.append(pts[i])
    keep.append(pts[-1])
    return keep


def miter(g, layer, code, pts, prefer="h"):
    """Collapse a 0.1 mm staircase into a few verified L-shaped runs.

    WHY THIS EXISTS. A* on a 0.1 mm grid through a field of vias produces a
    staircase, because the cheapest cell-by-cell path hugs the obstacles: one
    routed lane came out as 117 tracks for a 32 mm route, and the worst was 205
    tracks for 40.6 mm. Every tread is a separate parallel edge 0.1 mm from its
    neighbour, which is exactly what clearance and shorting rules fire on.

    A turn penalty in the search did not fix it (measured: still 100+ treads),
    because the treads are not gratuitous detours -- they are the only free cells
    through the via field. So the path is collapsed AFTERWARDS instead, which is
    where the freedom actually exists: from each point, take the furthest
    reachable point that an axis-aligned L can join, trying horizontal-first then
    vertical-first, and only accept a run the same `free()` test approves.

    This keeps the route's topology and every free cell it passes through
    verified, and reduces 117 segments to a handful.
    """
    out = [pts[0]]
    i = 0
    n = len(pts)
    r = VW // 2 + CLR
    step = int(0.1e6)      # one grid cell, which is what A* validated too

    def clear(x0, y0, x1, y1):
        """Is the axis-aligned run free? One sample per grid cell, no finer.

        Sampling at 0.05 mm doubled the cost for no gain: the cells A* approved
        are on the 0.1 mm lattice, and a straight run between two lattice points
        only needs its lattice points checked, because an obstacle that blocks
        the segment between two free lattice points would have to sit entirely
        inside one cell.

        A bounding-box early-out makes the common failure cheap: if the box is
        not wholly free no run inside it can be, so one `free()` call decides.
        """
        if not g.free(layer, min(x0, x1) - r, min(y0, y1) - r,
                      max(x0, x1) + r, max(y0, y1) + r, code):
            return False
        if x0 == x1:
            y = min(y0, y1)
            yend = max(y0, y1)
            while y <= yend:
                if not g.free(layer, x0 - r, y - r, x0 + r, y + r, code):
                    return False
                y += step
            return True
        if y0 == y1:
            x = min(x0, x1)
            xend = max(x0, x1)
            while x <= xend:
                if not g.free(layer, x - r, y0 - r, x + r, y0 + r, code):
                    return False
                x += step
            return True
        return False

    while i < n - 1:
        best = None
        # Search BACKWARDS from the far end and stop at the first hit: the first
        # j that works is the longest run, and breaking immediately is what makes
        # this O(n) in practice rather than O(n^2).
        for j in range(n - 1, i, -1):
            x0, y0 = pts[i]
            x1, y1 = pts[j]
            if (x0 == x1 or y0 == y1) and clear(x0, y0, x1, y1):
                best = (j, [(x1, y1)])
                break
            if prefer == "v":
                if clear(x0, y0, x0, y1) and clear(x0, y1, x1, y1):
                    best = (j, [(x0, y1), (x1, y1)])
                    break
                if clear(x0, y0, x1, y0) and clear(x1, y0, x1, y1):
                    best = (j, [(x1, y0), (x1, y1)])
                    break
            else:
                if clear(x0, y0, x1, y0) and clear(x1, y0, x1, y1):
                    best = (j, [(x1, y0), (x1, y1)])
                    break
                if clear(x0, y0, x0, y1) and clear(x0, y1, x1, y1):
                    best = (j, [(x0, y1), (x1, y1)])
                    break
        if best is None:
            # No L-run reaches even the next raw point, so fall back to that one
            # point -- which A* already proved free -- instead of skipping it.
            # Skipping was a real defect: it dropped the path's tail, so the lane
            # ended short of its via, the copper looked routed, and lane_conn.py
            # correctly reported 2 of 5 planned lanes NOT CONNECTED.
            nxt = pts[i + 1]
            if nxt != out[-1]:
                out.append(nxt)
            i += 1
            continue
        j, corner = best
        for c in corner:
            if c != out[-1]:
                out.append(c)
        i = j
    return simplify(out)


def plan(g, lanes, chosen, cols, dls, pad, lo_y, ups=None, board=None,
         verbose=True, upslot=False):
    """Route each lane's legs in sequence, committing as we go (see 2)."""
    def who(layer, x, y, code):
        if board is None:
            return "?"
        r = VW // 2 + CLR
        a = g.layers[layer]
        names = set()
        fi0 = int((x - r - g.ox) / LC.G)
        fi1 = int((x + r - g.ox) / LC.G)
        fj0 = int((y - r - g.oy) / LC.G)
        fj1 = int((y + r - g.oy) / LC.G)
        for j in range(max(0, fj0), min(g.h - 1, fj1) + 1):
            for i in range(max(0, fi0), min(g.w - 1, fi1) + 1):
                c = a[j * g.w + i]
                if c and c != code:
                    names.add(c)
        out = []
        for c in sorted(names)[:3]:
            n = board.FindNet(c)
            out.append(n.GetNetname() if n else "code%d" % c)
        return ",".join(out) or "(free)"

    order = sorted(chosen, key=lambda nm: (chosen[nm] is None,
                                          chosen[nm] if chosen[nm] else 0, nm))
    if ORDER:
        rank = {nm: i for i, nm in enumerate(ORDER)}
        order = sorted(order, key=lambda nm: rank.get(nm, 99))
    # Recorded so a caller can PROVE which order was iterated. Eight different
    # --order values returned byte-identical lane sets, which is impossible as a
    # routing result (the measured spread is 4 to 7 of 10), so the question was
    # whether the order reached this function at all. Do not remove: it is the
    # only observable that distinguishes "bad order" from "order ignored".
    global LAST_ORDER
    LAST_ORDER = tuple(order)
    plans = {}
    for nm in order:
        y = chosen[nm]
        if y is None:
            plans[nm] = None
            continue
        e = lanes[nm]
        fx, sx, sy = e["fx"], e["sx"], e["sy"]
        cx, dl = cols[nm], dls[nm]
        ul = ups.get(nm, UP_LAYER)
        fy = e.get("stub", int(LC.STUB_TOP * MM))
        # Both legs search inside `pad`. The up-leg is a pure vertical but still
        # needs room to detour: with a 0.6 mm box it could not get around the
        # obstructions in the finger band and 3 lanes were refused outright
        # ("(6.70,2.02)=(free) -> (6.70,22.60)=(free)" -- both ends free, no path
        # inside the box), taking the total from 7 of 10 down to 4.
        # Confine the up-leg's sideways freedom to its OWN inter-finger slot
        # when the caller asks for it (--upslot). All three remaining refusals
        # are one lane's stub top colliding with a NEIGHBOUR's F.Cu stub
        # ("UP refused: (12.20,2.02)=DSI_D3N", "...(13.70,2.02)=DSI_D3P"), and
        # a 5 mm box lets the search wander into those columns. The slot is
        # bounded by the midpoints to the adjacent finger x values, which is the
        # widest span that cannot reach a neighbour's stub at all.
        if upslot:
            others = sorted(int(v["fx"]) for k, v in lanes.items()
                            if k != nm)
            fxs = int(e["fx"])
            left = [x for x in others if x < fxs]
            right = [x for x in others if x > fxs]
            lo = (fxs + left[-1]) // 2 if left else fxs - int(0.25 * MM)
            hi = (fxs + right[0]) // 2 if right else fxs + int(0.25 * MM)
            up = leg_astar(g, e["code"], ul, fx, fy, fx, y, pad, lo_y,
                           xs=(lo, hi))
        else:
            up = leg_astar(g, e["code"], ul, fx, fy, fx, y, pad, lo_y)
        if up is None:
            if verbose:
                print("    %-9s UP refused: (%.2f,%.2f)=%s -> (%.2f,%.2f)=%s" % (
                    nm, fx / MM, fy / MM, who(ul, fx, fy, e["code"]),
                    fx / MM, y / MM, who(ul, fx, y, e["code"])))
            plans[nm] = None
            continue
        down = leg_astar(g, e["code"], dl, cx, y, cx, sy, pad, lo_y)
        if down is None:
            if verbose:
                print("    %-9s DOWN refused: (%.2f,%.2f)=%s -> (%.2f,%.2f)=%s" % (
                    nm, cx / MM, y / MM, who(dl, cx, y, e["code"]),
                    cx / MM, sy / MM, who(dl, cx, sy, e["code"])))
            plans[nm] = None
            continue
        plans[nm] = {"up": miter(g, ul, e["code"], up, prefer="v"),
                     "down": miter(g, dl, e["code"], down),
                     "cx": cx, "dl": dl, "ul": ul, "y": y,
                     "raw_up": up, "raw_down": down}
        commit_grid(g, e, plans[nm])
    return plans


def commit_grid(g, e, pl):
    """Reserve a planned lane in the grid so the next lane can see it.

    THE VIAS ARE THE PART THAT MATTERS, and getting them wrong is what produced
    the remaining 6 shorts after 7 of 10 routed. Two defects, both measured from
    `show_shorts.py` output:

      "Blind/Buried Via [DSI_CLKN] on In3.Cu - In4.Cu at (6.720, 23.000)"
      "Track [DSI_D0P] on In4.Cu, length 0.2000 mm at (6.600, 23.000)"
    -- 0.12 mm apart, where a 0.20 mm via plus 0.09 clearance needs 0.19.

    (a) Every via was marked at the LEVEL's y for all three, but they sit at
        three different places: (fx, fy) at the finger, (fx, y) and (cx, y) on
        the level, and (sx, sy) at the SoC. So the SoC via was reserving a spot
        0.5 mm away from where it is actually drawn.
    (b) A via was marked on ONE layer, but its barrel crosses every layer
        between its two ends -- an In3->In4 via blocks In3 AND In4, and the
        buried In1->dl via at the SoC blocks In1 too. Any layer not marked is a
        layer a later lane happily routes through the barrel.

    `LC.span_layers` builds the real span; it must be used rather than a range,
    because KiCad layer IDs are not in depth order (F_Cu=0, B_Cu=2, In1=4 ...).
    """
    al = e["code"]
    r = VW // 2 + CLR
    y, cx, dl = pl["y"], pl["cx"], pl["dl"]
    ul = pl.get("ul", UP_LAYER)
    for pts, layer in ((pl["up"], ul), (pl["down"], dl)):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            g.mark(layer, min(x0, x1) - r, min(y0, y1) - r,
                   max(x0, x1) + r, max(y0, y1) + r, al)
    for x0, x1 in ((e["fx"], cx),):
        g.mark(H_LAYER, min(x0, x1) - r, y - r, max(x0, x1) + r, y + r, al)
    # the landing jog along the SoC row
    g.mark(dl, min(cx, e["sx"]) - r, e["sy"] - r,
           max(cx, e["sx"]) + r, e["sy"] + r, al)
    # vias: at their REAL positions, across their REAL layer span
    vr = VD // 2 + CLR
    for x, yy, l1, l2 in ((e["fx"], e.get("stub", int(LC.STUB_TOP * MM)), pcbnew.F_Cu, ul),
                          (e["fx"], y, ul, H_LAYER),
                          (cx, y, dl, H_LAYER),
                          (e["sx"], e["sy"], pcbnew.F_Cu, dl)):
        for L in LC.span_layers(l1, l2) & set(g.layers):
            g.mark(L, x - vr, yy - vr, x + vr, yy + vr, al)


# --------------------------------------------------------------------------
# emission
# --------------------------------------------------------------------------
def emit(board, e, pl, nm):
    code = e["code"]
    y, cx, dl = pl["y"], pl["cx"], pl["dl"]
    ul = pl.get("ul", UP_LAYER)
    fx, sx, sy = e["fx"], e["sx"], e["sy"]
    fy = e.get("stub", int(LC.STUB_TOP * MM))

    def via(x, yy, l1, l2):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(int(x), int(yy)))
        v.SetWidth(VD)
        v.SetDrill(LC.DR)
        # KiCad 9 spells this VIATYPE_BLIND_BURIED; VIATYPE_BURIED does not
        # exist in this build (AttributeError proved it).
        v.SetViaType(pcbnew.VIATYPE_BLIND_BURIED)
        v.SetLayerPair(l1, l2)
        v.SetNetCode(code)
        board.Add(v)

    def track(x0, y0, x1, y1, layer, w=VW):
        if x0 == x1 and y0 == y1:
            return
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(int(x0), int(y0)))
        t.SetEnd(pcbnew.VECTOR2I(int(x1), int(y1)))
        t.SetWidth(w)
        t.SetLayer(layer)
        t.SetNetCode(code)
        board.Add(t)

    if nm in LC.NO_STUB:
        track(fx, e["fy"], fx, fy, pcbnew.F_Cu, 200000)
    else:
        track(fx, e["fy"], fx, fy, pcbnew.F_Cu, 200000)

    via(fx, fy, pcbnew.F_Cu, ul)
    # CONNECT THE VIA TO THE PATH EXPLICITLY. A* searches a 0.1 mm lattice, so a
    # path begins at the lattice point nearest its endpoint, not at the endpoint:
    # DSI_D0N's up-leg started at (7.700, 20.000) while its SoC via sits at
    # (7.670, 19.970). The 0.04 mm difference left two of five planned lanes
    # electrically OPEN while the drawing looked routed and DRC raised no short.
    # lane_conn.py caught it; nothing else would have.
    if pl["up"]:
        track(fx, fy, pl["up"][0][0], pl["up"][0][1], ul)
    for a, b in zip(pl["up"], pl["up"][1:]):
        track(a[0], a[1], b[0], b[1], ul)
    if pl["up"]:
        track(pl["up"][-1][0], pl["up"][-1][1], fx, y, ul)
    via(fx, y, ul, H_LAYER)
    track(fx, y, cx, y, H_LAYER)
    # A VIA IS A LAYER CHANGE. When the lane descends on In4 and the horizontal
    # run is also on In4 there is no change to make, and writing the via anyway
    # produced a barrel whose top and bottom layer are both In4 -- three of them
    # on the shipped board (DSI_D0N, DSI_D1P, DSI_D3N). Such a via is not a via:
    # no fab can drill it and KiCad does not flag it, because every via rule
    # tests the barrel between two DIFFERENT layers. Found by
    # generators/bad_vias.py, which compares the two ends rather than trusting
    # DRC.
    if dl != H_LAYER:
        via(cx, y, dl, H_LAYER)
    if pl["down"]:
        track(cx, y, pl["down"][0][0], pl["down"][0][1], dl)
    for a, b in zip(pl["down"], pl["down"][1:]):
        track(a[0], a[1], b[0], b[1], dl)
    if pl["down"]:
        track(pl["down"][-1][0], pl["down"][-1][1], cx, sy, dl)
    if cx != sx:
        track(cx, sy, sx, sy, dl)                    # landing jog

    # ONE BARREL AT THE BALL, NOT TWO STACKED. The board already carries an
    # F.Cu->In1 fanout microvia at (sx, sy) on this net, and adding an
    # In1-><down layer> via at the same point produced 5 holes_co_located
    # warnings for exactly 5 lanes (measured: baseline 0, after 5). Two barrels
    # sharing one hole is not something a fab wants to drill. Replacing the
    # existing via with a single F.Cu-><down layer> barrel removes both holes and
    # is electrically identical.
    doomed = []
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T or t.GetNetCode() != code:
            continue
        p = t.GetPosition()
        if abs(p.x - sx) <= 1000 and abs(p.y - sy) <= 1000:
            doomed.append(t)
    for t in doomed:
        board.Remove(t)
    via(sx, sy, pcbnew.F_Cu, dl)


def main(argv):
    p = optparse.OptionParser()
    p.add_option("--board", default="kicad/small-board/small-board.kicad_pcb")
    p.add_option("--out", default="work/lane2.kicad_pcb")
    p.add_option("--apply", action="store_true")
    p.add_option("--only", default="")
    p.add_option("--lo", type="float", default=1.5)
    p.add_option("--yfrom", type="float", default=21.0)
    p.add_option("--yto", type="float", default=34.0)
    p.add_option("--pad", type="float", default=1.5)
    p.add_option("--step", type="float", default=0.4)
    p.add_option("--force", action="store_true")
    p.add_option("--colpitch", type="float", default=0.4)
    p.add_option("--order", default="")
    p.add_option("--colmode", default="gap")
    p.add_option("--upslot", action="store_true")
    p.add_option("--prefix", default="DSI_")
    p.add_option("--stubtop", type=float, default=2.018)
    p.add_option("--downb", action="store_true")
    o, _ = p.parse_args(argv)
    global ORDER
    ORDER = tuple(x for x in o.order.split(",") if x)

    board = pcbnew.LoadBoard(o.board)
    lanes = LC.lane_ends(board, o.prefix, o.stubtop)
    if o.only:
        keep = set(x for x in o.only.split(",") if x)
        lanes = {k: v for k, v in lanes.items() if k in keep}

    # CONTAMINATION GUARD. Routing onto a board that already carries this tool's
    # output silently corrupts the result, and it did: a second apply took the
    # board to 1774 segments (from 1140) and then reported sy = 2.02 for every
    # lane, because lane_ends() was finding MY OWN vias as the SoC ends. The run
    # "succeeded" and wrote a board whose lanes were meaningless.
    #
    # The check is limited to the layers this router ADDS copper on, because the
    # baseline board legitimately carries 19 objects on the lane nets already:
    # the 1.0 mm F.Cu finger stubs and the F.Cu->In1 fanout vias at each ball.
    # Refusing on those made the guard fire on a clean checkout.
    if o.apply and not o.force:
        codes = set(e["code"] for e in lanes.values())
        mine = set(LC.span_layers(pcbnew.In3_Cu, UP_LAYER))
        mine |= {UP_LAYER, pcbnew.In4_Cu}
        already = []
        for t in board.GetTracks():
            if t.GetNetCode() not in codes:
                continue
            # KiCad API trap: TopLayer/BottomLayer exist only on PCB_VIA; a
            # PCB_TRACK has a single GetLayer() and both calls raise
            # AttributeError on it.
            if t.Type() == pcbnew.PCB_VIA_T:
                span = LC.span_layers(t.TopLayer(), t.BottomLayer())
            else:
                span = {t.GetLayer()}
            if mine & span:
                already.append(t)
        if already:
            print("REFUSING: %d copper object(s) already exist on the lane nets "
                  "in the router's own layers." % len(already))
            print("Route from a clean board (git checkout the .kicad_pcb first), "
                  "or pass --force if you really mean to route on top.")
            return 2
    g = LC.fill_grid(board, tuple(LC.LAYERS) + ((pcbnew.B_Cu,) if o.downb else ()))
    cols = land_columns(lanes, o.colpitch, o.colmode)
    if o.downb:
        global DOWN_LAYERS
        DOWN_LAYERS = DOWN_LAYERS_B
    dls = down_layers(lanes, g, cols, int(o.yfrom * MM))
    ul_cands = (pcbnew.In6_Cu, pcbnew.In3_Cu)
    chosen, cands, ups = assign_levels(g, lanes, cols, dls,
                                       int(o.yfrom * MM), int(o.yto * MM),
                                       int(o.step * MM), ul_cands=ul_cands)

    print("levels (step %.2f mm):" % o.step)
    for nm in sorted(lanes):
        print("  %-9s %2d cand  level=%s  col=%.2f  down=%s  up=%s" % (
            nm, len(cands[nm]),
            ("%.2f" % (chosen[nm] / MM)) if chosen[nm] else "NONE",
            cols[nm] / MM,
            "In3" if dls[nm] == pcbnew.In3_Cu else "In4",
            {pcbnew.In6_Cu: "In6", pcbnew.In3_Cu: "In3",
             pcbnew.In4_Cu: "In4"}.get(ups.get(nm), "?")))

    plans = plan(g, lanes, chosen, cols, dls, o.pad, int(o.lo * MM), ups=ups,
                 board=board, upslot=o.upslot)
    good = [nm for nm in sorted(lanes) if plans.get(nm)]
    missing = [nm for nm in sorted(lanes) if not plans.get(nm)]
    print("planned %d of %d" % (len(good), len(lanes)))
    if missing:
        print("  refused: %s" % " ".join(missing))
    for nm in good:
        pts = plans[nm]["up"] + plans[nm]["down"]
        ln = sum(abs(b[0] - a[0]) + abs(b[1] - a[1])
                 for a, b in zip(pts, pts[1:])) / MM
        print("  %-9s %2d pts  %5.1f mm  level %.2f" % (
            nm, len(pts), ln, plans[nm]["y"] / MM))

    if not o.apply:
        print("dry run; pass --apply to write")
        return 0
    for nm in good:
        emit(board, lanes[nm], plans[nm], nm)
    pcbnew.SaveBoard(o.out, board)
    print("wrote %s" % o.out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))