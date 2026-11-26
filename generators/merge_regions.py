"""Merge every routed region's copper back onto the real board.

WHY THIS IS EXACT. A net belongs to exactly one region, so two regions never both
lay copper on the same net and there is nothing to arbitrate -- the merge is
"copy every track whose net this region owns", keyed by net NAME (net ids are
per-file and meaningless across files, a defect already fixed in merge_tracks.py).

WHAT IS SKIPPED, and why each skip is deliberate:
  * footprints: a region file contains U1 because the nets it owns reach the SoC.
    Only copper is ever copied; the target board already has the real placement.
  * GND: poured on four layers and tied by stitching vias, so a routed GND
    segment adds nothing and creates a way to short (measured: 75 GND segments
    survived a previous merge and 4 were shorting no-net pads).
  * any net the target board does not have: a region file that still carries a
    stale net name would otherwise create a net out of nothing.

TWO ARTEFACTS OF THE ROUTER, both measured and both handled here:

 1. CO-LOCATED DUPLICATE VIAS. On gpio_routed.kicad_pcb, position (9.42, 16.57)
    carries VDDA_0V9 twice -- 0.20/0.10 and 0.35/0.15, both F.Cu-In6.Cu. A second
    drill in one spot is a fab defect, so exactly one survives per position.
 2. IT DOES NOT SEE THE OLD COPPER. The router routed a board that still held the
    previous merge's tracks in some regions, so it drew tracks across them:
    `tracks_crossing` went 0 -> 102 on the merged result. This script cannot fix
    that; it is why the merge is followed by prune_shorts.py and a DRC, and why
    the numbers are reported rather than assumed good.

PCB_VIA::GetWidth() NEEDS a layer argument on this pcbnew build. Without one it
trips a MODAL assert (pcb_track.cpp(381)) and the process HANGS at ~90 MB instead
of raising. Third occurrence on this project.

Usage: python -X utf8 generators\\merge_regions.py [--dry] [--force]
Env:   MERGE_TARGET=<path>  to merge onto a copy instead of the real board
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
BOARD = os.environ.get("MERGE_TARGET") or os.path.join(
    ROOT, "kicad", "small-board", "small-board.kicad_pcb")
DIR = os.path.join(ROOT, "work", "regions")
REGIONS = ["storage", "gpio", "audio", "camera", "display",
           "halow", "wifi", "pmic", "powerin", "ddr"]
SKIP_NETS = ("GND",)


def collect(path, have):
    """Read one region file and return plain-data copper plus skip counts.

    Plain tuples, not pcbnew objects: a VECTOR2I belongs to the board that made
    it, and loading the next region invalidates it.
    """
    src = pcbnew.LoadBoard(path)
    segs, vias, unknown = [], [], set()
    for t in src.GetTracks():
        name = t.GetNetname()
        # GFENCE_* is the per-pad ground fence that `split_regions.py` puts on
        # every GND pad so the router can see ground as an obstacle without being
        # asked to route it. XFENCE_* is the same trick applied to EARLIER
        # REGIONS' copper: a region cut from an accumulating board carries the
        # copper already laid, re-homed onto single-endpoint nets so it blocks
        # without generating tasks. Both exist only inside a region file; neither
        # may be merged, because the real net already owns that copper on the
        # target board. Counting them as "unknown" made a successful merge look
        # like 82 refusals.
        if (not name or name in SKIP_NETS
                or name.startswith("GFENCE") or name.startswith("XFENCE")):
            continue
        if name not in have:
            unknown.add(name)
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            p = t.GetPosition()
            vias.append({"x": p.x, "y": p.y, "top": ls[0], "bot": ls[-1],
                         "w": t.GetWidth(ls[0]), "drill": t.GetDrillValue(),
                         "type": t.GetViaType(), "net": name})
        else:
            a, b = t.GetStart(), t.GetEnd()
            segs.append({"ax": a.x, "ay": a.y, "bx": b.x, "by": b.y,
                         "w": t.GetWidth(), "layer": t.GetLayer(), "net": name})
    return segs, vias, unknown


def main(argv):
    dry = "--dry" in argv
    target = pcbnew.LoadBoard(BOARD)

    have = set()
    for fp in target.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                have.add(p.GetNetname())

    existing = len(list(target.GetTracks()))
    if existing and "--force" not in argv:
        print("target already has %d copper objects -- pass --force to add more"
              % existing)
        return 1

    all_segs, via_at, dup_via = [], {}, 0
    for r in REGIONS:
        path = os.path.join(DIR, r + "_routed.kicad_pcb")
        if not os.path.exists(path):
            print("%-9s no routed file" % r)
            continue
        segs, vias, unknown = collect(path, have)
        kept = 0
        for v in vias:
            key = (round(v["x"] / 1000.0), round(v["y"] / 1000.0),
                   v["net"], v["top"], v["bot"])
            if key in via_at:
                dup_via += 1
                if v["w"] <= via_at[key]["w"]:
                    continue          # a bigger via already owns this hole
            via_at[key] = v
            kept += 1
        all_segs.extend(segs)
        print("%-9s %4d segments %4d vias%s"
              % (r, len(segs), kept,
                 ("  refused %d unknown nets" % len(unknown)) if unknown else ""))

    print("-" * 52)
    print("%s %d segments, %d vias (%d co-located duplicates dropped)"
          % ("would add" if dry else "adding", len(all_segs), len(via_at), dup_via))
    if dry:
        return 0

    for s in all_segs:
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

    pcbnew.ZONE_FILLER(target).Fill(target.Zones())
    target.Save(BOARD)
    after = pcbnew.LoadBoard(BOARD)
    n = len(list(after.GetTracks()))
    print("saved %s: %d copper objects (%d segments)"
          % (os.path.basename(BOARD), n,
             sum(1 for t in after.GetTracks() if t.Type() != pcbnew.PCB_VIA_T)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))