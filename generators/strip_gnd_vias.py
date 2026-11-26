"""Write a copy of the target board with every GND via removed, so region copper
can be checked and merged against GND PADS ONLY.

WHY. `gnd_clear_check.py` measured gpio's routed copper as 90 colliding / 14 clear
segments against the current board, i.e. 13.5% keepable -- which would make every
merge worthless. But the board it measured against already carried 349 GND vias
from `gnd_stitch.py`, and 320 of those are the 2 mm STITCHING GRID, spread evenly
over the whole surface. They are an artefact of an earlier step, not design intent:
their purpose is to tie the planes together, and the correct point in the flow to
add them is AFTER routing, when they can be placed only where a legal spot exists
(gnd_stitch.py already rejects positions near other-net tracks).

So the merge order is: strip GND vias -> merge region copper -> fill -> prune ->
re-stitch -> fill. This script produces the stripped board for that order.

GND PADS are deliberately KEPT: they are real terminals and region copper must not
cross them. Only vias are removed.

Usage:
    python -X utf8 generators/strip_gnd_vias.py <in.kicad_pcb> <out.kicad_pcb>
"""
import sys

import pcbnew

MM = 1000000.0


def main(argv):
    if len(argv) < 2:
        print("usage: strip_gnd_vias.py <in.kicad_pcb> <out.kicad_pcb>")
        return 2
    src, dst = argv[0], argv[1]
    b = pcbnew.LoadBoard(src)

    # COLLECT FIRST, DELETE SECOND. board.Remove() corrupts this pcnew build's
    # SWIG wrapper for objects fetched afterwards, so everything that needs
    # reading is read before the first removal.
    tracks = list(b.GetTracks())
    total = len(tracks)
    gnd_vias = [t for t in tracks
                if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
    kept = total - len(gnd_vias)

    for t in gnd_vias:
        b.Remove(t)

    # re-pad the ground pours where the removed vias left relief, so the saved
    # file is self-consistent even before fill_zones.py runs
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(dst, b)

    print("removed %d GND vias of %d copper objects; %d kept"
          % (len(gnd_vias), total, kept))
    print("saved", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))