"""Give each region file a rectangular GND plane on the two inner ground layers,
so copperline treats GND as plane-backed instead of as 463 pad-to-pad tasks.

WHY THIS IS THE RIGHT MECHANISM, read out of copperline's own source rather than
guessed:
  * `include/router/board.h` L103 -- "A plane is fixed copper owned by one net on
    one layer. Terminals of that net may terminate directly into the plane ...
    instead of running point-to-point traces." `routable=false` means reference
    copper only.
  * `src/engine.cpp` L152-180 -- plane-backed nets produce plane-access tasks.
  * `src/analyze.cpp` L61-73 -- `plane_backed` is set from planes whose
    `routable` is true.

THE FAILURE THIS FIXES, measured both ways:
  * GND pads stripped to no-net: `gpio.kicad_pcb` had 0 GND pads and 549 no-net
    pads, so the router could not see them and drew tracks across all 463 GND pads
    on the real board -- 199-201 `shorting_items` on every merge.
  * GND pads kept with their net: the router then treated GND as a net to route
    and the gpio task count went 33 -> 378, routing 4 of 9 nets in 920 s.

A rectangular zone is deliberate: the filled pours carry far more vertices than
copperline accepts (measured: "copper zone ignored with warning: degenerate
polygon or over vertex cap (16384)"), while a rectangle is four points and covers
the same area.

Usage: python -X utf8 generators/region_gnd_plane.py work/regions/gpio.kicad_pcb
"""
import os
import sys

import pcbnew

MM = 1000000.0
LAYERS = ("In2.Cu", "In5.Cu")


def add_gnd_plates(path, margin=0.4):
    b = pcbnew.LoadBoard(path)
    gnd = b.FindNet("GND")
    if gnd is None:
        print("%s: no GND net -- nothing to do" % os.path.basename(path))
        return 0

    box = b.GetBoardEdgesBoundingBox()
    x1 = box.GetLeft() / MM + margin
    y1 = box.GetTop() / MM + margin
    x2 = box.GetRight() / MM - margin
    y2 = box.GetBottom() / MM - margin

    # idempotence: drop any GND zone we previously added, identified by our own
    # marker in its name, so re-running cannot stack duplicates.
    for z in list(b.Zones()):
        if z.GetZoneName() == "GND_PLANE_CL":
            b.Remove(z)

    added = []
    for lname in LAYERS:
        lid = b.GetLayerID(lname)
        if lid < 0:
            print("  %s: layer %s not in this board -- skipped" % (path, lname))
            continue
        z = pcbnew.ZONE(b)
        z.SetLayer(lid)
        z.SetNet(gnd)
        z.SetZoneName("GND_PLANE_CL")
        z.SetIsRuleArea(False)
        z.SetAssignedPriority(0)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
            ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        b.Add(z)
        added.append(lname)

    # FILL, or copperline ignores the plate. Measured on the first attempt:
    # `router: import: copper zone ignored with warning: unfilled zone (no
    # filled_polygon) on layer 'In2.Cu'` and `no usable polygon on any listed
    # layer` -- the kicad importer reads `filled_polygon`, not the zone outline,
    # so an added-but-unfilled zone is invisible. The fill is what makes the
    # plate exist as copper for the router.
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())

    b.Save(path)
    print("%s: GND plane on %s over %.1f x %.1f mm"
          % (os.path.basename(path), ",".join(added), x2 - x1, y2 - y1))
    return 0


def main(argv):
    if not argv:
        print("usage: region_gnd_plane.py <region.kicad_pcb> ...")
        return 2
    for p in argv:
        add_gnd_plates(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))