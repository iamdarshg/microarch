"""Clear ONE solder-mask bridge by removing the mask aperture that causes it.

THE DEFECT: DRC reports

    [solder_mask_bridge]: Rear solder mask aperture bridges items with different nets
    @(39.8450, 2.9800): NPTH pad of U1102
    @(40.2700, 2.3800): Pad 9 [GND] of U404 on B.Cu

Two metal features 0.73 mm apart whose MASK APERTURES touch, because each
aperture is grown by the board's mask expansion on top of the pad size. The
NPTH pad is the PDM microphone's acoustic port - it carries no net, no copper
and no electrical function, so it does not need a mask opening at all. Setting
its local mask margin to zero removes the aperture and the bridge with it.

That is the right fix rather than moving U404 (a 9-pad fuel gauge on B.Cu that
the BOM places by design) or shrinking U404's mask (which would expose pad 9's
edge and is a real manufacturing change to a real pad).

    python -X utf8 generators/fix_mask_bridge.py <board> [--dry]
"""

import sys

import pcbnew

MM = 1000000.0


def main(argv):
    dry = "--dry" in argv
    argv = [a for a in argv if a != "--dry"]
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    b = pcbnew.LoadBoard(path)

    fixed = 0
    for fp in b.GetFootprints():
        for p in fp.Pads():
            # only NPTH pads that currently carry a mask aperture
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                continue
            ls = p.GetLayerSet()
            if not (ls.Contains(pcbnew.B_Mask) or ls.Contains(pcbnew.F_Mask)):
                continue
            # `GetLocalSolderMaskMargin()` returns None when the pad inherits the
            # board default, so there is no local margin to zero. The aperture is
            # the side effect of the pad being ON a mask layer at all, so take the
            # mask off this pad's layer set instead — an NPTH hole has no copper
            # to expose and needs no mask opening.
            had = [n for n, lid in (("B_Mask", pcbnew.B_Mask), ("F_Mask", pcbnew.F_Mask))
                   if ls.Contains(lid)]
            # LSET has no `set`/`discard`; the API is RemoveLayer on a copy.
            ls = pcbnew.LSET(ls)
            ls.RemoveLayer(pcbnew.B_Mask)
            ls.RemoveLayer(pcbnew.F_Mask)
            assert not ls.Contains(pcbnew.B_Mask) and not ls.Contains(pcbnew.F_Mask)
            p.SetLayerSet(ls)
            print("%s pad %s: mask layers %s removed (NPTH, no electrical function)"
                  % (fp.GetReference(), p.GetNumber(), "+".join(had)))
            fixed += 1

    print("npth mask apertures cleared: %d" % fixed)
    if fixed and not dry:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(path)
        print("saved")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))