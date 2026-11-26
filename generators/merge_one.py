"""Merge ONE routed region into the running board, and save before filling.

WHY THIS EXISTS
---------------
`merge_regions.py` merges all ten regions and then calls `ZONE_FILLER` in the same
process. On this board that fill dies with STATUS_ACCESS_VIOLATION once the board
carries ~800 segments plus ~400 vias, i.e. AFTER every add has succeeded but
BEFORE `Save`. The measured consequence: the chained routing loop reported
`adding 91 segments, 36 vias` three times and the running board's MD5 never moved
off its base (`28EF19C8B90AEAA765F6ECB8E6B496F4` for base, chain and the check
copy) -- three regions' worth of copper silently discarded, and the DRC that
followed was measuring the base board.

So the order here is: add -> Save -> (the caller fills in a separate process).
One region per invocation, because `board.Remove()` and repeated heavy adds both
corrupt this pcbnew build's SWIG wrapper.

WHAT IS SKIPPED, and the reasoning is `merge_regions.py`'s (kept there):
  * GND -- poured on four layers, a segment adds nothing and creates a short path
  * GFENCE_* / XFENCE_* -- per-pad and per-prior-region fences, exist only inside
    the region file; the real net already owns that copper on the target
  * any net the target board does not have

Usage:
    python -X utf8 generators/merge_one.py <region> [--dry]
Env:
    MERGE_TARGET=<board to merge onto> (default: the project board)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew
import merge_regions as MR


def main(argv):
    if not argv:
        print("usage: merge_one.py <region> [--dry]")
        return 2
    region = argv[0]
    dry = "--dry" in argv

    src_path = os.path.join(MR.DIR, region + "_routed.kicad_pcb")
    if not os.path.exists(src_path):
        print("%s: no routed file at %s" % (region, src_path))
        return 1

    target = pcbnew.LoadBoard(MR.BOARD)
    have = set()
    for fp in target.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                have.add(p.GetNetname())

    segs, vias, unknown = MR.collect(src_path, have)

    # One via per position: a second drill in one spot is a fab defect, and the
    # router emits co-located duplicates (measured on gpio: (9.42, 16.57) carried
    # VDDA_0V9 twice at 0.20/0.10 and 0.35/0.15).
    via_at, dup = {}, 0
    for v in vias:
        key = (round(v["x"] / 1000.0), round(v["y"] / 1000.0),
               v["net"], v["top"], v["bot"])
        if key in via_at:
            dup += 1
            if v["w"] <= via_at[key]["w"]:
                continue
        via_at[key] = v

    before = len(list(target.GetTracks()))
    print("%-8s %4d segments, %4d vias (%d co-located dropped)%s"
          % (region, len(segs), len(via_at), dup,
             ("  refused %d unknown nets" % len(unknown)) if unknown else ""))
    print("target %s: %d copper objects before"
          % (os.path.basename(MR.BOARD), before))
    if dry:
        print("dry run")
        return 0

    for s in segs:
        t = pcbnew.PCB_TRACK(target)
        t.SetStart(pcbnew.VECTOR2I(s["ax"], s["ay"]))
        t.SetEnd(pcbnew.VECTOR2I(s["bx"], s["by"]))
        t.SetWidth(s["w"])
        t.SetLayer(s["layer"])
        t.SetNet(target.FindNet(s["net"]))
        target.Add(t)
    for v in via_at.values():
        nv = pcbnew.PCB_VIA(target)
        nv.SetPosition(pcbnew.VECTOR2I(v["x"], v["y"]))
        nv.SetViaType(v["type"])
        nv.SetWidth(v["w"])
        nv.SetDrill(v["drill"])
        nv.SetLayerPair(v["top"], v["bot"])
        nv.SetNet(target.FindNet(v["net"]))
        target.Add(nv)

    # SAVE, DO NOT FILL. The fill is the step that crashes; a separate process
    # (`fill_zones.py`) does it, and the copper is durable either way.
    target.Save(MR.BOARD)
    print("saved %s (%d + %d = %d); zones NOT filled -- run fill_zones.py next"
          % (os.path.basename(MR.BOARD), before, len(segs) + len(via_at),
             before + len(segs) + len(via_at)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))