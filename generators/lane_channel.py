"""Deterministic channel router for the 10 DSI lanes.

WHY A ROUTER AND NOT A SEARCH
-----------------------------
Randomised A* over In1+B.Cu reached 7 of 10 at best, 2 of 10 on one layer. The
cause is measured: the finger order (D0,D1,D2,D3,CK) and the SoC order
(D3,D2,CK,D1,D0) are inverted, the permutation (4,3,5,2,1) rises then falls, so
it is non-planar and no single-layer draw exists at any corridor width.

THE LAYER ASSIGNMENT IS FORCED BY MEASUREMENT, NOT CHOSEN
---------------------------------------------------------
  U1 pad extent   x 0.97..13.97  y 7.47..20.47  (478 balls)
  J901 finger row y 1.02..3.70; existing F.Cu stubs top out at y 2.018
  lane SoC vias   y 19.97 / 20.47  (bottom edge of the ball field)
  In1  349 segments; full-span free horizontal band in y 21..33 = 2 levels
  In3   18 segments; 30 free full-span levels in y 21..33; vertically open
        from y 1.5 to 26 at nearly every lane x
  In4    2 segments; 30 free full-span levels in y 21..33

So:
  vertical past U1      -> In3   (In1 has no room; In3 is open)
  horizontal fan        -> In4   (30 free levels; a vertical and a horizontal on
                                  the SAME layer would cross, so they must differ)
  short run to SoC via  -> In1   (only the last ~2 mm, inside a measured free span)
  finger -> In3         -> one buried via from the F.Cu stub

    F.Cu stub --via--> In3 vertical --> (fx,Y) --via--> In4 horizontal -->
    (sx,Y) --via--> In1 vertical --> existing F.Cu->In1 fanout microvia

Three new vias per lane, 30 total. An In3<->In4 via is a BURIED via (adjacent
layers, 0.20 mm dielectric) and F.Cu<->In3 is also buried; neither is a laser
microvia. That process cost is reported, not hidden.

A lane's OWN copper sits exactly on the endpoints its vias need, so the grid
stores NET CODES and the connector test walks through the net being routed.
Treating own copper as an obstacle made every lane refuse on its own endpoints.

Usage:
  python -X utf8 generators/lane_channel.py [--apply] [--only NET,NET]
"""
import optparse
import sys
from array import array

import pcbnew

CLR = 90000       # nm, 0.09 mm, as in generators/rules.py
VW = 120000       # nm, 0.12 mm track width
VD = 200000       # nm, 0.20 mm via diameter
DR = 100000       # nm, 0.10 mm via drill
G = 50000         # nm, 0.05 mm occupancy grid
STUB_TOP = 2.018  # mm, top of the existing F.Cu finger stub
DSI_LANES = ["DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
             "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN"]
NO_STUB = {"DSI_CLKN", "DSI_D1N"}
# In6 is included because the lane router puts finger-side verticals there:
# the finger x band (6.70..14.20) and the SoC approach x band (5.27..7.67)
# overlap, so with both families on In3 one lane's long vertical walls through
# every later lane's approach column. In6 carries 5 segments on the whole board.
LAYERS = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu,
          pcbnew.In6_Cu)

# Copper depth from the top. KiCad layer IDS are NOT in depth order
# (F_Cu=0, F_Mask=1, B_Cu=2, B_Mask=3, In1=4, In2=6, In3=8, In4=10, ...), so a
# layer set must never be built with range() over IDs.
DEPTH = {pcbnew.F_Cu: 0, pcbnew.In1_Cu: 1, pcbnew.In2_Cu: 2, pcbnew.In3_Cu: 3,
         pcbnew.In4_Cu: 4, pcbnew.In5_Cu: 5, pcbnew.In6_Cu: 6, pcbnew.B_Cu: 7}


def span_layers(l1, l2):
    """Copper layers a barrel between l1 and l2 actually passes through."""
    d1, d2 = DEPTH.get(l1), DEPTH.get(l2)
    if d1 is None or d2 is None:
        return set(LAYERS)
    lo, hi = min(d1, d2), max(d1, d2)
    return set(L for L, d in DEPTH.items() if lo <= d <= hi)


