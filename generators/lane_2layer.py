"""Feasibility test: can the 10 DSI lanes close on In1 + B.Cu with vias?

WHY THIS EXISTS. The single-layer A* result is not a tuning failure, it is
arithmetic. At the SoC the ten DSI balls sit in a 2 x 5 grid at 0.500 mm pitch
(x 5.47..7.47, y 19.97/20.47); at the connector J901 the same ten lanes appear in
the OPPOSITE left-to-right order (D0 7.20, D1 8.20, D2 12.20, D3 13.20, CK 14.20).
Ten paths between two ordered point sets with the order reversed are a
PERMUTATION, and a permutation has no planar (crossing-free) routing: no
single-layer solution exists, however much room the corridor has. The measured
corridor width (95..123 free 0.25 mm columns in every 1 mm row band) therefore
never mattered -- which is also why the 20/20 dry run produced 118 shorts: the
router was drawing crossings.

Two layers remove the obstruction because two nets may cross in XY as long as
they are on different copper. In1 and B.Cu are the only layers with real room
(In2/In5 are solid GND planes, In3/In4/In6 carry VCC_DDR, VCC_3V3 and VCC_1V8
pours). This script measures whether that is actually true on this board before
anyone spends time building the tool out.

Lane geometry already on the board, measured:
  SoC end  -- every DSI ball HAS a fanout microvia on In1 at the pad centre
  finger   -- 8 of 10 have a 1.000 mm F.Cu stub from the finger pad (y=1.018)
             up to y=2.018; DSI_CLKN and DSI_D1N have none yet
A via 0.20/0.10 at (fx, 2.018) is legal: the finger pads stop at y=1.768, giving
0.250 mm, and the neighbour pad edge is 0.35 mm away in x, against the 0.189 mm a
0.20 mm via needs. That 2.018 stub length is not arbitrary -- it is the clearance.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew

import route_short as R

LANES = ("DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
         "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN")
STUB_TOP = 2.018
ROUTE_LAYERS = (pcbnew.In1_Cu, pcbnew.B_Cu)
LANE_W = 0.12
CLR = R.CLR
GRID_PAD = R.GRID_PAD


def build(field, L, other_rect, nm, segs, vias, holes):
    SEP = CLR + LANE_W / 2 + GRID_PAD
    field.block_edge(L, R.EDGE + LANE_W / 2)
    for (r, onm, cu) in other_rect:
        if onm == nm or L not in cu:
            continue
        field.block_rect(L, r[0], r[1], r[2], r[3], SEP)
    for onm, ss in segs.items():
        if onm == nm:
            continue
        for (ax, ay, bx, by, lay, hw) in ss:
            if lay != L:
                continue
            field.block_seg(L, ax, ay, bx, by, CLR + LANE_W / 2 + hw / 2 + GRID_PAD)
    for (vx, vy, dia, vnm) in vias:
        if vnm == nm:
            continue
        field.block_disc(L, vx, vy, CLR + LANE_W / 2 + dia / 2 + GRID_PAD)
    # the VIA mask is layer-independent in KiCad terms only where a through via
    # exists; here every candidate is a 0.20 mm through drill, so one mask serves.
    for (r, onm, cu) in other_rect:
        if onm == nm:
            continue
        field.block_via_rect(r[0], r[1], r[2], r[3], R.VIA_DIA / 2 + CLR)
    for (vx, vy, dia, vnm) in vias:
        if vnm == nm:
            continue
        field.block_via(vx, vy, dia / 2 + R.VIA_DIA / 2 + CLR)
    for (hx, hy, hr, *_r) in holes:
        field.block_via(hx, hy, hr + R.VIA_DIA / 2 + CLR)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "kicad/small-board/small-board.kicad_pcb"
    b, pads, pad_rect, other_rect, segs, vias = R.load(path)

    holes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                pos = p.GetPosition()
                holes.append((pos.x / 1e6, pos.y / 1e6, (p.GetDrillSize().x / 1e6) / 2.0, ""))

    ends = {}
    for leaf in LANES:
        nm = [k for k in pads if k.split("/")[-1] == leaf]
        if not nm:
            print("%-9s NO NET" % leaf)
            continue
        nm = nm[0]
        pl = pads[nm]
        soc = [p for p in pl if p[0] == "U1"]
        fing = [p for p in pl if p[0] != "U1"]
        if len(soc) != 1 or len(fing) != 1:
            print("%-9s expected 2 pads, got %d" % (leaf, len(pl)))
            continue
        # the existing fanout via at the SoC ball
        sv = [(vx, vy) for (vx, vy, dia, vnm) in vias
              if vnm == nm and abs(vx - soc[0][2]) < 0.02 and abs(vy - soc[0][3]) < 0.02]
        if not sv:
            print("%-9s no SoC fanout via at (%.2f,%.2f)" % (leaf, soc[0][2], soc[0][3]))
            continue
        ends[leaf] = (nm, (soc[0][2], soc[0][3]), (fing[0][2], STUB_TOP))

    print("lanes with both ends identified: %d of %d" % (len(ends), len(LANES)))

    ok_n = 0
    order = sorted(ends, key=lambda l: -abs(ends[l][1][1] - ends[l][2][1]))
    for leaf in order:
        nm, sp, fp = ends[leaf]
        field = R.Field()
        for L in ROUTE_LAYERS:
            build(field, L, other_rect, nm, segs, vias, holes)
        # open the two endpoints on every route layer, keeping foreign copper
        hard = [(r[0] - CLR - LANE_W / 2 - GRID_PAD, r[1] - CLR - LANE_W / 2 - GRID_PAD,
                 r[2] + CLR + LANE_W / 2 + GRID_PAD, r[3] + CLR + LANE_W / 2 + GRID_PAD)
                for (r, onm, cu) in other_rect
                if onm != nm and (pcbnew.In1_Cu in cu or pcbnew.B_Cu in cu)]
        for (px, py) in (sp, fp):
            for L in ROUTE_LAYERS:
                field.ok[L][field.ij(px, py)[0] * field.n + field.ij(px, py)[1]] = 1
                field.unblock_disc(L, px, py, 0.55, keep=hard)
            field.unblock_via_disc(px, py, R.VIA_ESCAPE_R, keep=hard, holes=holes, net=nm)
        si, sj = field.ij(fp[0], fp[1])
        gi, gj = field.ij(sp[0], sp[1])
        path = R.astar(field, (pcbnew.In1_Cu,), (pcbnew.In1_Cu,), (si, sj), (gi, gj),
                       layers=ROUTE_LAYERS)
        if path is None:
            print("  %-9s no path on In1+B.Cu" % leaf)
            continue
        pts = R.simplify(path, field)
        nodes = [(L, i * R.GRID, j * R.GRID) for (L, i, j) in pts]
        nodes[0] = (nodes[0][0], fp[0], fp[1])
        nodes[-1] = (nodes[-1][0], sp[0], sp[1])
        ok, why = R.verify(nm, nodes, pad_rect, other_rect, segs, vias, holes)
        if not ok:
            print("  %-9s %s" % (leaf, why))
            continue
        vused = sum(1 for k in range(len(nodes) - 1) if nodes[k][0] != nodes[k + 1][0])
        ln = sum(abs(nodes[k + 1][1] - nodes[k][1]) + abs(nodes[k + 1][2] - nodes[k][2])
                 for k in range(len(nodes) - 1))
        print("  %-9s OK  %5.2f mm  %d via(s)  layers %s"
              % (leaf, ln, vused, sorted({L for (L, _, _) in nodes})))
        ok_n += 1
        # commit this lane so the next one sees it, exactly as the real router must
        for k in range(len(nodes) - 1):
            (Lk, x0, y0), (Ln, x1, y1) = nodes[k], nodes[k + 1]
            if Lk == Ln:
                segs.setdefault(nm, []).append((x0, y0, x1, y1, Lk, LANE_W))
            else:
                vias.append((x0, y0, R.VIA_DIA, nm))
    print("\nrouted %d of %d lanes on In1+B.Cu" % (ok_n, len(ends)))
    return 0


if __name__ == "__main__":
    sys.exit(main())