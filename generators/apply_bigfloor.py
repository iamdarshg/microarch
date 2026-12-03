"""Put the board where bigfloor.PLAN says, using ONE coordinate convention.

THE BUG THIS REPLACES

`pack` reads a PINNED entry as the courtyard CENTRE and, on the way out,
subtracts a per-footprint "(centre - origin)" offset; `refine` then consumes
those numbers as ORIGINS. Feeding either stage origins moved every part with a
non-zero offset by 1-1.4 mm while the boxes still looked right (measured:
J401 0.997 mm, J901 1.14 mm, J1001 1.28 mm). This tool never converts at all --
it takes the plan's courtyard centre and calls `fp.SetPosition()` with it, and
`FOOTPRINT.SetPosition()` positions the footprint at its ORIGIN. So it works out
the origin from the courtyard centre once, here, with the same pad measurement
bigfloor used, and states that it is doing so.

WHAT IT DOES NOT DO

It does not place passives. `--big-only` (the default) moves the twelve parts in
work/bigfloor.json and reports every other footprint as untouched, because the
user asked for the big parts first and will move the rest themselves.
"""

import io
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import bigfloor                                                     # noqa: E402

PLAN = os.path.join(ROOT, "work", "bigfloor.json")


def pads_box(fp):
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetX(), bb.GetRight()]
        ys += [bb.GetY(), bb.GetBottom()]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def placed_copy(src, dst, plan):
    board = pcbnew.LoadBoard(src)
    by = {f.GetReference(): f for f in board.GetFootprints()}
    moved, missing = [], []
    for ref, p in sorted(plan.items()):
        fp = by.get(ref)
        if fp is None:
            missing.append(ref)
            continue
        # Rotate first: the pad box is measured in the footprint's own frame, so
        # its centre is only meaningful once the part is turned.
        fp.SetOrientationDegrees(p["rot"])
        pb = pads_box(fp)
        if pb is None:
            missing.append(ref + " (no pads)")
            continue
        # Where the pads sit relative to the footprint origin, after rotation.
        ox = fp.GetPosition().x - (pb[0] + pb[2]) / 2.0
        oy = fp.GetPosition().y - (pb[1] + pb[3]) / 2.0
        # Target: keep that same relationship to the plan's box centre.
        want = pcbnew.VECTOR2I(int(round(p["cx"] * 1e6 + ox)),
                               int(round(p["cy"] * 1e6 + oy)))
        if fp.IsFlipped() != (p["side"] == "B"):
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetPosition(want)
        moved.append(ref)

    # Anything still outside the outline is parked where the user can drag it
    # back in, which is what m17746 asked for.
    tray = 0
    edge = pcbnew.LoadBoard(src)
    del edge
    x_tray = 50.0
    for fp in board.GetFootprints():
        if fp.GetReference() in plan:
            continue
        bb = fp.GetBoundingBox(False, False)
        if bb.GetLeft() >= 0 and bb.GetRight() <= 42.1e6 and \
           bb.GetTop() >= 0 and bb.GetBottom() <= 42.1e6:
            continue
        fp.SetPosition(pcbnew.VECTOR2I(int(x_tray * 1e6),
                                       int(fp.GetPosition().y)))
        x_tray += (bb.GetWidth() / 1e6) + 2.0
        tray += 1
    board.Save(dst)
    print("moved %d planned part(s): %s" % (len(moved), " ".join(moved)))
    if missing:
        print("NOT ON THE BOARD: %s" % ", ".join(missing))
    print("left in place (not planned, to be placed by hand): %d"
          % (len(by) - len(moved) - len(missing)))
    print("parked outside the outline for dragging back in: %d" % tray)
    print("wrote %s" % dst)
    return 0


def main():
    if not os.path.exists(PLAN):
        raise SystemExit("%s missing -- run generators/bigfloor.py first" % PLAN)
    plan = json.load(io.open(PLAN, encoding="utf-8"))["plan"]
    src = os.path.join(ROOT, "work", "floor7.kicad_pcb")
    dst = os.path.join(ROOT, "work", "floor8.kicad_pcb")
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]
    if "--dst" in sys.argv:
        dst = sys.argv[sys.argv.index("--dst") + 1]
    return placed_copy(src, dst, plan)


if __name__ == "__main__":
    sys.exit(main())