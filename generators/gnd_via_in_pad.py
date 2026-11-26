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
import math

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(os.path.dirname(HERE), "kicad", "small-board",
                     "small-board.kicad_pcb")

MM = 1000000.0
VIA_DIA = 0.20
VIA_DRILL = 0.10
VIA_R = VIA_DIA / 2.0    # mm, half the microvia diameter
CLEAR = 0.09             # mm, the board's Default netclass clearance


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

    # SIGNAL COPPER IS AN OBSTACLE TOO, ON EVERY LAYER. A stacked microvia pair
    # at a pad's centre is a hole at that x,y in F.Cu, In1.Cu and In2.Cu (or the
    # B-side mirror), so any routed segment passing over that point on ANY of
    # those layers is a short. The router laid 428 segments on F.Cu/In1.Cu while
    # this script still tested only drilled holes, and DRC named the result:
    #     [shorting_items]: Items shorting two nets (nets GND and VBUS_C)
    #         @(16.2400, 20.6200): Micro Via [GND] on F.Cu - In1.Cu
    #         @(16.5301, 20.0974): Track [VBUS_C] on In1.Cu, length 1.0903 mm
    # Point-to-segment distance is the test, with the track's half-width added to
    # the via's own radius so touching copper is rejected, not only overlap.
    segs = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        a, b = t.GetStart(), t.GetEnd()
        segs.append((a.x / 1e6, a.y / 1e6, b.x / 1e6, b.y / 1e6,
                     t.GetWidth() / 2e6))

    # ROUTED VIAS ARE OBSTACLES TOO, and the first version of this guard missed
    # them because it only collected non-via tracks. The router lays through
    # vias; a GND microvia stack placed 0.17 mm from one is a short between the
    # two barrels, which DRC reported exactly:
    #     [shorting_items]: nets WIFI_REG_ON and GND
    #         @(7.1400, 8.2200): Via [WIFI_REG_ON] on F.Cu - B.Cu
    #         @(6.9700, 8.4700): Micro Via [GND] on F.Cu - In1.Cu
    # Drill diameter is the spacing number that matters for a barrel, not the
    # pad diameter, because two drills that do not touch are two holes.
    via_pts = []
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        if t.GetNetname() in ("", "GND"):
            continue
        p = t.GetPosition()
        via_pts.append((p.x / 1e6, p.y / 1e6,
                        t.GetDrillValue() / 2e6))

    def near_track(px, py):
        x, y = px / 1e6, py / 1e6
        for ax, ay, bx, by, hw in segs:
            dx, dy = bx - ax, by - ay
            if dx == 0.0 and dy == 0.0:
                d = math.hypot(x - ax, y - ay)
            else:
                u = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
                u = max(0.0, min(1.0, u))
                d = math.hypot(x - (ax + u * dx), y - (ay + u * dy))
            if d < VIA_R + hw + CLEAR:
                return True
        for vx, vy, vr in via_pts:
            if math.hypot(x - vx, y - vy) < VIA_R + vr + CLEAR:
                return True
        return False
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH,
                                    pcbnew.PAD_ATTRIB_NPTH):
                c = p.GetPosition()
                if p.GetDrillSize().x > 0:
                    blocked.append((c.x, c.y))

    front = back = done = blocked_by_hole = blocked_by_track = 0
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
            # and refuse to drill through routed copper on any layer
            if near_track(pos.x, pos.y):
                blocked_by_track += 1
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
          "%d blocked by an existing hole, %d blocked by routed copper)"
          % (front, back, done, blocked_by_hole, blocked_by_track))
    if front + back == 0:
        raise SystemExit("nothing to do -- no GND pad is outside its pour")

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(BOARD)
    print("refilled and saved %s" % os.path.basename(BOARD))


if __name__ == "__main__":
    sys.exit(main())