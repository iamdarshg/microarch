"""Hand-route the MIPI lane halves: one In1 run between two existing endpoints.

WHY THIS SHAPE AND NOT FAN AND NOT A ROUTER -- the geometry was measured, not assumed:

  * At the SoC end every DSI lane ALREADY has a fanout microvia on In1 at its ball
    (measured: DSI_D0P via at 7.47,20.47; DSI_D2N at 5.97,20.47; ...). Nothing needs
    to be added there.
  * At the connector end every DSI lane ALREADY has an F.Cu stub from the finger pad
    at y=1.018 up to y=2.018 (measured, 1.000 mm long, 0.20 mm wide). Nothing needs to
    be added there either -- except one microvia at the stub's top to reach In1.
  * A track cannot leave a DSI ball sideways (0.500 pitch / 0.250 pads = 0.250 mm gap
    vs 0.298 mm needed) and cannot enter the finger field on an inner layer (0.200 mm
    gap vs 0.32 mm). Both are why the two ends are already stub-and-via: the only
    remaining work is the layer-legal run between them.
  * The band x 3.60..6.60, y 2.05..5.55 is measured EMPTY on F.Cu (0 pads, 0 tracks,
    one 0.45 mm GND via at 5.00,5.00), so a via at the top of each finger stub at
    y=2.018 is legal: the neighbouring finger pad edge is 0.250 mm away and a 0.20 mm
    via needs 0.189 mm.

So the task reduces to: for each lane, A* on In1 from the existing finger-stub top
(fx, 2.018) to the existing SoC fanout via (sx, 20.47). One via plus one In1 path.

Every emitted segment is re-measured by route_short.verify() with exact geometry; the
grid only proposes the shape. Point-sampled clearance is never used -- that mistake
already shorted this board 32 times in rail_via_offset.py.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew

import route_short as R

MM = 1000000.0

CLR = 0.089
LANE_W = 0.12          # MIPI netclass width in generators/rules.py
VIA_DIA = 0.20
VIA_DRILL = 0.10
STUB_TOP_DSI = 2.018   # measured top of every DSI finger stub
STUB_TOP_CSI = 7.122   # measured top of the CSI finger stubs that have one

DSI = ["DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
       "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN"]


def lane_ends(pads, lanes):
    out = {}
    for nm, pl in pads.items():
        leaf = nm.split("/")[-1]
        if leaf not in lanes:
            continue
        if len(pl) != 2:
            raise SystemExit("%s has %d pads, expected 2" % (leaf, len(pl)))
        a, c = pl
        if a[0] == "U1":
            soc, fing = a, c
        elif c[0] == "U1":
            soc, fing = c, a
        else:
            raise SystemExit("%s has no U1 end" % leaf)
        out[leaf] = {"soc": soc, "finger": fing, "net": nm}
    missing = set(lanes) - set(out)
    if missing:
        raise SystemExit("not a 2-pad net: %s" % sorted(missing))
    return out


def end_vias(vias, net):
    """Every existing via on this net, as (x, y, dia)."""
    return [(x, y, d) for (x, y, d, n) in vias if n == net]


def pick_ends(ends, vias, net, leaf, stub_top):
    """(finger-side via site, SoC-side existing via) for one lane."""
    sx, sy = ends[leaf]["soc"][2], ends[leaf]["soc"][3]
    fx = ends[leaf]["finger"][2]
    vs = end_vias(vias, net)
    soc_via = None
    for (x, y, d) in vs:
        if abs(x - sx) < 0.30 and abs(y - sy) < 0.30:
            soc_via = (x, y, d)
            break
    if soc_via is None:
        soc_via = (sx, sy, VIA_DIA)   # will be created via-in-pad
    return (fx, stub_top), soc_via


def build_field(nm, other_rect, segs, vias, holes, pts, esc=0.55, ignore=()):
    field = R.Field()
    field.block_edge(pcbnew.In1_Cu, R.EDGE + LANE_W / 2)
    SEP = CLR + LANE_W / 2 + R.GRID_PAD
    for (hx, hy, hr, *_r) in holes:
        field.block_via(hx, hy, hr + VIA_DIA / 2 + CLR + R.GRID_PAD)
    for (r, onm, ocu) in other_rect:
        if onm == nm or onm in ignore or pcbnew.In1_Cu not in ocu:
            continue
        field.block_rect(pcbnew.In1_Cu, r[0], r[1], r[2], r[3], SEP)
        field.block_via_rect(r[0], r[1], r[2], r[3], VIA_DIA / 2 + CLR + R.GRID_PAD)
    for onm, ss in segs.items():
        if onm == nm or onm in ignore:
            continue
        for (ax, ay, bx, by, lay, hw) in ss:
            field.block_via_seg(ax, ay, bx, by,
                                VIA_DIA / 2 + CLR + hw / 2 + R.GRID_PAD)
            if lay != pcbnew.In1_Cu:
                continue
            field.block_seg(pcbnew.In1_Cu, ax, ay, bx, by,
                            CLR + LANE_W / 2 + hw / 2 + R.GRID_PAD)
    for (vx, vy, dia, vnm) in vias:
        if vnm == nm or vnm in ignore:
            continue
        field.block_disc(pcbnew.In1_Cu, vx, vy, CLR + LANE_W / 2 + dia / 2 + R.GRID_PAD)
        field.block_via(vx, vy, dia / 2 + VIA_DIA / 2 + CLR + R.GRID_PAD)
    hard = [(r[0] - SEP, r[1] - SEP, r[2] + SEP, r[3] + SEP)
            for (r, onm, cu) in other_rect
            if onm != nm and onm not in ignore and pcbnew.In1_Cu in cu]
    for (px, py) in pts:
        i, j = field.ij(px, py)
        field.ok[pcbnew.In1_Cu][i * field.n + j] = 1
        field.unblock_disc(pcbnew.In1_Cu, px, py, esc, keep=hard)
        field.unblock_via_disc(px, py, R.VIA_ESCAPE_R, keep=hard, holes=holes, net=nm)
    return field


def main():
    board_path = sys.argv[1] if len(sys.argv) > 1 else "kicad/small-board/small-board.kicad_pcb"
    apply_ = "--apply" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    # --ignore NAME[,NAME]: treat those nets' copper as absent while searching.
    # This is a HYPOTHESIS TEST, not a route: it answers "if this net moved, would
    # the lanes close?" without ripping anything up. Two-island flooding can only
    # prove connectivity, which is why `drop PDM_CLK` equalised both floods and
    # still reported joined=False -- the probe cell, not the geometry. Here the path
    # that comes back is real and verify() is told to ignore the same nets.
    ignore = set()
    if "--ignore" in sys.argv:
        ignore = set(sys.argv[sys.argv.index("--ignore") + 1].split(","))
    lanes = DSI if only is None else [l for l in DSI if l in only]

    b, pads, pad_rect, other_rect, segs, vias = R.load(board_path)
    ends = lane_ends(pads, lanes)

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / MM, pos.y / MM, (p.GetDrillSize().x / MM) / 2.0, ""))
    for (vx, vy, dia, vnm) in vias:
        holes.append((vx, vy, dia / 2.0, vnm))

    added = collections.defaultdict(list)
    new_vias = []
    built = []
    refuse = collections.Counter()

    # Longest lane first: the DDR/rail congestion is in the middle of the board and
    # the long lanes need the open space before the short ones fragment it.
    order = sorted(lanes, key=lambda l: -abs(ends[l]["soc"][2] - ends[l]["finger"][2]))

    for leaf in order:
        nm = ends[leaf]["net"]
        fpt, (svx, svy, svd) = pick_ends(ends, vias, nm, leaf, STUB_TOP_DSI)
        fx = fpt[0]
        segs2 = dict(segs)
        for k, v in added.items():
            segs2[k] = list(segs2.get(k, [])) + v
        vias2 = list(vias) + new_vias

        field = build_field(nm, other_rect, segs2, vias2, holes,
                            [(fpt[0], fpt[1]), (svx, svy)], ignore=ignore)
        si, sj = field.ij(fpt[0], fpt[1])
        gi, gj = field.ij(svx, svy)
        path = R.astar(field, (pcbnew.In1_Cu,), (pcbnew.In1_Cu,), (si, sj), (gi, gj),
                       layers=(pcbnew.In1_Cu,))
        if path is None:
            refuse["no path"] += 1
            print("  %-9s no path  (%.2f,%.2f) -> (%.2f,%.2f)" % (leaf[4:], fx, fpt[1], svx, svy))
            continue
        pts = R.simplify(path, field)
        nodes = [(L, i * R.GRID, j * R.GRID) for (L, i, j) in pts]
        nodes[0] = (nodes[0][0], fpt[0], fpt[1])
        nodes[-1] = (nodes[-1][0], svx, svy)
        # verify() must see the same world the search saw, so the ignored nets are
        # filtered out of its inputs too. Patching the failure string instead would
        # hide a genuine violation that happens to name an ignored net.
        segs_v = {k: v for k, v in segs2.items() if k not in ignore}
        vias_v = [t for t in vias2 if t[3] not in ignore]
        rects_v = [t for t in other_rect if t[1] not in ignore]
        ok, why = R.verify(nm, nodes, pad_rect, rects_v, segs_v, vias_v, holes)
        if not ok:
            refuse["verify:" + why.split(":")[0]] += 1
            print("  %-9s %s" % (leaf[4:], why))
            continue
        length = sum(abs(nodes[k + 1][1] - nodes[k][1]) + abs(nodes[k + 1][2] - nodes[k][2])
                     for k in range(len(nodes) - 1))
        built.append((leaf, nm, nodes, fpt, (svx, svy, svd)))
        for k in range(len(nodes) - 1):
            (L0, x0, y0), (L1, x1, y1) = nodes[k], nodes[k + 1]
            if L0 == L1 and (abs(x0 - x1) > 1e-9 or abs(y0 - y1) > 1e-9):
                added[nm].append((x0, y0, x1, y1, L0, LANE_W))
        new_vias.append((fpt[0], fpt[1], VIA_DIA, nm))
        print("  %-9s OK  len %6.2f mm  finger-via (%.2f,%.2f)  soc-via (%.2f,%.2f)"
              % (leaf[4:], length, fpt[0], fpt[1], svx, svy))

    print("routed %d of %d   refused %s" % (len(built), len(lanes), dict(refuse)))
    if not apply_:
        print("(dry run -- pass --apply to write)")
        return 0 if built else 1

    net_by_name = {}
    for nm in set(t[1] for t in built):
        net_by_name[nm] = b.FindNet(nm)
        if net_by_name[nm] is None:
            raise SystemExit("board has no net %s" % nm)
    for (leaf, nm, nodes, fpt, socvia) in built:
        for k in range(len(nodes) - 1):
            (L0, x0, y0), (L1, x1, y1) = nodes[k], nodes[k + 1]
            if L0 != L1 or (abs(x0 - x1) < 1e-9 and abs(y0 - y1) < 1e-9):
                continue
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(int(round(x0 * MM)), int(round(y0 * MM))))
            t.SetEnd(pcbnew.VECTOR2I(int(round(x1 * MM)), int(round(y1 * MM))))
            t.SetWidth(int(round(LANE_W * MM)))
            t.SetLayer(L0)
            t.SetNet(net_by_name[nm])
            b.Add(t)
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(int(round(fpt[0] * MM)), int(round(fpt[1] * MM))))
        v.SetDrill(int(round(VIA_DRILL * MM)))
        v.SetWidth(int(round(VIA_DIA * MM)))
        v.SetViaType(pcbnew.VIATYPE_MICROVIA)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.In1_Cu)
        v.SetNet(net_by_name[nm])
        b.Add(v)
    pcbnew.SaveBoard(board_path, b)
    print("saved %s" % board_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())