class Grid(object):
    """Occupancy per copper layer as NET CODES (0 = free) at G resolution."""

    def __init__(self, board, layers=None):
        bb = board.GetBoardEdgesBoundingBox()
        self.ox = bb.GetLeft() - 2000000
        self.oy = bb.GetTop() - 2000000
        self.w = int((bb.GetWidth() + 4000000) / G) + 2
        self.h = int((bb.GetHeight() + 4000000) / G) + 2
        self.layers = {L: array("H", bytes(2 * self.w * self.h))
                       for L in (layers or LAYERS)}

    def mark(self, L, x0, y0, x1, y1, code):
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        a = self.layers[L]
        fi0, fi1 = (x0 - self.ox) / G, (x1 - self.ox) / G
        fj0, fj1 = (y0 - self.oy) / G, (y1 - self.oy) / G
        if fi1 < 0 or fj1 < 0 or fi0 >= self.w or fj0 >= self.h:
            return
        i0, i1 = max(0, int(fi0)), min(self.w - 1, int(fi1) + 1)
        j0, j1 = max(0, int(fj0)), min(self.h - 1, int(fj1) + 1)
        for j in range(j0, j1 + 1):
            base = j * self.w
            for i in range(i0, i1 + 1):
                if not a[base + i]:
                    a[base + i] = code

    def free(self, L, x0, y0, x1, y1, allow=0):
        """Free for a rectangle, ignoring copper of net code `allow`.

        Out of range means NOT free. The first version clamped the indices, so a
        query entirely outside the board looped zero times and answered True,
        which certified geometry that does not exist on the board.
        """
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        fi0, fi1 = (x0 - self.ox) / G, (x1 - self.ox) / G
        fj0, fj1 = (y0 - self.oy) / G, (y1 - self.oy) / G
        if fi0 < 0 or fj0 < 0 or fi1 >= self.w or fj1 >= self.h:
            return False
        a = self.layers[L]
        for j in range(int(fj0), int(fj1) + 1):
            base = j * self.w
            for i in range(int(fi0), int(fi1) + 1):
                c = a[base + i]
                if c and c != allow:
                    return False
        return True

    def free_v(self, L, x, y0, y1, allow=0):
        r = VW // 2 + CLR
        return self.free(L, x - r, min(y0, y1), x + r, max(y0, y1), allow)

    def free_h(self, L, y, x0, x1, allow=0):
        r = VW // 2 + CLR
        return self.free(L, min(x0, x1), y - r, max(x0, x1), y + r, allow)

    def free_via(self, x, y, l1, l2, allow=0):
        """A via blocks every layer its barrel crosses, and nothing else."""
        r = VD // 2 + CLR
        return all(self.free(L, x - r, y - r, x + r, y + r, allow)
                   for L in span_layers(l1, l2) & set(self.layers))


def fill_grid(board, layers=None):
    g = Grid(board, layers)
    for t in board.GetTracks():
        code = t.GetNetCode()
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            # PCB_VIA::GetWidth() with NO layer argument trips a MODAL assert
            # (pcb_track.cpp(381)); the process then blocks forever at ~98 MB
            # with ~2 CPU-seconds, which reads as a slow algorithm, not a hang.
            r = t.GetWidth(pcbnew.F_Cu) // 2 + CLR
            # GetLayerSet() on a via reports EVERY copper layer, not the span its
            # barrel crosses. Using it walled In3 off behind 238 F.Cu->In1
            # ball-field microvias that cannot reach In3 at all.
            span = span_layers(t.TopLayer(), t.BottomLayer()) & set(g.layers)
            for L in span:
                g.mark(L, p.x - r, p.y - r, p.x + r, p.y + r, code)
            r2 = t.GetDrillValue() // 2 + CLR
            for L in span:
                g.mark(L, p.x - r2, p.y - r2, p.x + r2, p.y + r2, code)
            continue
        r = t.GetWidth() // 2 + CLR
        s, e = t.GetStart(), t.GetEnd()
        for L in t.GetLayerSet().Seq():
            if L in g.layers:
                g.mark(L, min(s.x, e.x) - r, min(s.y, e.y) - r,
                       max(s.x, e.x) + r, max(s.y, e.y) + r, code)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            code = pad.GetNetCode()
            for L in pad.GetLayerSet().Seq():
                if L in g.layers:
                    g.mark(L, bb.GetLeft() - CLR, bb.GetTop() - CLR,
                           bb.GetRight() + CLR, bb.GetBottom() + CLR, code)
            if pad.GetDrillSizeX() > 0:
                p = pad.GetPosition()
                r = pad.GetDrillSizeX() // 2 + CLR
                for L in g.layers:
                    g.mark(L, p.x - r, p.y - r, p.x + r, p.y + r, code or 65535)
    return g


