"""Two-layer MIPI lane router with randomised commit orders.

WHY TWO LAYERS IS THE ONLY OPTION, stated so it is not re-argued. The SoC side of
J901's ten lanes, in increasing ball x, is D3 D2 CK D1 D0. The connector side, in
increasing finger x, is D0 D1 D2 D3 CK. Going from one order to the other is the
permutation (4,3,5,2,1): it rises then falls, i.e. it is NOT monotone. A
non-monotone permutation cannot be drawn as crossing-free curves between two
point sets on two lines, and the connector's 0.300 x 1.500 pads at 0.500 pitch
block any path that tries to leave the channel round the side. So a single-layer
route is impossible for these ten nets by construction -- this replaces the
earlier "10 of 10 inverted" note, which was right about the inversion and wrong
about the consequence (it is not "no route", it is "no PLANAR route").

Two layers make crossings free. In1 and B.Cu are the only real choices: In2/In5
are solid GND, In3 carries VCC_DDR, In4 VCC_3V3, In6 VCC_1V8. Measured free area
in the channel box (x 13..23, y 2..10): In1 36 % and B.Cu 36 %.

WHY RANDOM RESTARTS. A greedy single-pass router is order-dependent: whichever
lane commits first takes the middle and can cut the corridor into strips too
narrow for the rest. Measured with the natural (longest-first) order: 5 of 10.
Randomising the order and keeping the best result is a cheap way to explore the
space without a rip-up engine, and it is honest -- the score is the number of
lanes whose copper is actually connected end to end, checked by verify().
"""
import collections
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew

import route_short as R

DSI = ("DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
       "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN")
CSI = ("CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N", "CSI_D2P", "CSI_D2N",
       "CSI_D3P", "CSI_D3N", "CSI_CLK0P", "CSI_CLK0N")
STUB_TOP = {"DSI": 2.018, "CSI": 7.122}
ROUTE_LAYERS = (pcbnew.In1_Cu, pcbnew.B_Cu)
LANE_W = 0.12
MM = 1000000.0


def load_ends(b, pads, vias, names, family):
    """Map family -> {leaf: (net, (soc_x, soc_y), (finger_x, stub_top))}.

    The SoC coordinate is the pad centre, which is where the existing fanout via
    sits, so the lane starts on copper that already exists. The finger coordinate
    is the top of that lane's existing F.Cu stub; where no stub exists the pad's
    own y is used and the caller must create one.
    """
    out = {}
    for leaf in names:
        hit = [k for k in pads if k.split("/")[-1] == leaf]
        if not hit:
            continue
        nm = hit[0]
        pl = pads[nm]
        soc = [p for p in pl if p[0] == "U1"]
        fing = [p for p in pl if p[0] != "U1"]
        if len(soc) != 1 or len(fing) != 1:
            continue
        out[leaf] = (nm, (soc[0][2], soc[0][3]), (fing[0][2], STUB_TOP[family]))
    return out


def build(field, L, other_rect, segs, vias, nm, holes):
    SEP = R.CLR + LANE_W / 2 + R.GRID_PAD
    # the vias this router uses run In1 -> B.Cu, so a pad on F.Cu only is not in
    # the barrel's path and must not block it. Getting this wrong rejected every
    # DSI lane against U1.F25 (an F.Cu-only, no-net SMD ball).
    SPAN = R.span_layers(pcbnew.In1_Cu, pcbnew.B_Cu)
    field.block_edge(L, R.EDGE + LANE_W / 2)
    for (r, onm, cu) in other_rect:
        if onm == nm or L not in cu:
            continue
        field.block_rect(L, r[0], r[1], r[2], r[3], SEP)
    for (r, onm, cu) in other_rect:
        if onm == nm or not (SPAN & set(cu)):
            continue
        field.block_via_rect(r[0], r[1], r[2], r[3], R.VIA_DIA / 2 + R.CLR + R.GRID_PAD)
    for onm, ss in segs.items():
        if onm == nm:
            continue
        for (ax, ay, bx, by, lay, hw) in ss:
            if lay in SPAN:
                field.block_via_seg(ax, ay, bx, by,
                                    R.VIA_DIA / 2 + R.CLR + hw / 2 + R.GRID_PAD)
            if lay != L:
                continue
            field.block_seg(L, ax, ay, bx, by, R.CLR + LANE_W / 2 + hw / 2 + R.GRID_PAD)
    for (vx, vy, dia, vnm) in vias:
        if vnm == nm:
            continue
        field.block_disc(L, vx, vy, R.CLR + LANE_W / 2 + dia / 2 + R.GRID_PAD)
        field.block_via(vx, vy, dia / 2 + R.VIA_DIA / 2 + R.CLR + R.GRID_PAD)
    for (hx, hy, hr, *_r) in holes:
        field.block_via(hx, hy, hr + R.VIA_DIA / 2 + R.CLR + R.GRID_PAD)


