"""Connect GND pads the pour cannot reach, by stacking microvias to a plane.

THE MISTAKE THIS CORRECTS

Earlier I reasoned "a GND ball already connects to the pour on its own face, so a
via-in-pad adds nothing" and deleted 199 GND microvias. Measured now: **151 of
463 GND pads are not inside their own side's pour at all.**

The arithmetic says why. A 0.5 mm-pitch BGA leaves 0.26 mm between pads; a pour
needs 2 x 0.09 clearance plus 0.10 minimum thickness = 0.28 mm. So the F.Cu pour
physically cannot enter the interior of the RK3562 field, and 43 of U1's 167 GND
balls sit in that interior. The same is true of the eMMC (5) and every other
fine-pitch part. Those pads had no path to ground at all.

WHY NOT A THROUGH VIA

A through via at 0.45/0.20 needs 0.45 + 2 x 0.09 = 0.63 mm of lateral room, and
only 0.26 mm exists between pads. That is the same wall that stops the router's
fanout, so a through via cannot serve these pads either.

WHY STACKED MICROVIAS

A laser microvia spans exactly one dielectric: F.Cu->In1.Cu for a front part,
In6.Cu->B.Cu for a back part. Neither reaches a plane. To get from the surface to
In2.Cu you stack two: F.Cu->In1.Cu then In1.Cu->In2.Cu, coincident in XY. This is
ordinary HDI practice (PCBWay's advanced tier does stacked microvias) and it is
the only structure that fits a 0.26 mm gap.

For a back-side part the mirror is B.Cu->In6.Cu then In6.Cu->In5.Cu.

WHAT THIS DOES NOT DO

It does not connect the *signal* pads. Those need real routing, and routing is a
separate problem (see reports/routing-status.md). This script only closes the
ground return, which is what makes the planes meaningful.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(os.path.dirname(HERE), "kicad", "small-board",
                     "small-board.kicad_pcb")

MM = 1000000.0
VIA_DIA = 0.20
VIA_DRILL = 0.10


def add_micro(board, pos, net_code, top, bottom):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pos)
    v.SetViaType(pcbnew.VIATYPE_MICROVIA)   # MUST precede SetLayerPair
    v.SetWidth(int(VIA_DIA * MM))
    v.SetDrill(int(VIA_DRILL * MM))
    v.SetLayerPair(board.GetLayerID(top), board.GetLayerID(bottom))
    v.SetNetCode(net_code)
    board.Add(v)
    return v


def main():
    if not os.path.exists(BOARD):
        raise SystemExit("no board at %s" % BOARD)
    board = pcbnew.LoadBoard(BOARD)
    net = board.FindNet("GND")
    if net is None:
        raise SystemExit("no GND net on this board")
    code = net.GetNetCode()

    fills = {}
    for i in range(board.GetAreaCount()):
        z = board.GetArea(i)
        lay = list(z.GetLayerSet().Seq())[0]
        fills[lay] = z.GetFilledPolysList(lay)

    # A GND via already at a pad's centre means this pad is handled; do not
    # double-stack, or the second pair lands on the first and DRC calls it a
    # duplicate hole.
    have = set()
    # EVERY drilled hole blocks, whatever its net. The vendor QFN footprints
    # draw their thermal vias as unnumbered `thru_hole` pads with NO net, so a
    # net-based test misses them and a microvia lands on top -- DRC then reports
    # `Items shorting two nets (nets GND and )`, which is a real short because
    # that hole belongs to the exposed pad. Learned by producing exactly 4 of
    # them the first time this script ran.
    blocked = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if t.GetNetname() == "GND":
                have.add((p.x, p.y))
            blocked.append((p.x, p.y))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH,
                                    pcbnew.PAD_ATTRIB_NPTH):
                c = p.GetPosition()
                if p.GetDrillSize().x > 0:
                    blocked.append((c.x, c.y))

    front = back = done = blocked_by_hole = 0
    for fp in board.GetFootprints():
        fp_layer = fp.GetLayer()
        for p in fp.Pads():
            if p.GetNetname() != "GND":
                continue
            lay = p.GetLayer()
            f = fills.get(lay)
            pos = p.GetPosition()
            if f is not None and f.Contains(pos):
                continue                      # the pour already reaches it
            if (pos.x, pos.y) in have:
                done += 1
                continue
            # refuse to co-locate with any existing hole, not just a GND one
            if any((pos.x - bx) ** 2 + (pos.y - by) ** 2 < (0.30 * MM) ** 2
                   for bx, by in blocked):
                blocked_by_hole += 1
                continue
            if fp_layer == pcbnew.B_Cu:
                add_micro(board, pos, code, "B.Cu", "In6.Cu")
                add_micro(board, pos, code, "In6.Cu", "In5.Cu")
                back += 1
            else:
                add_micro(board, pos, code, "F.Cu", "In1.Cu")
                add_micro(board, pos, code, "In1.Cu", "In2.Cu")
                front += 1
            have.add((pos.x, pos.y))

    print("stacked microvia pairs: front %d, back %d  (%d already had a via, "
          "%d blocked by an existing hole)"
          % (front, back, done, blocked_by_hole))
    if front + back == 0:
        raise SystemExit("nothing to do -- no GND pad is outside its pour")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(BOARD)
    print("refilled and saved %s" % os.path.basename(BOARD))


if __name__ == "__main__":
    sys.exit(main())