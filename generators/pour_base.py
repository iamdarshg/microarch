"""Pour the reference planes on a board that has none, without touching anything else.

WHY THIS EXISTS

The owner's placement was saved from pcbnew as pure geometry: 322 footprints, no
tracks, and **zero copper zones**. On this stackup In2.Cu and In5.Cu are the
ground reference planes (`docs/stackup-and-impedance.md`), so a board without
them is not merely unfinished -- every GND pad has nowhere to go. That is exactly
what copperline reported: `plane_access: []`, and 978 of 1089 routing failures
were `unattempted` with most of the rest `escape_infeasible` on GND.

Routing before pouring is the wrong order. This tool pours first.

DIFFERENCES FROM `pour_planes.py`, and why they are not preferences:

1. **Board path is an argument.** `pour_planes.py` defaults to the production
   board and would have poured onto it instead of the owner's file.
2. **The output keeps the project stem.** kicad-cli only applies project rules
   when a `<stem>.kicad_dru` and `<stem>.kicad_pro` sit beside `<stem>.kicad_pcb`,
   and ZONE_FILLER uses the loaded board's design settings. Filling a board whose
   stem does not match its project re-pours with default clearance -- measured
   earlier on this project as a jump to 1194 violations with 206 hole_clearance
   rows. So this rejects a mismatched stem instead of silently producing it.
3. **No `board.Remove`.** On this pcbnew build removing a zone corrupts the SWIG
   wrapper (later `board.GetDrawings()` raises `TypeError: 'SwigPyObject' object
   is not iterable`), so the zones are added to a board that has none and the
   input is left untouched.

Zone parameters, each with its reason:
  * `ZONE_CONNECTION_THERMAL` -- a solid connection to a plane hides a cold joint
    and makes rework impossible; spokes are the standard.
  * `SetMinThickness(0.10)` -- above the board's 0.09 mm BGA clearance, so the
    pour cannot manufacture a sliver that DRC then reports.
  * `ISLAND_REMOVAL_MODE_ALWAYS` -- an isolated island is an antenna, not a plane.
  * thermal gap/spoke 0.30 mm -- manufacturable at 1 oz, fits a 0402 pad.
  * plane clearance 0.30 mm; the plane itself is solid copper everywhere the
    clearance permits, which is what makes it a reference.

Usage: pour_base.py <in.kicad_pcb> <out.kicad_pcb>
"""
import math
import os
import sys

import pcbnew

MM = 1000000.0
PLANES = ["In2.Cu", "In5.Cu"]

# NO OUTER POURS BEFORE ROUTING. Measured on this board: pouring F.Cu and B.Cu
# adds 199 `silk_overlap` rows (external silk sits over the pour, which is
# physically fine but is 199 DRC rows) and 69 `starved_thermal` errors, and it
# fills the outer layers with copper the router then has to avoid. The inner
# planes are what the router needs -- they are the reference and the GND return --
# and they touch no silkscreen. Outer pours belong in a post-route pass.


def outline(board):
    pts = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        if isinstance(d, pcbnew.PCB_SHAPE):
            pts.append((d.GetStart().x / MM, d.GetStart().y / MM))
            pts.append((d.GetEnd().x / MM, d.GetEnd().y / MM))
    if not pts:
        raise SystemExit("no Edge.Cuts geometry: this is not a board outline")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def rounded_chain(x0, y0, x1, y1, r=1.0, seg=8):
    pts = []
    for cx, cy, a0 in ((x0 + r, y0 + r, 180.0), (x1 - r, y0 + r, 270.0),
                       (x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 90.0)):
        for k in range(seg + 1):
            a = math.radians(a0 + k * 90.0 / seg)
            pts.append((int((cx + r * math.cos(a)) * MM),
                        int((cy + r * math.sin(a)) * MM)))
    chain = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        chain.Append(x, y)
    chain.SetClosed(True)
    return chain


def add_zone(board, layer_id, net, box, clearance):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetLocalClearance(int(clearance * MM))
    z.SetMinThickness(int(0.10 * MM))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(int(0.30 * MM))
    z.SetThermalReliefSpokeWidth(int(0.30 * MM))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.Outline().AddOutline(rounded_chain(*box))
    board.Add(z)
    return z


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    src, dst = argv
    stem = os.path.splitext(os.path.basename(dst))[0]
    d = os.path.dirname(os.path.abspath(dst))
    for ext in (".kicad_pro", ".kicad_dru"):
        if not os.path.exists(os.path.join(d, stem + ext)):
            print("REFUSING: %s%s is missing beside the output. kicad-cli would "
                  "then ignore this project's rules and the fill would use "
                  "defaults." % (stem, ext))
            return 3

    board = pcbnew.LoadBoard(src)
    have = {}
    for z in board.Zones():
        have.setdefault(board.GetLayerName(z.GetLayer()), 0)
        have[board.GetLayerName(z.GetLayer())] += 1
    if have:
        print("input already has zones %s -- refusing to double-pour" % have)
        return 4

    gnd = None
    for _, ni in board.GetNetInfo().NetsByNetcode().items():
        if ni.GetNetname() == "GND":
            gnd = ni
            break
    if gnd is None:
        print("no GND net on this board")
        return 5

    x0, y0, x1, y1 = outline(board)
    box = (x0 + 0.50, y0 + 0.50, x1 - 0.50, y1 - 0.50)
    print("outline %.2f x %.2f mm, pouring the two inner planes" % (x1 - x0, y1 - y0))
    for name in PLANES:
        add_zone(board, board.GetLayerID(name), gnd, box, 0.30)
        print("  %-6s GND plane" % name)
    # outer-layer pours deliberately omitted; see the OUTERS note

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(dst)
    print("saved %s with %d zone(s)" % (dst, board.GetAreaCount()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))