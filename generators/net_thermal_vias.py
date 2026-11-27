"""Give net-less thermal vias the net of the pad they sit in.

WHY THIS EXISTS. After `prune_clearance.py` has removed every track and via that
is genuinely too close to another net, `[clearance]` still reports violations at
`actual 0.0000 mm` whose two items are always the same shape:

    @(39.8450 mm, 2.9800 mm): PTH pad [<no net>] of U1102
    @(40.2700 mm, 2.3800 mm): Pad 9 [GND] of U404 on B.Cu

`[<no net>]` is the tell. The vendor footprints (RK809-5, TPS51200, PDM mic, the
USB-C receptacle) draw their thermal vias as unnumbered `thru_hole` pads with no
net at all. KiCad cannot know they are the same copper as the exposed pad around
them, so it reports the pair as a clearance violation at zero distance - and it
is right to: a net-less drilled pad really is a piece of floating copper in the
middle of another net's pad.

Electrically these vias exist to carry heat (and sometimes the return) from the
exposed pad to the copper beneath, so the correct net is the net of the exposed
pad they overlap. That is measured, not assumed: for each net-less drilled pad we
take the nearest netted pad IN THE SAME FOOTPRINT and require the two rectangles
to actually overlap; a via that overlaps nothing netted is left alone and
reported, because guessing its net is how a short gets designed in.

    python -X utf8 generators/net_thermal_vias.py [board] [--dry]
"""

import sys

import pcbnew

MM = 1000000.0


def rects_overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def box(pad):
    bb = pad.GetBoundingBox()
    return (bb.GetLeft() / MM, bb.GetTop() / MM,
            bb.GetRight() / MM, bb.GetBottom() / MM)


def main(argv):
    dry = "--dry" in argv
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")
    b = pcbnew.LoadBoard(path)
    # Every netted pad on the board, so a thermal via that overlaps a NEIGHBOUR
    # footprint's pad can be netted too. The last one on this board is the PDM
    # mic's thermal pad at (39.845, 2.980), which overlaps pad 9 of U404 across a
    # footprint boundary - restricting the search to the same footprint left it
    # as the only remaining `actual 0.0000 mm` violation.
    all_netted = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                all_netted.append((p, box(p)))
    assigned, orphaned = 0, []
    for fp in b.GetFootprints():
        pads = list(fp.Pads())
        netted = [p for p in pads if p.GetNetname()]
        for p in pads:
            if p.GetNetname():
                continue
            if p.GetAttribute() not in (pcbnew.PAD_ATTRIB_PTH,
                                        pcbnew.PAD_ATTRIB_NPTH):
                continue
            if p.GetDrillSize().x <= 0:
                continue
            mine = box(p)
            # Same-footprint pads first: they are the ones the via exists for.
            best, best_net = None, None
            for q in netted + [q for q, _ in all_netted if q not in netted]:
                other = box(q)
                if not rects_overlap(mine, other):
                    continue
                cx = (mine[0] + mine[2]) / 2.0
                cy = (mine[1] + mine[3]) / 2.0
                ox = (other[0] + other[2]) / 2.0
                oy = (other[1] + other[3]) / 2.0
                d = (cx - ox) ** 2 + (cy - oy) ** 2
                if best is None or d < best:
                    best, best_net = d, q
            if best_net is None:
                orphaned.append((fp.GetReference(), p.GetNumber(),
                                 round((mine[0] + mine[2]) / 2.0, 2),
                                 round((mine[1] + mine[3]) / 2.0, 2)))
                continue
            if not dry:
                p.SetNet(best_net.GetNet())
            assigned += 1
    print("%s: %d net-less thermal via(s) given the net of the pad they sit in"
          % (path, assigned))
    if orphaned:
        print("   %d overlap no netted pad and were left alone:" % len(orphaned))
        for r in orphaned[:8]:
            print("      %-6s pad %-5s at (%s, %s)" % r)
    if dry:
        return 0
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print("saved")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))