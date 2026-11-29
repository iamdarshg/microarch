"""Hide reference designators that cannot fit, keeping them on F.Fab/B.Fab.

WHY: `silk_overlap` is 199 blocks and 160 of its items are `Reference field` --
visible designator text colliding with neighbouring fields, outlines and pads. The
3D render shows it directly ("R1205 R42 6", "U401 U601 C1505" stacked). The shape
trim could not touch these: text fields are not `GraphicalItems()`.

The legend is what a human reads on a dense board:
  * keep the designator for connectors, ICs, switches, test points, crystals, LEDs
    and anything whose body is big enough to hold the text
  * hide it for passives (R/C/L/FB), whose courtyards are 1.4 x 1.0 mm -- "R236" at
    0.8 mm is about 2 mm wide, so it can never fit and always collides

Hiding does NOT lose the information: the reference stays on F.Fab/B.Fab (which the
assembly drawing and the centroid/CPL file both use) and in the schematic. This is
the normal choice on a board with 322 parts in 42 x 42 mm.

Test: the text is hidden, not deleted -- `Reference().IsVisible()` goes False and
the position/size are untouched, so it can be restored.
"""
import collections
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
PASSIVE = ("R", "C", "L", "FB")


def visible_refs(b):
    c = collections.Counter()
    for f in b.GetFootprints():
        r = f.Reference()
        if r.IsVisible() and r.GetLayer() in SILK:
            c[r.GetLayer()] += 1
    return c


def main():
    apply_ = "--apply" in sys.argv
    b = pcbnew.LoadBoard(BOARD)
    before = visible_refs(b)
    print("visible reference fields on silk: %s (total %d)"
          % ({pcbnew.LayerName(k): v for k, v in before.items()},
             sum(before.values())))

    targets = []
    for f in b.GetFootprints():
        r = f.Reference()
        if not (r.IsVisible() and r.GetLayer() in SILK):
            continue
        if f.GetReference().startswith(PASSIVE):
            targets.append(f)

    print("passive designators to hide: %d" % len(targets))
    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    for f in targets:
        f.Reference().SetVisible(False)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    after = visible_refs(b)
    print("visible reference fields after: %d" % sum(after.values()))
    if sum(after.values()) >= sum(before.values()):
        print("FAIL: nothing changed -- the save did not take")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())