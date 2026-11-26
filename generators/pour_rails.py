"""Pour power rails as zones, so rail distribution stops needing 300 tracks.

THE MEASUREMENT THAT MOTIVATES THIS. After the shorts were pruned away the board
had 273 routed segments and 499 unconnected DRC items, and the unconnected items
were not spread over the signal nets -- they were concentrated in the supply
rails:

    VCC_DDR      112
    VCC_3V3      104
    VTT           64
    VCC3V3_SYS    60
    VCC_1V8       50
    VCCA_1V8      26

That is 416 of 499. Each of those nets is a handful of regulator pins plus tens
of bypass caps and BGA balls spread across the board, so connecting them with
tracks is a distribution problem, not a routing problem: `VCC_DDR` alone has 56
pads. Dense boards do not solve it with tracks. They pour the rail on the layer
where its pads live, and a filled zone connects every same-net pad inside it
automatically -- which is also better electrically (lower impedance, more copper
than any practical trace).

HOW IT IS DONE, and the three details that make it safe:

  * one zone per rail, on the side that actually holds that rail's pads (counted,
    not assumed -- the DRAM is on F.Cu, the eMMC on B.Cu, and a zone on the wrong
    side connects nothing);
  * the zone is clamped to the rail's own pad bounding box plus a margin, so a
    rail does not try to flood the whole board and fight the GND pour everywhere;
  * priority above the GND pour (GND stays at 0), so where the two overlap the
    rail wins and GND fills around it. This is the opposite of the usual
    power-plane priority and it is deliberate: a fragmented rail is a broken
    rail, a fragmented ground pour is still a ground pour.

Clearance is the Default class value (0.09 mm), not the 0.30 used for the ground
planes, because these zones sit *inside* routed copper and a pour that cannot
reach the spaces between tracks connects nothing.

Run: python -X utf8 generators\pour_rails.py [--dry]
Then: kicad-cli pcb drc  (the measurement is the DRC delta, not the zone count)
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

# nets worth pouring: the ones whose unconnected count is large. Measured from
# the DRC report, not guessed; small rails (a regulator pin and two caps) are
# cheaper to route than to pour and are left alone.
RAILS = [
    "VCC_DDR", "VCC_3V3", "VTT", "VCC3V3_SYS", "VCC_1V8",
    "VCCA_1V8", "VDD_LOGIC", "VDD_CPU", "VDD_GPU", "VSYS",
]

MARGIN = 0.60      # mm beyond the rail's pad bounding box
CLEARANCE = 0.09   # mm, Default class
MIN_THICK = 0.10   # mm
PRIORITY = 2       # above the GND pour (0) and its planes


def pad_box(board, netname):
    """Bounding box of every pad on this net, and the side holding most of them."""
    xs, ys, front, back = [], [], 0, 0
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != netname:
                continue
            bb = p.GetBoundingBox()
            xs += [pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetRight())]
            ys += [pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetBottom())]
            if p.GetLayer() == pcbnew.B_Cu:
                back += 1
            else:
                front += 1
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys),
            pcbnew.B_Cu if back > front else pcbnew.F_Cu, front, back)


def existing(board):
    """(net, layer) pairs already poured, so this script is idempotent."""
    out = set()
    for i in range(board.GetAreaCount()):
        z = board.GetArea(i)
        lay = list(z.GetLayerSet().Seq())[0]
        out.add((z.GetNetname(), board.GetLayerName(lay)))
    return out


def rect_zone(board, box, net, layer, priority, clearance=CLEARANCE):
    x0, y0, x1, y1 = box
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetLocalClearance(int(clearance * MM))
    z.SetMinThickness(int(MIN_THICK * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(int(0.25 * MM))
    z.SetThermalReliefSpokeWidth(int(0.25 * MM))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetAssignedPriority(priority)
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        chain.Append(int(x * MM), int(y * MM))
    chain.SetClosed(True)
    z.Outline().AddOutline(chain)
    board.Add(z)
    return z


def main(argv):
    dry = "--dry" in argv
    board = pcbnew.LoadBoard(BOARD)
    have = existing(board)

    print("board: %d footprints, %d zones, %d pads"
          % (len(list(board.GetFootprints())), board.GetAreaCount(),
             sum(len(list(fp.Pads())) for fp in board.GetFootprints())))

    planned = []
    for name in RAILS:
        info = pad_box(board, name)
        if info is None:
            print("  %-12s no pads -- skipped" % name)
            continue
        x0, y0, x1, y1, layer, front, back = info
        if (name, board.GetLayerName(layer)) in have:
            print("  %-12s already poured on %s" % (name,
                                                    board.GetLayerName(layer)))
            continue
        bx = (max(0.6, x0 - MARGIN), max(0.6, y0 - MARGIN),
              min(41.4, x1 + MARGIN), min(41.4, y1 + MARGIN))
        planned.append((name, bx, layer, front, back))
        print("  %-12s %d F / %d B pads -> pour on %-4s over %.1f x %.1f mm"
              % (name, front, back, board.GetLayerName(layer),
                 bx[2] - bx[0], bx[3] - bx[1]))

    if dry:
        print("dry run: %d zone(s) would be added" % len(planned))
        return 0

    if not planned:
        print("nothing to do")
        return 0

    for name, bx, layer, _f, _b in planned:
        net = board.FindNet(name)
        if net is None:
            print("  !! %s vanished from the board" % name)
            continue
        rect_zone(board, bx, net, layer, PRIORITY)

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    print("zones now %d, filled and saved" % board.GetAreaCount())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))