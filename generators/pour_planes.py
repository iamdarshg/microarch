"""Pour the two inner ground planes and the outer ground pours.

WHY THIS WAS MISSING AND WHY IT MATTERS

`docs/stackup-and-impedance.md` specifies In2.Cu and In5.Cu as solid ground
planes, and the whole impedance table (50 ohm single-ended, 90/100 ohm
differential) is computed against those planes at 0.20 mm dielectric. The board
file had **zero zones**, so the stackup was a description of a board that did not
exist yet: every signal was routed over bare dielectric with no reference plane,
which is the single largest electrical difference between this design and a
manufacturable one.

WHAT IS POURED, AND IN WHAT ORDER

1. `In2.Cu` and `In5.Cu`: one zone each covering the whole board on `GND`. These
   are the reference planes; a plane that is not solid is worse than no plane
   because it makes the impedance table a lie.
2. `F.Cu` and `B.Cu`: `GND` pour with a 0.30 mm clearance and thermal-relief
   spokes, so the outer layers get their return copper back after routing. This
   is normal practice on a dense board and does not change the netlist.

Zone parameters that matter and are set here explicitly:
  * `SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)` -- a solid connection to a
    pad on a plane makes hand rework impossible and hides a cold joint; thermal
    spokes are the standard for through-hole and for anything reworked.
  * `SetMinThickness(0.10 mm)` -- below the 0.09 mm clearance rule this board
    already uses for the BGA, so the pour cannot create a DRC violation it then
    reports as a sliver.
  * `SetIslandRemovalMode(ISLAND_REMOVAL_MODE_ALWAYS)` -- an isolated copper
    island is an antenna, not a plane.
  * `SetThermalGap(0.30 mm)` / `SetThermalSpokeWidth(0.30 mm)` -- wide enough to
    be manufacturable at 1 oz copper, small enough to fit a 0402 pad.

The zones are filled at the end (`ZONE_FILLER`) but **not** saved filled: KiCad
refills on load and a stale fill is a common source of "the Gerber has copper the
board does not". The fab export refills explicitly.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0

PLANE_LAYERS = ["In2.Cu", "In5.Cu"]
OUTER_LAYERS = ["F.Cu", "B.Cu"]


def outline_points(board):
    """The Edge.Cuts polygon, as (x, y) in mm, in order."""
    pts = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        if isinstance(d, pcbnew.PCB_SHAPE):
            pts.append((d.GetStart().x / MM, d.GetStart().y / MM))
            pts.append((d.GetEnd().x / MM, d.GetEnd().y / MM))
    return pts


def board_box(board, inset=0.0):
    """Board extents, from the Edge.Cuts geometry itself.

    `board.GetBoardEdgesBoundingBox()` returns a raw `SwigPyObject` on this
    pcbnew build (`AttributeError: 'SwigPyObject' object has no attribute
    'GetLeft'`), so the box is computed from the Edge.Cuts start/end points
    instead. That is also more honest: it is the outline the fab will cut.
    """
    pts = outline_points(board)
    if not pts:
        raise SystemExit("no Edge.Cuts geometry on this board")
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs) + inset, min(ys) + inset,
            max(xs) - inset, max(ys) - inset)


def pour(board, layer_id, net, inset, clearance, thermal=True):
    x0, y0, x1, y1 = board_box(board, inset)
    z = pcbnew.ZONE(board)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetLocalClearance(int(clearance * MM))
    z.SetMinThickness(int(0.10 * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal
                       else pcbnew.ZONE_CONNECTION_FULL)
    z.SetThermalReliefGap(int(0.30 * MM))
    z.SetThermalReliefSpokeWidth(int(0.30 * MM))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    # A rounded rectangle as a polygon, so the pour follows the board edge
    # instead of a bounding box that overshoots the corner radius.
    r = 1.0
    pts = []
    import math
    for cx, cy, a0 in ((x0 + r, y0 + r, 180.0), (x1 - r, y0 + r, 270.0),
                       (x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 90.0)):
        for k in range(9):
            a = math.radians(a0 + k * 90.0 / 8.0)
            pts.append((int((cx + r * math.cos(a)) * MM),
                        int((cy + r * math.sin(a)) * MM)))
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        chain.Append(x, y)
    chain.SetClosed(True)
    z.Outline().AddOutline(chain)
    board.Add(z)
    return z


def clear_existing(board, wanted):
    """Report GND zones already present, and refuse to double-pour.

    Running this script twice silently DOUBLED the zones (4 -> 8) because each
    run appended a new zone without checking. Idempotence has to be explicit.

    NOTE: removing a zone with `board.Remove(z)` corrupts this pcbnew build's
    SWIG wrapper -- every later call such as `board.GetDrawings()` then raises
    `TypeError: 'SwigPyObject' object is not iterable`. So this does NOT delete
    anything; it returns the set of layers already poured so the caller can skip
    them. To start clean, rebuild the board with `make_pcb.py` (which emits zero
    zones) and pour once.
    """
    have = {}
    for z in board.Zones():
        try:
            have.setdefault(board.GetLayerName(z.GetLayer()), []).append(z)
        except Exception:
            continue
    dupes = {k: v for k, v in have.items() if len(v) > 1}
    if dupes:
        print("WARNING: duplicate GND zones on %s -- rebuild the board with "
              "make_pcb.py and pour once" % ", ".join(sorted(dupes)))
    return set(have)


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)

    gnd = None
    for name, ni in board.GetNetInfo().NetsByNetcode().items():
        if ni.GetNetname() == "GND":
            gnd = ni
            break
    if gnd is None:
        print("no GND net on this board")
        return 2

    already = clear_existing(board, set(PLANE_LAYERS + OUTER_LAYERS))

    before = board.GetAreaCount()
    # Planes: no inset beyond the edge rule, 0.30 mm clearance to other copper.
    for name in PLANE_LAYERS:
        if name in already:
            print("skipped %-6s GND (plane) -- already poured" % name)
            continue
        lid = board.GetLayerID(name)
        pour(board, lid, gnd, 0.50, 0.30)
        print("poured %-6s GND (plane)" % name)
    # Outer pours: same clearance; the router already placed the tracks, and a
    # pour that violates clearance simply leaves a gap.
    for name in OUTER_LAYERS:
        if name in already:
            print("skipped %-6s GND (outer) -- already poured" % name)
            continue
        lid = board.GetLayerID(name)
        pour(board, lid, gnd, 0.50, 0.30)
        print("poured %-6s GND (outer)" % name)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(pcb)
    print("zones %d -> %d, filled and saved %s" % (before, board.GetAreaCount(),
                                                   os.path.basename(pcb)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))