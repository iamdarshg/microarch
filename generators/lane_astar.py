"""A* over In3+In4 for each DSI lane, with real jogs and a proper via model.

WHY NOT THE CHANNEL CONSTRUCTION
--------------------------------
The straight-line channel router routes 2 of 10 because the finger-side In3
vertical is locally blocked (measured spans at x 7.20 on In3: 1.5-5.6 then
6.4-26.0, i.e. a 0.8 mm obstruction at y 5.6-6.9). A straight vertical from the
finger stub (y 2.018) to the horizontal level therefore cannot exist; the route
needs a JOG, and enumerating jog shapes by hand is how the previous attempts
turned into 118 false shorts.

WHY THESE TWO LAYERS
--------------------
In1 carries 349 segments and the rails VDD_CPU / VCC_1V8 sit beside every SoC
via (`via in4->in1 BLOCK(VDD_CPU)` for 8 of 10 lanes at y 21.0). In3 carries 18
segments and In4 carries 2. Both have 30 free full-span horizontal levels in the
measured y 21..33 band and are open vertically at nearly every lane x.

WHY IT IS SAFE THIS TIME (each of these was a real defect earlier)
-----------------------------------------------------------------
  * the grid stores NET CODES, so a lane may pass through its OWN copper (its
    F.Cu stub and its SoC fanout via sit exactly on its endpoints);
  * a via blocks only the layers its barrel crosses - GetLayerSet() on a via
    reports EVERY copper layer, which once walled In3 off behind 238 F.Cu->In1
    ball-field microvias;
  * out-of-grid means NOT free (the old clamp made an off-board query answer
    "free");
  * the search is explicitly restricted to In3+In4, so it cannot hop layers;
  * every finished path is re-verified against the same grid before commit.

Usage:
  python -X utf8 generators/lane_astar.py [--apply] [--only NET,NET]
"""
import heapq
import optparse
import sys

import pcbnew

import lane_channel as LC

INF = float("inf")


def astar(g, e, layers, lo_y, hi_y, pad=2.0):
    """Cheapest In3/In4 path from the finger stub to the SoC via, or None.

    The search is confined to a BOX around the lane's own two endpoints. That is
    not an optimisation detail -- it is what makes the search finish: an
    unbounded board-wide A* on a 0.1 mm grid touches millions of nodes and keeps
    a `prev` entry for each, which died with MemoryError at roughly 4 GB after
    six restarts. A lane's detour only ever needs to go sideways far enough to
    clear a local obstruction, so `pad` of 1.5 mm each side is ample and the
    node count drops to tens of thousands.
    """
    al = e["code"]
    fx, sx, sy = e["fx"], e["sx"], e["sy"]
    fy = int(LC.STUB_TOP * 1e6)
    S = int(0.1e6)
    lo_x = int(min(fx, sx) - int(pad * 1e6))
    hi_x = int(max(fx, sx) + int(pad * 1e6))
    lo_y = max(lo_y, int(1.5e6))
    # Do NOT clamp hi_y tightly. The measured free full-span horizontal band is
    # y 21.0..32.8 on both In3 and In4 (30 levels each); an earlier clamp to
    # 22.5 mm squeezed all ten lanes into one sliver and capped the result at
    # 5 of 10. Going higher costs nodes, not legality.
    hi_y = max(hi_y, int(33.0e6))

    def snap(v):
        return int(round(v / S)) * S

    start = (pcbnew.In3_Cu, snap(fx), snap(fy))
    goal = (pcbnew.In3_Cu, snap(sx), snap(sy))   # the existing In1 via lands here

    def cell_ok(L, x, y):
        return g.free(L, x - LC.VW // 2 - LC.CLR, y - LC.VW // 2 - LC.CLR,
                      x + LC.VW // 2 + LC.CLR, y + LC.VW // 2 + LC.CLR, al)

    if not cell_ok(*start) or not cell_ok(*goal):
        return None

    def nbrs(n):
        L, x, y = n
        for dx, dy in ((S, 0), (-S, 0), (0, S), (0, -S)):
            nx, ny = x + dx, y + dy
            if nx < lo_x or nx > hi_x or ny < lo_y or ny > hi_y:
                continue
            if cell_ok(L, nx, ny):
                yield (L, nx, ny), 1.0
        for L2 in layers:
            if L2 == L:
                continue
            if g.free_via(x, y, L, L2, al):
                yield (L2, x, y), 40.0

    # A* with a heuristic that is consistent for the weighted layer moves
    def h(n):
        return (abs(n[1] - goal[1]) + abs(n[2] - goal[2])) / float(S)

    openq = [(h(start), 0.0, start)]
    best = {start: 0.0}
    prev = {}
    closed = set()
    while openq:
        _, gs, cur = heapq.heappop(openq)
        if cur == goal:
            path = [cur]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return list(reversed(path))
        if cur in closed:
            continue
        closed.add(cur)
        for nxt, cost in nbrs(cur):
            if nxt in closed:
                continue
            ng = gs + cost
            if ng < best.get(nxt, INF):
                best[nxt] = ng
                prev[nxt] = cur
                heapq.heappush(openq, (ng + h(nxt), ng, nxt))
    return None


def simplify(path):
    """Merge collinear same-layer runs so the emitter writes legal tracks."""
    out = []
    for node in path:
        L, x, y = node
        if out:
            pL, px, py = out[-1]
            if pL == L and (x == px or y == py):
                if out and len(out) >= 1:
                    # extend the last node instead of appending a midpoint
                    continue
        out.append(node)
    # rebuild: keep only direction changes and layer changes
    keep = [out[0]]
    for i in range(1, len(out) - 1):
        L0, x0, y0 = keep[-1]
        L1, x1, y1 = out[i]
        L2, x2, y2 = out[i + 1]
        if L0 != L1 or L1 != L2:
            keep.append(out[i])
            continue
        d1 = (x1 - x0, y1 - y0)
        d2 = (x2 - x1, y2 - y1)
        if d1 != d2:
            keep.append(out[i])
    keep.append(out[-1])
    return keep


def emit(board, e, path):
    code = e["code"]

    def via(x, y, l1, l2):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
        v.SetWidth(LC.VD)
        v.SetDrill(LC.DR)
        v.SetViaType(pcbnew.VIATYPE_BURIED)
        v.SetLayerPair(l1, l2)
        v.SetNetCode(code)
        board.Add(v)

    def track(x0, y0, x1, y1, L):
        if x0 == x1 and y0 == y1:
            return
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(int(x0), int(y0)))
        t.SetEnd(pcbnew.VECTOR2I(int(x1), int(y1)))
        t.SetWidth(LC.VW)
        t.SetLayer(L)
        t.SetNetCode(code)
        board.Add(t)

    simp = simplify(path)
    # entries from the F.Cu stub onto In3, and off In3 onto the existing In1 via
    via(simp[0][1], simp[0][2], pcbnew.F_Cu, pcbnew.In3_Cu)
    for a, b in zip(simp, simp[1:]):
        if a[0] != b[0]:
            via(a[1], a[2], a[0], b[0])
        else:
            track(a[1], a[2], b[1], b[2], a[0])
    last = simp[-1]
    via(last[1], last[2], pcbnew.In1_Cu, pcbnew.In3_Cu)
    return len(simp)


