"""Staged merge: add only segments, or only vias, or both, so a crash can be
localised instead of guessed at.

WHY. `merge_regions.py --force` dies with `exit=-1073741819` (Windows
STATUS_ACCESS_VIOLATION) *after* printing the full plan, i.e. during the adds.
This project has already been bitten three times by pcbnew's SWIG wrapper
corrupting after a removal, so before assuming "boards too big" the honest move is
to add one KIND at a time and see which one segfaults.

Usage:
    STAGE=seg  python merge_stage.py   # segments only
    STAGE=via  python merge_stage.py   # vias only
    STAGE=both python merge_stage.py   # everything
Env: MERGE_TARGET=<copy of the board to add onto>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew
import merge_regions as MR


def main():
    stage = os.environ.get("STAGE", "both")
    target = pcbnew.LoadBoard(MR.BOARD)
    have = set()
    for fp in target.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                have.add(p.GetNetname())

    all_segs, via_at = [], {}
    for r in MR.REGIONS:
        path = os.path.join(MR.DIR, r + "_routed.kicad_pcb")
        if not os.path.exists(path):
            continue
        segs, vias, _unused = MR.collect(path, have)
        all_segs.extend(segs)
        for v in vias:
            key = (round(v["x"] / 1000.0), round(v["y"] / 1000.0),
                   v["net"], v["top"], v["bot"])
            if key in via_at and v["w"] <= via_at[key]["w"]:
                continue
            via_at[key] = v
    print("collected %d segments, %d vias; STAGE=%s"
          % (len(all_segs), len(via_at), stage))

    if stage in ("seg", "both"):
        for i, s in enumerate(all_segs):
            t = pcbnew.PCB_TRACK(target)
            t.SetStart(pcbnew.VECTOR2I(s["ax"], s["ay"]))
            t.SetEnd(pcbnew.VECTOR2I(s["bx"], s["by"]))
            t.SetWidth(s["w"])
            t.SetLayer(s["layer"])
            t.SetNet(target.FindNet(s["net"]))
            target.Add(t)
            if i % 200 == 0:
                print("  seg %d/%d" % (i, len(all_segs)))
        print("  segments added: %d" % len(all_segs))

    if stage in ("via", "both"):
        n = 0
        for v in via_at.values():
            nv = pcbnew.PCB_VIA(target)
            nv.SetPosition(pcbnew.VECTOR2I(v["x"], v["y"]))
            nv.SetViaType(v["type"])
            nv.SetWidth(v["w"])
            nv.SetDrill(v["drill"])
            nv.SetLayerPair(v["top"], v["bot"])
            nv.SetNet(target.FindNet(v["net"]))
            target.Add(nv)
            n += 1
            if n % 200 == 0:
                print("  via %d/%d" % (n, len(via_at)))
        print("  vias added: %d" % len(via_at))

    # SAVE BEFORE FILLING. ZONE_FILLER crashes with STATUS_ACCESS_VIOLATION on
    # this board once it carries ~800 new segments plus 400 vias -- measured
    # twice, both times after every add had succeeded, so the merge itself was
    # fine and the fill destroyed the work. Saving first makes the merge durable
    # and lets a separate process attempt the fill.
    print("saving (before fill) ...")
    target.Save(MR.BOARD)
    print("saved; zones NOT filled -- run fill_zones.py next")
    return 0


if __name__ == "__main__":
    sys.exit(main())