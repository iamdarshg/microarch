"""Move only the small parts that now collide with the fixed big parts.

WHY THIS PASS EXISTS

`apply_bigfloor.py` moved twelve parts and left 310 where they were, because the
user asked for the big parts first and will place the rest by hand. Moving a
13 x 13 mm module onto the SoC therefore left a decoupling cap underneath it:
DRC on the result read 199 courtyard overlaps and 199 shorted items, 194 of the
195 distinct overlap pairs involving a planned part.

Two things are deliberately NOT done here:

  1. The big parts are never moved. Their positions are the plan.
  2. The small parts are not re-packed tightly. They go to the nearest legal
     spot, so each one stays as close to the pin it serves as the board allows
     -- which is the whole reason a decoupling cap exists. A tight pack would
     trade electrical sanity for a tidier picture.

A part with no legal spot inside the outline is parked in the tray beside the
board and named in the report, the same hand-off the user asked for (m17746).
"""

import io
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLAN = os.path.join(ROOT, "work", "bigfloor.json")

BOARD = 42.1
EDGE = 0.5
GAP = 0.15          # clearance between two courtyards on the same side
STEP = 0.25         # search step, mm


def court(fp):
    """Courtyard box in board coordinates, or the pad box plus a ring."""
    xs, ys = [], []
    lid = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    for g in fp.GraphicalItems():
        if g.GetLayer() == lid:
            bb = g.GetBoundingBox()
            xs += [bb.GetX(), bb.GetRight()]
            ys += [bb.GetY(), bb.GetBottom()]
    if not xs:
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            xs += [bb.GetX(), bb.GetRight()]
            ys += [bb.GetY(), bb.GetBottom()]
        pad = 250000
        return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
    return (min(xs), min(ys), max(xs), max(ys))


def overlap(a, b, gap=GAP):
    g = int(gap * 1e6)
    return not (a[2] + g <= b[0] or b[2] + g <= a[0] or
                a[3] + g <= b[1] or b[3] + g <= a[1])


def main():
    src = os.path.join(ROOT, "work", "floor8.kicad_pcb")
    dst = os.path.join(ROOT, "work", "floor9.kicad_pcb")
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]
    if "--dst" in sys.argv:
        dst = sys.argv[sys.argv.index("--dst") + 1]
    keep = set(json.load(io.open(PLAN, encoding="utf-8"))["plan"])

    board = pcbnew.LoadBoard(src)
    fps = list(board.GetFootprints())
    box = {f.GetReference(): court(f) for f in fps}
    side = {f.GetReference(): bool(f.IsFlipped()) for f in fps}
    # Spatial hash, 2 mm cells, so the search is not 322 x 322 per attempt.
    CELL = 2.0e6
    grid = {}

    def insert(ref, b):
        for cx in range(int(b[0] // CELL), int(b[2] // CELL) + 1):
            for cy in range(int(b[1] // CELL), int(b[3] // CELL) + 1):
                grid.setdefault((cx, cy), set()).add(ref)

    def build_grid():
        grid.clear()
        for r, b in box.items():
            insert(r, b)

    def hits(ref, b, s):
        seen = set()
        for cx in range(int(b[0] // CELL), int(b[2] // CELL) + 1):
            for cy in range(int(b[1] // CELL), int(b[3] // CELL) + 1):
                seen |= grid.get((cx, cy), set())
        seen.discard(ref)
        return [o for o in seen if side[o] == s and overlap(b, box[o])]

    build_grid()
    movers = [r for r in box if r not in keep and hits(r, box[r], side[r])]
    movers.sort(key=lambda r: ((box[r][2] - box[r][0]) * (box[r][3] - box[r][1])),
                reverse=True)
    print("colliding small parts: %d of %d" % (len(movers), len(box) - len(keep)))

    by = {f.GetReference(): f for f in fps}
    tray_x = 50.0
    parked, moved = [], 0
    lo = int(EDGE * 1e6)
    hi = int((BOARD - EDGE) * 1e6)
    for ref in movers:
        fp = by[ref]
        b0 = box[ref]
        w, h = b0[2] - b0[0], b0[3] - b0[1]
        cx0 = (b0[0] + b0[2]) // 2
        cy0 = (b0[1] + b0[3]) // 2
        found = None
        # A ring-and-rays search is wrong here: rings reached only 10 mm and
        # each ring probed 8 directions, so a 1.9 mm cap whose own neighbourhood
        # was full was declared homeless on a board with 900 mm2 free. Sweep the
        # whole outline in a spiral from the part's own position instead, which
        # also keeps each cap as close to its pin as the board allows.
        step = int(0.25e6)
        best = None
        for y in range(lo, hi - h, step):
            for x in range(lo, hi - w, step):
                nb = (x, y, x + w, y + h)
                d2 = (x + w // 2 - cx0) ** 2 + (y + h // 2 - cy0) ** 2
                if best is not None and d2 >= best[0]:
                    continue
                if hits(ref, nb, side[ref]):
                    continue
                best = (d2, nb, (x + w // 2, y + h // 2))
                # Anything on the first ring of legal spots wins: closer is
                # better for a decoupling cap and costs the loop nothing.
                if d2 < (2 * step) ** 2:
                    break
            if best is not None and best[0] < (2 * step) ** 2:
                break
        if best is not None:
            found = (best[2], best[1])
        if found is None:
            # No legal spot: park it beside the board, keeping its row.
            fp.SetPosition(pcbnew.VECTOR2I(int(tray_x * 1e6),
                                           fp.GetPosition().y))
            tray_x += (w / 1e6) + 2.0
            parked.append(ref)
            continue
        for r2 in grid.values():
            r2.discard(ref)
        fp.SetPosition(pcbnew.VECTOR2I(int(found[0][0]), int(found[0][1])))
        box[ref] = found[1]
        insert(ref, found[1])
        moved += 1

    board.Save(dst)
    left = [r for r in box if r not in keep and hits(r, box[r], side[r])]
    print("moved: %d   parked in the tray: %d   still colliding: %d"
          % (moved, len(parked), len(left)))
    if parked:
        print("parked: %s" % " ".join(sorted(parked)))
    if left:
        print("still colliding: %s" % " ".join(sorted(left)[:20]))
    print("wrote %s" % dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())