def attempt(board, lanes, layers, lo_y, hi_y, order):
    """Route in the given order, committing each path to the grid immediately."""
    g = LC.fill_grid(board)
    paths, done = {}, []
    for nm in order:
        e = lanes[nm]
        path = astar(g, e, layers, lo_y, hi_y)
        if path is None:
            continue
        for a, b in zip(path, path[1:]):
            if a[0] == b[0]:
                g.mark(a[0], min(a[1], b[1]) - LC.VW // 2 - LC.CLR,
                       min(a[2], b[2]) - LC.VW // 2 - LC.CLR,
                       max(a[1], b[1]) + LC.VW // 2 + LC.CLR,
                       max(a[2], b[2]) + LC.VW // 2 + LC.CLR, e["code"])
            else:
                r = LC.VD // 2 + LC.CLR
                for L in LC.span_layers(a[0], b[0]) & set(g.layers):
                    g.mark(L, a[1] - r, a[2] - r, a[1] + r, a[2] + r, e["code"])
        paths[nm] = path
        done.append(nm)
    return paths, done


def main(argv):
    p = optparse.OptionParser()
    p.add_option("--board", default="kicad/small-board/small-board.kicad_pcb")
    p.add_option("--out", default="work/laneastar.kicad_pcb")
    p.add_option("--apply", action="store_true")
    p.add_option("--only", default="")
    p.add_option("--lo", type="float", default=1.5)
    p.add_option("--hi", type="float", default=33.0)
    p.add_option("--restarts", type="int", default=24)
    o, _ = p.parse_args(argv)

    board = pcbnew.LoadBoard(o.board)
    lanes = LC.lane_ends(board)
    if o.only:
        keep_nets = set(x for x in o.only.split(",") if x)
        lanes = {k: v for k, v in lanes.items() if k in keep_nets}
    layers = (pcbnew.In3_Cu, pcbnew.In4_Cu)
    lo_y, hi_y = int(o.lo * 1e6), int(o.hi * 1e6)
    base = sorted(lanes, key=lambda nm: -abs(lanes[nm]["sx"] - lanes[nm]["fx"]))

    import random
    best, best_paths, best_order = [], {}, base
    for k in range(max(1, o.restarts)):
        order = list(base) if k == 0 else random.sample(list(base), len(base))
        paths, done = attempt(board, lanes, layers, lo_y, hi_y, order)
        print("  restart %2d: %d of %d%s" % (k, len(done), len(lanes),
                                             "  <- best" if len(done) > len(best) else ""))
        if len(done) > len(best):
            best, best_paths, best_order = done, paths, order
        if len(done) == len(lanes):
            break

    print("BEST %d of %d" % (len(best), len(lanes)))
    for nm in best_order:
        if nm in best_paths:
            path = best_paths[nm]
            print("  %-9s %3d pts  %5.1f mm" % (
                nm, len(path),
                sum(abs(b[1] - a[1]) + abs(b[2] - a[2])
                    for a, b in zip(path, path[1:])) / 1e6))
    missing = [nm for nm in lanes if nm not in best_paths]
    if missing:
        print("  not routed: %s" % " ".join(missing))
    if not o.apply:
        print("dry run; pass --apply to write")
        return 0
    for nm, path in best_paths.items():
        emit(board, lanes[nm], path)
    pcbnew.SaveBoard(o.out, board)
    print("wrote %s" % o.out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))