"""Build a single-net routing problem: ONE net routed, everything else fenced.

WHY THIS FORMULATION. The ten-region merge is at 55 complete nets of 275, and
the 611 still-isolated pads are concentrated in fifteen nets (GND 95, VTT 32,
VCC_3V3 24, VCC_DDR 23, VCC3V3_SYS 22, VCC_1V8 11, VDD_LOGIC 8, ...). Region
routing fails on exactly those nets because a region owns a net only when it
holds most of that net's pads, and a power rail's pads are everywhere: VCC_3V3
has 53 pads spread across nine regions, so no region ever owned enough of it to
finish it.

Routing ONE net at a time removes that failure mode. Everything the router does
not own is fenced into one-pad nets (`PFENCE_n`) -- copper present so clearance
is enforced, no second terminal so no routing task, which is the mechanism
measured in split_regions.py. The router then sees a two-terminal problem (or an
N-pad problem for a rail) plus a field of obstacles, which is a size it finished
in 18-51 s repeatedly.

KEPT COPPER. Tracks of the target net that already exist are left alone so a
re-run improves rather than restarts; every other track is re-homed onto
`XFENCE_n` so it stays a real obstacle.

    python -X utf8 generators/one_net.py <net> <in.kicad_pcb> <out.kicad_pcb>
"""

import os
import sys

import pcbnew

MM = 1000000.0


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    want, src, dst = argv
    b = pcbnew.LoadBoard(src)

    # Does the net exist, and how many pads does it have?
    pads = [p for fp in b.GetFootprints() for p in fp.Pads()
            if p.GetNetname() == want]
    if len(pads) < 2:
        print("net %r has %d pads -- nothing to route" % (want, len(pads)))
        return 2

    # Keep the target net's own tracks; fence everything else so it is an
    # obstacle that produces no task.
    fi = 0
    for t in b.GetTracks():
        if t.GetNetname() == want:
            continue
        fi += 1
        ni = pcbnew.NETINFO_ITEM(b, "XFENCE_%d" % fi)
        b.Add(ni)
        t.SetNet(ni)

    # Fence every foreign pad, GND included: a GND pad is the most important
    # obstacle on this board (463 of them, and the pour needs 0.28 mm inside a
    # 0.26 mm gap, so the ball field cannot be crossed at all).
    fp_i = 0
    gp_i = 0
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n == want:
                continue
            if not n:
                # A no-net pad is invisible to copperline (src/kicad.cpp L321
                # drops !has_net), so it must get a fence net too.
                pass
            if n.startswith("GND"):
                gp_i += 1
                name = "GFENCE_%d" % gp_i
            else:
                fp_i += 1
                name = "PFENCE_%d" % fp_i
            ni = pcbnew.NETINFO_ITEM(b, name)
            b.Add(ni)
            p.SetNet(ni)

    # Fill so the pour is a real obstacle too (the importer reads filled_polygon,
    # not the zone outline).
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(dst)
    print("%s: %d pads, fenced %d tracks / %d GND pads / %d other pads -> %s"
          % (want, len(pads), fi, gp_i, fp_i, os.path.basename(dst)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))