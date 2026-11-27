"""Delete every track that sits on a plane layer, then refill.

WHY. In2.Cu and In5.Cu are the ground return planes - the whole reason this
stackup is 8 layers rather than 6. Signal copper there cuts the return path
under the DDR bus and the MIPI pairs, which is worse than not routing the net at
all: an unrouted net is a known-open connection, a severed return plane is a
silent SI failure that still passes DRC.

Measured on this board: 54 segments on In2.Cu (53) and In5.Cu (1) from
VCC_3V3 16, VSYS 6, CHG_TS 6, VCCA_1V8 5, SDIO_D0 5, VDDA_0V9 3 and others.
They survived because the region router ran on a copy whose plane-ness was not
expressed (the DSN path gets `(type plane)` plus a wire_keepout; the kicad_pcb
path gets neither - `src/kicad.cpp::parse_layers` never sets layer_type).

The cost is quoted, not hidden: deleting these reduces connectivity, and the
honest number is printed after the refill.

    python -X utf8 generators/strip_plane_tracks.py [board] [--dry]
"""

import sys

import pcbnew

PLANES = ("In2.Cu", "In5.Cu")


def main(argv):
    dry = "--dry" in argv
    argv = [a for a in argv if a != "--dry"]
    path = argv[0] if argv else r"kicad/small-board/small-board.kicad_pcb"

    b = pcbnew.LoadBoard(path)
    plane_ids = {b.GetLayerID(n) for n in PLANES if b.GetLayerID(n) >= 0}

    # Count everything BEFORE removing: board.Remove() corrupts this pcbnew
    # build's SWIG wrapper, so a GetTracks() afterwards can raise
    # TypeError: 'SwigPyObject' object is not iterable.
    doomed = []
    before = 0
    per_net = {}
    for t in b.GetTracks():
        before += 1
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        lid = t.GetLayer()
        if lid in plane_ids:
            doomed.append(t)
            n = t.GetNetname()
            per_net[n] = per_net.get(n, 0) + 1

    print("%s: %d copper objects, %d on plane layers"
          % (path, before, len(doomed)))
    for n, c in sorted(per_net.items(), key=lambda kv: -kv[1]):
        print("   %-46s %d" % (n, c))

    if dry or not doomed:
        return 0

    for t in doomed:
        b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print("removed %d plane-layer segment(s), refilled and saved" % len(doomed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))