"""Escape every fine-pitch BGA ball with a via IN the pad, and put rails on
the inner layers that the vias make reachable.

THE ARITHMETIC THAT MAKES THIS LEGAL, which is the whole point.

Both routers we tried stall at the same stage: leaving the 0.5 mm ball fields.

    pad centres             0.500 mm
    pad size                0.240 mm  ->  gap between pad edges 0.260 mm
    a via placed BESIDE a pad needs  0.200 dia + 2 x 0.090 = 0.380 mm

0.380 > 0.260, so a via can never sit between two balls. freerouting reported it
as `committed 0/92 escape routes for U202 (71 rejected by DRC)`; copperline as
`pads_infeasible 335, reason no_exit_sectors`. Neither is a search-budget
failure -- the copper has nowhere to go.

A via placed IN the pad needs no gap at all:

    via edge to neighbouring pad edge = 0.500 - 0.100 - 0.120 = 0.280 mm

which passes the 0.090 mm Default rule with 0.19 mm to spare, and the via sits
entirely inside its own pad (0.200 < 0.240) so it does not touch its own pad's
clearance either. So the pad -- not the router -- is the constraint, and putting
the via in the pad removes it.

THIS IS ALSO WHY THE RAILS WERE UNCONNECTED. 416 of the 499 unconnected DRC
items were supply rails (VCC_DDR 112, VCC_3V3 104, VTT 64, VCC3V3_SYS 60,
VCC_1V8 50, ...). A rail is not a routing problem, it is a distribution problem:
`VCC_DDR` alone has 56 pads scattered across the board. Dense boards pour the
rail on an inner layer and drop a via on every pad. An earlier attempt to pour
rails on F.Cu failed measurably -- 10 zones came out as 2.5 / 0.6 / 0.0 mm2
fragments because F.Cu is already full of pads, tracks and the GND pour, and two
of them (VDD_CPU, VCCA_1V8) came out at exactly 0.0 mm2. The inner layers are
empty, so the same pour succeeds there.

WHAT THIS SCRIPT DOES, in order:
  1. a through via in the centre of every netted ball of U1 and U501. Through,
     not microvia, because a through via reaches every layer including the inner
     ones the rails will use; it costs no horizontal room because it is in-pad.
  2. one zone per rail, on an inner layer, clamped to that rail's own pad
     bounding box plus a margin so it cannot flood the board.

Inner-layer assignment: In2 and In5 stay solid GND planes (the stackup's
reference planes, and the impedance table is computed against them). Rails go to
In3, In4 and In6; In1 keeps the signal routing it already has. With the balls'
vias in place every rail pad reaches all three, so the choice of layer per rail
is about congestion, not connectivity.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

VIA_DIA = 0.20
VIA_DRILL = 0.10
BALL_FIELDS = ("U1", "U501")      # the two 0.5 mm pitch packages

# rail -> inner layer. ONE RAIL PER LAYER, measured, not chosen by preference.
#
# A previous attempt shared layers (In3 carried VCC_DDR + VTT + VDD_LOGIC, In4
# carried VCC_3V3 + VCC3V3_SYS + VDD_CPU + VDD_GPU) on the theory that each
# zone is clamped to its own bbox so they would split instead of fight. They
# cannot: these rails are distributed (their bypass caps sit everywhere), so
# every bbox is essentially the whole board and the zones overlap. Measured
# filled areas from that run -- first rail per layer fine, every later rail
# shredded: In3 VCC_DDR 1008.6 mm2 vs VTT 0.5 / VDD_LOGIC 0.6; In4 VDD_GPU
# 1195.8 vs VCC_3V3 0.9 / VDD_CPU 0.4 / VCC3V3_SYS 0.5; In6 VCC_1V8 1425.0 vs
# VSYS 7.3 / VCCA_1V8 0.5. Priority does not help: the filler runs in order and
# a later zone only gets what the earlier one left.
#
# So the free inner layers are the scarce resource. In2/In5 are the GND
# reference planes and must stay solid (the impedance table is computed against
# them); In1 carries signal routing. That leaves exactly three, and they go to
# the three rails with the most unconnected DRC items:
RAIL_LAYER = {
    "VCC_DDR": "In3.Cu",      # 112 unconnected items, 56 pads
    "VCC_3V3": "In4.Cu",      # 104 items, 53 pads
    "VCC_1V8": "In6.Cu",      #  50 items, 25 pads
}
MARGIN = 0.80
CLEARANCE = 0.09
MIN_THICK = 0.10
PRIORITY = 3


def has_via(board, pos, tol=0.02):
    x, y = pos.x / MM, pos.y / MM
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        p = t.GetPosition()
        if abs(p.x / MM - x) < tol and abs(p.y / MM - y) < tol:
            return True
    return False


def add_ball_vias(board):
    added = {}
    for ref in BALL_FIELDS:
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            print("!! %s not found" % ref)
            continue
        n = 0
        for p in fp.Pads():
            net = p.GetNet()
            if not net or not net.GetNetname():
                continue
            pos = p.GetPosition()
            if has_via(board, pos):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pos)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetWidth(int(VIA_DIA * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(net)
            board.Add(v)
            n += 1
        added[ref] = n
        print("%s: %d pads, %d via-in-pad added" % (ref, len(list(fp.Pads())), n))
    return added


def pad_box(board, netname):
    xs, ys = [], []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != netname:
                continue
            bb = p.GetBoundingBox()
            xs += [pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())]
            ys += [pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())]
    if not xs:
        return None
    return (max(0.6, min(xs) - MARGIN), max(0.6, min(ys) - MARGIN),
            min(41.4, max(xs) + MARGIN), min(41.4, max(ys) + MARGIN))


def pour(board, netname, layername):
    box = pad_box(board, netname)
    if box is None:
        print("  %-12s no pads -- skipped" % netname)
        return False
    net = board.FindNet(netname)
    if net is None:
        print("  %-12s not on the board -- skipped" % netname)
        return False
    x0, y0, x1, y1 = box
    z = pcbnew.ZONE(board)
    z.SetLayer(board.GetLayerID(layername))
    z.SetNet(net)
    z.SetLocalClearance(int(CLEARANCE * MM))
    z.SetMinThickness(int(MIN_THICK * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)   # rails: solid, not thermal
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(PRIORITY)
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        chain.Append(int(x * MM), int(y * MM))
    chain.SetClosed(True)
    z.Outline().AddOutline(chain)
    board.Add(z)
    print("  %-12s %-6s over %.1f x %.1f mm"
          % (netname, layername, x1 - x0, y1 - y0))
    return True


def main(argv):
    dry = "--dry" in argv
    board = pcbnew.LoadBoard(BOARD)

    have = set()
    for i in range(board.GetAreaCount()):
        z = board.GetArea(i)
        lay = list(z.GetLayerSet().Seq())[0]
        have.add((z.GetNetname(), board.GetLayerName(lay)))

    if not dry:
        add_ball_vias(board)

    print("rail pours:")
    planned = 0
    for netname, layer in RAIL_LAYER.items():
        if (netname, layer) in have:
            print("  %-12s %-6s already poured" % (netname, layer))
            continue
        if dry:
            box = pad_box(board, netname)
            if box:
                print("  %-12s %-6s over %.1f x %.1f mm"
                      % (netname, layer, box[2] - box[0], box[3] - box[1]))
                planned += 1
            continue
        if pour(board, netname, layer):
            planned += 1

    if dry:
        print("dry run: %d ball vias + %d rail zones would be added" % (
            sum(len(list(board.FindFootprintByReference(r).Pads()))
                for r in BALL_FIELDS), planned))
        return 0

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    print("saved: %d zones, %d vias, %d tracks"
          % (board.GetAreaCount(),
             sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T),
             sum(1 for t in board.GetTracks() if t.Type() != pcbnew.PCB_VIA_T)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))