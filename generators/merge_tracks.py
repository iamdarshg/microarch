"""Merge routed copper from a router output board onto the real project board.

WHY NOT JUST USE THE ROUTER'S FILE
----------------------------------
The routing problem is deliberately posed without GND: on this board GND is
poured, not routed (`pour_planes.py` + `gnd_stitch.py` + `gnd_via_in_pad.py`).
Removing the net from the DSN is the only way to stop the router spending its
search on 463 pads that copper pour will serve.

Measured consequence: the router's exported `kicad_pcb` contains **988 pads, not
1451** -- exactly 463 fewer, the GND pad count. Its exporter omits pads with no
net. So its board file is a routing result, not a board: using it directly would
delete every GND pad in the design.

This script therefore takes ONLY tracks and vias from the routed file and adds
them to the real board, matching nets BY NAME (net ids are assigned per file and
mean nothing across files). Pad geometry, footprints, zones and the outline come
from the project board, which was generated from the schematic.

Safety properties, because a merge is easy to get subtly wrong:
  * every source track's net name must exist on the target -- an unmatched net
    is counted and reported, never silently renumbered;
  * copied tracks keep their original layer and width;
  * vias keep their layer pair, drill and diameter;
  * the target board is re-read after saving so the printed counts describe the
    file the fab will see, not the in-memory object;
  * refuses to run if the target already has tracks, so a second merge cannot
    double the copper.

Usage: python merge_tracks.py <routed.kicad_pcb> <target.kicad_pcb> [out.kicad_pcb]
"""
import os
import sys

import pcbnew

MM = 1000000.0


def nm(mm):
    return int(round(mm * MM))


def main(argv):
    src_path, dst_path = argv[1], argv[2]
    out_path = dst_path
    skip = set()
    rest = []
    i = 3
    while i < len(argv):
        if argv[i] == "--skip-nets":
            skip = {s.strip() for s in argv[i + 1].split(",") if s.strip()}
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if rest:
        out_path = rest[0]

    src = pcbnew.LoadBoard(src_path)
    dst = pcbnew.LoadBoard(dst_path)

    existing = len(list(dst.GetTracks()))
    if existing:
        raise SystemExit(
            "target already has %d copper objects; merge once onto a clean board"
            % existing)

    by_name = {}
    for net in dst.GetNetInfo().NetsByName().values():
        by_name[net.GetNetname()] = net

    added_seg = 0
    added_via = 0
    skipped = 0
    unmatched = {}
    for t in src.GetTracks():
        name = t.GetNetname()
        if name in skip:
            skipped += 1
            continue
        net = by_name.get(name)
        if net is None:
            unmatched[name] = unmatched.get(name, 0) + 1
            continue
        if t.GetClass() == "PCB_VIA":
            v = pcbnew.PCB_VIA(dst)
            v.SetPosition(t.GetPosition())
            # NEVER call GetWidth() with no layer argument on this pcbnew build:
            # it trips a MODAL assert (pcb_track.cpp(381)) and the process hangs
            # silently at ~90 MB instead of raising. Pass the layer explicitly.
            src_ls = list(t.GetLayerSet().Seq())
            v.SetWidth(t.GetWidth(src_ls[0]))
            v.SetDrill(t.GetDrillValue())
            v.SetViaType(t.GetViaType())
            v.SetLayerPair(src_ls[0], src_ls[-1])
            v.SetNet(net)
            dst.Add(v)
            added_via += 1
        else:
            s = pcbnew.PCB_TRACK(dst)
            s.SetStart(t.GetStart())
            s.SetEnd(t.GetEnd())
            s.SetWidth(t.GetWidth())
            s.SetLayer(t.GetLayer())
            s.SetNet(net)
            dst.Add(s)
            added_seg += 1

    pcbnew.SaveBoard(out_path, dst)

    # re-read: the numbers must describe the saved file, not memory
    chk = pcbnew.LoadBoard(out_path)
    tracks = list(chk.GetTracks())
    kinds = {"seg": 0, "via": 0}
    for t in tracks:
        kinds["via" if t.GetClass() == "PCB_VIA" else "seg"] += 1
    pads = sum(len(list(fp.Pads())) for fp in chk.GetFootprints())
    print("source: %d tracks (%d seg + %d via)"
          % (len(list(src.GetTracks())), added_seg, added_via))
    print("added to target: %d segments, %d vias" % (added_seg, added_via))
    if skipped:
        print("skipped %d copper objects on nets %s (pour/stitch restores them)"
              % (skipped, ", ".join(sorted(skip))))
    print("unmatched nets: %s"
          % (", ".join("%s x%d" % (k, v) for k, v in sorted(unmatched.items()))
             or "none"))
    print("target now: %d footprints, %d pads, %d nets, %d copper objects "
          "(%d seg + %d via)"
          % (len(list(chk.GetFootprints())), pads,
             len(chk.GetNetInfo().NetsByName()), len(tracks),
             kinds["seg"], kinds["via"]))
    # 1734 is every pad rectangle including the unnumbered thermal-via pads the
    # vendor QFN footprints carry; 1451 is the NETTED pad count. Compare against
    # the total, because the merge must not change pad geometry at all.
    if pads != 1734:
        print("WARNING: pad count %d differs from the 1734 in the design" % pads)


if __name__ == "__main__":
    main(sys.argv)