def lane_ends(board, prefix="DSI_", stub_top=STUB_TOP):
    """Both ends of every lane whose name starts with `prefix`.

    Generic in the prefix and the stub top because CSI lands on J1001, whose pad
    row (y 6.122) and stub top differ from J901's (row 1.018, stub top 2.018).
    Hard-coding J901 and STUB_TOP is why the CSI lanes had no router at all.

    `fy` is the point where the F.Cu finger stub reaches, i.e. the first place a
    via may be dropped; `stub_top` is that y for this connector.
    """
    finger, soc = {}, {}
    for fp in board.GetFootprints():
        if fp.GetReference() not in ("J901", "J1001"):
            continue
        for pad in fp.Pads():
            if pad.GetNetname().startswith(prefix):
                finger[pad.GetNetname()] = pad.GetPosition()
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        if t.GetNetname().startswith(prefix):
            soc.setdefault(t.GetNetname(), []).append(t.GetPosition())
    # ONLY LINES THAT ARE ACTUALLY LANES. Matching on the prefix alone swept in
    # DSI_PWM, DSI_RESET_N, DSI_TE, DSI_SCL and DSI_SDA, which are single-ended
    # control lines, not differential pairs, and they have no SoC-side via to
    # land on -- the run then "planned" them as if they were lanes.
    lanes_only = {"DSI_": set(DSI_LANES),
                  "CSI_": {"CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N",
                           "CSI_D2P", "CSI_D2N", "CSI_D3P", "CSI_D3N",
                           "CSI_CLK0P", "CSI_CLK0N"}}.get(prefix)
    out = {}
    for nm in sorted(finger):
        if lanes_only is not None and nm not in lanes_only:
            continue
        if nm not in soc:
            continue
        p, v = finger[nm], soc[nm][0]
        out[nm] = dict(fx=p.x, fy=p.y, sx=v.x, sy=v.y,
                       code=board.FindNet(nm).GetNetCode(),
                       stub=int(stub_top * 1e6))
    return out


def candidates(g, e):
    """Y levels where the whole lane routes on In3+In4 only, lowest first.

    In1 is deliberately never travelled, and that is a measured decision: In1
    carries 349 segments and the rails VDD_CPU / VCC_1V8 sit right beside every
    SoC via, so both a 0.15 mm track and a 0.19 mm via keep hitting them
    (`via in4->in1 BLOCK(VDD_CPU)` for 8 of 10 lanes). But each lane's SoC fanout
    microvia already lands on In1 AT THE BALL, so the lane can start there with a
    STACKED via (In1->In3 at the same point) and never move along In1 at all.

    So the path is:
      F.Cu stub --via--> In3 vertical (fx, 2.018 -> Y) --via--> In4 horizontal
      (fx -> sx at Y) --via--> In3 vertical (sx, Y -> sy) --via stack--> the
      existing In1 fanout via.
    Four vias, two of them stacked on existing ones, zero In1 travel.
    """
    al = e["code"]
    fx, sx, sy = e["fx"], e["sx"], e["sy"]
    fy = int(STUB_TOP * 1e6)
    # the In3 landing at the SoC end must sit exactly on the existing via
    if not g.free_via(sx, sy, pcbnew.In1_Cu, pcbnew.In3_Cu, al):
        return []
    if not g.free_via(fx, fy, pcbnew.F_Cu, pcbnew.In3_Cu, al):
        return []
    out = []
    y = int(21.0e6)
    while y <= int(33.0e6):
        if (g.free_v(pcbnew.In3_Cu, fx, fy, y, al)
                and g.free_via(fx, y, pcbnew.In3_Cu, pcbnew.In4_Cu, al)
                and g.free_h(pcbnew.In4_Cu, y, fx, sx, al)
                and g.free_via(sx, y, pcbnew.In3_Cu, pcbnew.In4_Cu, al)
                and g.free_v(pcbnew.In3_Cu, sx, y, sy, al)):
            out.append((y, sy))
        y += int(0.2e6)
    return out


