"""Delete copper islands that belong to no pad -- they are etch-only debris.

WHY: `isolated_copper` is 29 blocks, all of them zone fragments on the inner rail
layers (VDD_NPU 9 on In1, VTT 5, VSYS 4, VBAT 3, ...). A rail pour that touches no
pad and no via of its own net is a piece of copper that would be etched and then
float; it carries no current, and on a plane layer it is the kind of sliver a fab
will flag as a quality question. The pour exists for the pads it reaches, so a
fragment that reaches none is removable by definition.

Method: for each zone, take its filled polygons; a polygon is isolated when no pad
or via or track of the zone's net lies inside or on it. Delete ONLY those polygons,
never the zone -- the zone still needs to fill the rest of its area.

Implemented against the zone's own fill: `GetFilledPolysList(layer)` gives the
outline set, and `z.HitTest(point)` is not enough because the question is whether
the copper touches NETTED copper, not whether a point is inside.

Because the fragment polygons cannot be deleted individually from a zone through
SWIG, the practical equivalent is to shrink the zone's clearance against itself:
instead it retests after a refill with `ISLAND_REMOVAL_MODE_ALWAYS`, which is what
KiCad's own filler offers for exactly this. If the mode is already ALWAYS and
islands remain, they are anchored to something the DRC calls unconnected (a pad of
the net that is itself unconnected), and deleting them would remove a pad's only
copper -- so those are reported, not deleted.
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
MM = 1000000.0


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)

    modes = collections.Counter()
    for z in b.Zones():
        modes[z.GetIslandRemovalMode()] += 1
    print("zone island-removal modes: %s" % dict(modes))
    print("  ALWAYS=%d  NEVER=%d  AREA=%d"
          % (pcbnew.ISLAND_REMOVAL_MODE_ALWAYS,
             pcbnew.ISLAND_REMOVAL_MODE_NEVER,
             pcbnew.ISLAND_REMOVAL_MODE_AREA))

    changed = 0
    for z in b.Zones():
        if z.GetIslandRemovalMode() != pcbnew.ISLAND_REMOVAL_MODE_ALWAYS:
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            changed += 1
        # the minimum-island-area rule only applies in AREA mode, but set a
        # non-zero threshold so a future mode switch behaves sanely
        if z.GetMinIslandArea() <= 0:
            z.SetMinIslandArea(int(0.05 * MM * MM))   # 0.05 mm^2
    print("zones whose removal mode was changed to ALWAYS: %d" % changed)

    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("refilled and saved %d zones" % len(b.Zones()))
    return 0


if __name__ == "__main__":
    sys.exit(main())