def attempt(ends, other_rect, segs0, vias0, holes, order, verbose=False):
    """Route the given lanes in `order`; return (made, segs, vias).

    Every committed lane is added to the obstacle set immediately. The earlier
    batch version checked all 20 against the pristine board and then wrote them
    together, which shorted 118 times -- a lane must see the lane before it.
    """
    segs = {k: list(v) for k, v in segs0.items()}
    vias = list(vias0)
    made = []
    for leaf in order:
        nm, sp, fp = ends[leaf]
        field = R.Field()
        for L in ROUTE_LAYERS:
            build(field, L, other_rect, segs, vias, nm, holes)
        hard = [(r[0] - R.CLR - LANE_W / 2 - R.GRID_PAD,
                 r[1] - R.CLR - LANE_W / 2 - R.GRID_PAD,
                 r[2] + R.CLR + LANE_W / 2 + R.GRID_PAD,
                 r[3] + R.CLR + LANE_W / 2 + R.GRID_PAD)
                for (r, onm, cu) in other_rect
                if onm != nm and (pcbnew.In1_Cu in cu or pcbnew.B_Cu in cu)]
        for (px, py) in (sp, fp):
            for L in ROUTE_LAYERS:
                i, j = field.ij(px, py)
                field.ok[L][i * field.n + j] = 1
                field.unblock_disc(L, px, py, 0.55, keep=hard)
            field.unblock_via_disc(px, py, R.VIA_ESCAPE_R, keep=hard, holes=holes, net=nm)
        si, sj = field.ij(fp[0], fp[1])
        gi, gj = field.ij(sp[0], sp[1])
        path = R.astar(field, (pcbnew.In1_Cu,), (pcbnew.In1_Cu,), (si, sj), (gi, gj),
                       layers=ROUTE_LAYERS)
        if path is None:
            if verbose:
                print("  %-9s no path" % leaf)
            continue
        nodes = [(L, i * R.GRID, j * R.GRID) for (L, i, j) in R.simplify(path, field)]
        nodes[0] = (nodes[0][0], fp[0], fp[1])
        nodes[-1] = (nodes[-1][0], sp[0], sp[1])
        ok, why = R.verify(nm, nodes, pad_rect_ref, other_rect, segs, vias, holes,
                           via_span=(pcbnew.In1_Cu, pcbnew.B_Cu))
        if not ok:
            if verbose:
                print("  %-9s %s" % (leaf, why))
            continue
        made.append((leaf, nm, nodes))
        for k in range(len(nodes) - 1):
            (Lk, x0, y0), (Ln, x1, y1) = nodes[k], nodes[k + 1]
            if Lk == Ln:
                segs.setdefault(nm, []).append((x0, y0, x1, y1, Lk, LANE_W))
            else:
                vias.append((x0, y0, R.VIA_DIA, nm))
    return made, segs, vias


def main():
    global pad_rect_ref
    path = sys.argv[1] if len(sys.argv) > 1 else "kicad/small-board/small-board.kicad_pcb"
    restarts = 40
    if "--restarts" in sys.argv:
        restarts = int(sys.argv[sys.argv.index("--restarts") + 1])
    family = "DSI" if "--csi" not in sys.argv else "CSI"
    names = DSI if family == "DSI" else CSI

    b, pads, pad_rect, other_rect, segs0, vias0 = R.load(path)
    pad_rect_ref = pad_rect
    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM, (p.GetDrillSize().x / MM) / 2.0, ""))

    ends = load_ends(b, pads, vias0, names, family)
    print("%s: %d of %d lanes have both ends" % (family, len(ends), len(names)))
    if not ends:
        return 1

    base = sorted(ends, key=lambda l: -abs(ends[l][1][1] - ends[l][2][1]))
    made, segs, vias = attempt(ends, other_rect, segs0, vias0, holes, base, verbose=True)
    best = (len(made), made, segs, vias, list(base))
    print("baseline longest-first: %d of %d" % (len(made), len(ends)))

    rnd = random.Random(1234)
    for r in range(restarts):
        order = list(ends)
        rnd.shuffle(order)
        m, s, v = attempt(ends, other_rect, segs0, vias0, holes, order)
        if len(m) > best[0]:
            best = (len(m), m, s, v, order)
            print("restart %2d: %d of %d  <- best" % (r, len(m), len(ends)))
        elif len(m) == len(ends):
            break
    print("\nBEST %d of %d lanes" % (best[0], len(ends)))
    print("order: %s" % " ".join(l[4:] for l in best[4]))
    if best[0] < len(ends):
        miss = [l for l in ends if l not in {m[0] for m in best[1]}]
        print("not routed: %s" % " ".join(l[4:] for l in miss))
    if "--apply" not in sys.argv:
        print("(dry run -- pass --apply to write %d lanes)" % best[0])
        return 0
    for (leaf, nm, nodes) in best[1]:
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
            else:
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
                v.SetViaType(pcbnew.VIATYPE_MICROVIA)
                v.SetLayerPair(pcbnew.In1_Cu, pcbnew.B_Cu)
                v.SetDrill(int(0.10 * MM))
                v.SetWidth(int(0.20 * MM))
                v.SetNet(net)
                b.Add(v)
    b.Save(path)
    print("written to %s" % path)
    return 0


pad_rect_ref = None

if __name__ == "__main__":
    sys.exit(main())