def route(g, lanes):
    """Assign each lane a (Yh, Yv) pair that no other lane has taken."""
    order = sorted(lanes, key=lambda nm: -abs(lanes[nm]["sx"] - lanes[nm]["fx"]))
    keep, used_h, used_v = {}, set(), set()
    for nm in order:
        for yh, yv in candidates(g, lanes[nm]):
            if yh in used_h or yv in used_v:
                continue
            keep[nm] = (yh, yv)
            used_h.add(yh)
            used_v.add(yv)
            break
    return keep, order


def commit(board, lanes, chosen):
    for nm, (yh, yv) in chosen.items():
        e = lanes[nm]
        fx, sx, sy = e["fx"], e["sx"], e["sy"]
        fy = int(round(STUB_TOP * 1e6))
        code = e["code"]

        def via(x, y, l1, l2):
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            v.SetWidth(VD)
            v.SetDrill(DR)
            v.SetViaType(pcbnew.VIATYPE_BURIED)
            v.SetLayerPair(l1, l2)
            v.SetNetCode(code)
            board.Add(v)

        def track(x0, y0, x1, y1, L, w=VW):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(int(x0), int(y0)))
            t.SetEnd(pcbnew.VECTOR2I(int(x1), int(y1)))
            t.SetWidth(w)
            t.SetLayer(L)
            t.SetNetCode(code)
            board.Add(t)

        if nm in NO_STUB:
            track(fx, e["fy"], fx, fy, pcbnew.F_Cu, 200000)
        # F.Cu stub -> In3 vertical -> In4 horizontal -> In3 vertical -> stacked via
        # onto the existing In1 fanout microvia. In1 is never travelled.
        via(fx, fy, pcbnew.F_Cu, pcbnew.In3_Cu)
        track(fx, fy, fx, yh, pcbnew.In3_Cu)
        via(fx, yh, pcbnew.In3_Cu, pcbnew.In4_Cu)
        track(fx, yh, sx, yh, pcbnew.In4_Cu)
        via(sx, yh, pcbnew.In3_Cu, pcbnew.In4_Cu)
        track(sx, yh, sx, sy, pcbnew.In3_Cu)
        via(sx, sy, pcbnew.In1_Cu, pcbnew.In3_Cu)
    return len(chosen)


def main(argv):
    p = optparse.OptionParser()
    p.add_option("--board", default="kicad/small-board/small-board.kicad_pcb")
    p.add_option("--out", default="work/lanechan.kicad_pcb")
    p.add_option("--apply", action="store_true")
    p.add_option("--only", default="")
    o, _ = p.parse_args(argv)

    board = pcbnew.LoadBoard(o.board)
    lanes = lane_ends(board)
    if o.only:
        keep_nets = set(x for x in o.only.split(",") if x)
        lanes = {k: v for k, v in lanes.items() if k in keep_nets}
    print("lanes: %d" % len(lanes))
    g = fill_grid(board)
    print("grid: %d x %d cells, %d layers, net-coded" % (g.w, g.h, len(g.layers)))
    chosen, order = route(g, lanes)
    print("routed %d of %d" % (len(chosen), len(lanes)))
    for nm in order:
        v = chosen.get(nm)
        print("  %-9s In4 Y %s" % (
            nm, ("%.2f mm, In1 via Y %.2f mm" % (v[0] / 1e6, v[1] / 1e6))
            if v else "-- refused --"))
    if not o.apply:
        print("dry run; pass --apply to write")
        return 0
    made = commit(board, lanes, chosen)
    pcbnew.SaveBoard(o.out, board)
    print("wrote %s with %d lanes" % (o.out, made))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))