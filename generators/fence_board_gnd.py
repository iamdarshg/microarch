"""Fence every GND pad on a whole board into its own single-pad net.

WHY THIS EXISTS
===============
The whole board is the only routing problem with no merge step, so it has no
cross-region shorts. It has failed for one reason, measured repeatedly:

    a whole-board run with GND as a normal net gives the router 463 GND pads as
    terminals -> `gpio tasks 33 -> 264`, every one `failed: net GND (timeout)`,
    `32/534 terminals in 423 s`.

and the alternative that made regions fast -- clearing GND pads to net code 0 --
is invisible to copperline, because its importer drops pads with
`!has_net || net == 0` (`src/kicad.cpp` L321). An invisible pad is not an
obstacle: that is the mechanism behind every 199-short merge.

A net with EXACTLY ONE pad is neither a terminal pair nor invisible:
  * the copper is real and carries a real net id, so clearance is enforced and
    nothing may be routed across the pad;
  * there is no second terminal, so no routing task is created.

So fencing GND should give a whole-board run that neither times out on GND nor
draws across it. GND is restored afterwards by `pour_planes.py` (the four GND
zones) plus `gnd_stitch.py` / `gnd_via_in_pad.py`, which is how GND is meant to
be distributed on this board anyway.

USAGE
    python -X utf8 generators/fence_board_gnd.py <in.kicad_pcb> <out.kicad_pcb>
"""
import os
import sys

import pcbnew


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, dst = argv
    b = pcbnew.LoadBoard(os.path.abspath(src))
    if b is None:
        print("could not load %s" % src)
        return 1

    seen = 0
    fenced = 0
    idx = 0
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nm = p.GetNetname()
            if nm != "GND":
                continue
            seen += 1
            idx += 1
            ni = pcbnew.NETINFO_ITEM(b, "GFENCE_%d" % idx)
            b.Add(ni)
            p.SetNet(ni)
            fenced += 1

    # The GND zones would still be GND copper, but a zone is not a pad: leaving
    # them in place is harmless for the router (it reads filled polygons) and
    # keeps the board usable if the run is abandoned. They are re-poured after.
    b.Save(os.path.abspath(dst))
    print("GND pads seen %d, fenced %d -> %s" % (seen, fenced, dst))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))