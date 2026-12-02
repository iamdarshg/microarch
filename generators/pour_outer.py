"""Add the outer-layer GND pours to an already-routed board, then refill.

Order matters and this is the post-route half of it. `pour_base.py` puts the two
inner planes down BEFORE routing, because the router needs the reference and the
GND return. Outer pours are the opposite case: they must come AFTER routing,
because they fill whatever the tracks leave free. Pouring them first measured
+199 `silk_overlap` rows and left the router with no room on F.Cu/B.Cu.

Refill is a separate step from adding the zones, and it is where this project has
been bitten: `ZONE_FILLER.Fill()` uses the loaded board's design settings, so a
board whose file stem does not match a `.kicad_dru`/`.kicad_pro` in the same
directory refills with KiCad defaults. The measured result was a board that went
from a clean census to 1194 violations including 206 `hole_clearance`. So the
stem is checked, not assumed.

Usage: pour_outer.py <in.kicad_pcb> <out.kicad_pcb>
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pour_base import MM, add_zone, outline          # noqa: E402


def main(argv):
    if len(argv) != 2:
        print("usage: pour_outer.py <in.kicad_pcb> <out.kicad_pcb>")
        return 2
    src, dst = argv
    stem = os.path.splitext(os.path.basename(dst))[0]
    d = os.path.dirname(os.path.abspath(dst))
    for ext in (".kicad_pro", ".kicad_dru"):
        if not os.path.exists(os.path.join(d, stem + ext)):
            print("REFUSING: %s%s missing beside output; the refill would use "
                  "KiCad defaults instead of this project's rules." % (stem, ext))
            return 3

    board = pcbnew.LoadBoard(src)
    poured = {board.GetLayerName(z.GetLayer()) for z in board.Zones()}
    gnd = None
    for _, ni in board.GetNetInfo().NetsByNetcode().items():
        if ni.GetNetname() == "GND":
            gnd = ni
            break
    if gnd is None:
        print("no GND net")
        return 4

    x0, y0, x1, y1 = outline(board)
    box = (x0 + 0.50, y0 + 0.50, x1 - 0.50, y1 - 0.50)
    added = 0
    for name in ("F.Cu", "B.Cu"):
        if name in poured:
            print("  %-6s already poured, skipped" % name)
            continue
        add_zone(board, board.GetLayerID(name), gnd, box, 0.30)
        print("  %-6s GND pour" % name)
        added += 1

    # Refill every zone, not only the new ones: an existing plane filled against
    # the old track set is stale once routing added copper.
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(dst)
    print("added %d outer pour(s), %d zone(s) total, refilled -> %s"
          % (added, board.GetAreaCount(), dst))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))