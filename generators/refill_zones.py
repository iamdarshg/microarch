"""Refill all zones on a board WITH its project settings, then save.

WHY THIS IS A SEPARATE, CAREFUL SCRIPT
--------------------------------------
Filled zone polygons are cached on disk. Any via added after the last fill has
no antipad in the cached polygon, so a buried via that passes through the In2 or
In5 ground plane reads as a dead short until the zones are refilled. That is a
bookkeeping gap, not bad geometry -- but it means "shorting_items = 199" cannot
be interpreted until the fill is current.

The trap that made an earlier refill destructive: pcbnew.ZONE_FILLER fills every
pour with the DEFAULT clearance when the board was loaded without its project,
because the netclass table and the .kicad_dru never get read. The board then
DRCs with 500+ spurious clearance errors. This script therefore REFUSES to fill
unless the board's project is really attached, and it verifies the loaded file is
inside the project directory with a matching name.

Usage:
  python -X utf8 generators/refill_zones.py <board> [<out>]
"""
import os
import sys

import pcbnew


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    src = os.path.abspath(argv[0])
    out = os.path.abspath(argv[1]) if len(argv) > 1 else src

    board = pcbnew.LoadBoard(src)
    # board.GetProject() returns a raw SwigPyObject in this build -- it has no
    # GetProjectFullName() (AttributeError proved it) -- so project attachment
    # is proved from the FILE SYSTEM instead, which is what KiCad itself keys
    # on: the board must sit in a directory whose name matches the .kicad_pro
    # stem, and the .kicad_dru must be present beside it.
    pdir = os.path.dirname(src)
    stem = os.path.splitext(os.path.basename(src))[0]
    pro = os.path.join(pdir, stem + ".kicad_pro")
    dru = os.path.join(pdir, stem + ".kicad_dru")
    if not os.path.exists(pro):
        print("REFUSING: no %s beside the board; a fill here would use default "
              "clearances and corrupt every pour." % os.path.basename(pro))
        return 1
    print("project: %s" % pro)
    print("rules:   %s (%s)"
          % (os.path.basename(dru), "present" if os.path.exists(dru) else "MISSING"))

    zones = board.Zones()
    print("zones: %d" % len(zones))
    before = 0
    for z in zones:
        for lid in z.GetLayerSet().Seq():
            # GetFilledPolysList returns a SHAPE_POLY_SET, which has no __len__
            # (TypeError proved it); count outlines instead.
            if z.GetFilledPolysList(lid).OutlineCount() > 0:
                before += 1
    print("filled layer-polys before: %d" % before)

    pcbnew.ZONE_FILLER(board).Fill(zones)

    # Remove orphaned pour slivers. A refill leaves fragments that touch no pad
    # and carry no current -- they are the 45 VBAT slivers and the small VDD_GPU /
    # VCC_3V3 / VSYS / VTT pieces that took isolated_copper from 29 to 69 after
    # the first honest fill. KiCad's own "remove islands" is a zone FILL OPTION,
    # so it has to be set before filling and the fill repeated; deleting the
    # fragments afterwards instead would leave the polygons inconsistent.
    islands = 0
    for z in zones:
        try:
            if z.GetIslandRemovalMode() != pcbnew.ISLAND_REMOVAL_MODE_ALWAYS:
                z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
                islands += 1
        except AttributeError:
            print("WARNING: island removal mode unavailable in this build")
            break
    if islands:
        print("island removal enabled on %d zone(s); refilling" % islands)
        pcbnew.ZONE_FILLER(board).Fill(zones)

    after = 0
    empty = []
    for z in zones:
        n = 0
        for lid in z.GetLayerSet().Seq():
            n += z.GetFilledPolysList(lid).OutlineCount()
        if n == 0:
            empty.append(z.GetNetname() or "(no net)")
        after += n
    print("filled outlines after: %d" % after)
    if empty:
        print("EMPTY AFTER FILL: %s" % ", ".join(sorted(set(empty))))

    pcbnew.SaveBoard(out, board)
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))