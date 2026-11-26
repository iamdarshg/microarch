"""Remove every track (segment or arc) on the GND net; keep GND vias.

Why this is safe and why it is needed
-------------------------------------
GND on this board is POURED on four layers (F.Cu, B.Cu, In2.Cu, In5.Cu) and tied
together by stitching vias and stacked via-in-pad pairs.  A GND *segment* adds no
connectivity that the pours do not already provide, but it does add two failure
modes:

  * DRC ``track_dangling`` -- the router leaves short GND stubs whose far end
    reaches nothing, because it was routing a region file that had no pour in it.
    The merged board therefore reports ~199 dangling GND tracks that are pure
    noise in the violation count.
  * a short path.  A GND segment that ends near a foreign pad is a short; the
    pour would have yielded by its clearance, the segment does not.

Measured on the running chain board (294 footprints, 3 regions merged): 199
``track_dangling`` violations, every one a GND segment of 0.68-1.19 mm.

GND VIAS ARE KEPT.  A via is a hole through the board tying the pours on
different layers together; ``gnd_stitch.py`` and ``gnd_via_in_pad.py`` exist to
add exactly those.  Deleting them would break the plane connection this project
spent a range establishing (GND unconnected 77 -> 23).

Usage
-----
    python -X utf8 generators/strip_gnd_tracks.py <board.kicad_pcb> [--apply]

Without ``--apply`` it only reports what it would remove.
"""

import sys
import pcbnew

MM = 1_000_000.0


def main():
    if len(sys.argv) < 2:
        print("usage: strip_gnd_tracks.py <board.kicad_pcb> [--apply]")
        return 2
    path = sys.argv[1]
    apply = "--apply" in sys.argv[2:]

    board = pcbnew.LoadBoard(path)
    # Collect first: board.Remove() corrupts this pcbnew build's SWIG wrapper, so
    # nothing may be queried after the first removal in this process.
    doomed = []
    n_seg = n_arc = 0
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        net = t.GetNetname()
        if net == "GND" or net.endswith("/GND"):
            doomed.append(t)
            if t.Type() == pcbnew.PCB_ARC_T:
                n_arc += 1
            else:
                n_seg += 1

    total = len(list(board.GetTracks()))
    print("board: %d copper objects, %d footprints" % (total, len(board.GetFootprints())))
    print("GND segments to remove: %d (arcs %d)" % (n_seg + n_arc, n_arc))
    print("GND vias kept: %d" % sum(1 for t in board.GetTracks()
                                    if t.Type() == pcbnew.PCB_VIA_T
                                    and (t.GetNetname() == "GND"
                                         or t.GetNetname().endswith("/GND"))))
    if not apply:
        print("dry run -- pass --apply to remove")
        return 0

    for t in doomed:
        board.Remove(t)
    pcbnew.SaveBoard(path, board)
    # Do not re-query the board: the wrapper is corrupt after Remove().  The
    # arithmetic below is from the counts taken before removal.
    print("removed %d GND segments; %d copper objects remain"
          % (n_seg + n_arc, total - (n_seg + n_arc)))
    return 0


if __name__ == "__main__":
    sys.exit(main())