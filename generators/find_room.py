"""Find a legal home for a part that no longer fits, and say exactly what blocks it.

WHY THIS EXISTS
---------------
`add_missing_parts.py` refuses a part when no courtyard-free, copper-free position
exists, and its refusal message ("no free space ... down to 0.1 mm") is true but
useless: it does not say WHICH existing parts took the room.  The IMU (U1501,
3.05 x 2.55 mm) was refused while its magnetometer (U1502, 1.61 mm square) was
placed, so the user's m11568 requirement could not be met by running the adder
harder -- something already on the board had to move.

This tool answers three questions in one pass, all by measurement on the real
board rather than by a model of it:

  1. what is the largest free axis-aligned rectangle on each face right now
     (a part needs ONE contiguous hole, not scattered free millimetres);
  2. for the part we want, which position needs the FEWEST existing courtyards
     moved out of the way, and which courtyards are they;
  3. whether that position is also copper-free (a courtyard hole can still have
     a trace running through it -- that is exactly how TP806/TP807 were refused).

USAGE
-----
    python -X utf8 generators/find_room.py "lsm6dso:LGA-14L_L3.0-W2.5-P0.50-TL"
    python -X utf8 generators/find_room.py "bmm150:WLCSP-12_L1.6-W1.6_BMM150" --top 12

The footprint id is resolved through the same `resolve_fp` the adder uses, so a
part that fails here fails for the same reason there.
"""
from __future__ import print_function

import argparse
import importlib.util
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, os.pardir, "kicad", "small-board", "small-board.kicad_pcb")


def load_adder():
    """Import add_missing_parts as a module so there is ONE placement model.

    A second copy of the geometry test is how this project twice shipped a
    point-sampled clearance bug; the adder's court_ok/pads_ok_at are the tested
    ones, so this tool calls them instead of re-deriving them.
    """
    spec = importlib.util.spec_from_file_location(
        "amp", os.path.join(HERE, "add_missing_parts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def footprint_rect(mod, footprint_id, rot):
    d, name = mod.resolve_fp(footprint_id)
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise SystemExit("could not load %s from %s" % (name, d))
    fp.SetOrientationDegrees(rot)
    r = mod.court_rect(fp)
    offs = mod.pad_offsets(fp)
    return (r[2] - r[0], r[3] - r[1]), offs


def largest_rect(free, side, cell, board):
    """Largest all-free axis-aligned rectangle, by the maximal-rectangle sweep.

    `free(side, x0, y0, x1, y1)` is the adder's own court_ok; asking it per cell
    keeps this consistent with the placer instead of trusting a second raster.
    """
    n = int(board / cell)
    ok = bytearray(n * n)
    for j in range(n):
        for i in range(n):
            if free(side, i * cell, j * cell, (i + 1) * cell, (j + 1) * cell, 0.0):
                ok[j * n + i] = 1
    best = (0, 0, 0, 0, 0)
    height = [0] * n
    for j in range(n):
        for i in range(n):
            height[i] = height[i] + 1 if ok[j * n + i] else 0
        stack = []
        for i in range(n + 1):
            h = height[i] if i < n else 0
            start = i
            while stack and stack[-1][1] >= h:
                s, hh = stack.pop()
                area = hh * (i - s)
                if area > best[0]:
                    best = (area, s, j - hh + 1, i - s, hh)
                start = s
            stack.append((start, h))
    area, i0, j0, w, h = best
    return (area * cell * cell, i0 * cell, j0 * cell, w * cell, h * cell)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("footprint_id")
    ap.add_argument("--top", type=int, default=8,
                    help="how many candidate positions to report")
    ap.add_argument("--step", type=float, default=0.25)
    args = ap.parse_args()

    mod = load_adder()
    board = pcbnew.LoadBoard(BOARD)
    obs = mod.Obstacles()
    obs.build(board)
    B = obs.BOARD

    print("board %.2f mm, %d footprints" % (B, len(board.GetFootprints())))

    def free(side, x0, y0, x1, y1, gap):
        return bool(obs.court_ok(side, (x0, y0, x1, y1), gap))

    for side in ("F", "B"):
        area, x, y, w, h = largest_rect(free, side, 0.25, B - 2 * mod.EDGE_ALLOW)
        print("%s largest free rectangle: %.2f x %.2f mm at (%.2f, %.2f) = %.1f mm2"
              % (side, w, h, x, y, area))

    # Courtyards, so we can name what stands in the way.
    # `court_rect` returns ABSOLUTE board coordinates: KiCad's graphical-item
    # bounding boxes are already in board space, so adding the footprint
    # position to them double-counts it. A first version of this tool did
    # exactly that and reported a free 3 x 2.5 mm hole in the middle of the
    # SoC's courtyard field; the raster said blocked and the raster was right.
    #
    # BLOCKERS ARE SIDE-SPECIFIC. A front courtyard does not obstruct a part on
    # the back; reporting both faces against one list made every candidate look
    # equally blocked and hid that the ribbon header might fit directly opposite
    # the DSI and CSI connectors.
    courts = []
    for fp in board.GetFootprints():
        a, b, c, d = mod.court_rect(fp)
        courts.append(("B" if fp.IsFlipped() else "F",
                       fp.GetReference(), a, b, c, d))

    def blockers(side, rect):
        x0, y0, x1, y1 = rect
        out = []
        for s, ref, a, b, c, d in courts:
            if s != side:
                continue
            if a < x1 and c > x0 and b < y1 and d > y0:
                out.append(ref)
        return out

    for rot in (0, 90):
        (w, h), offs = footprint_rect(mod, args.footprint_id, rot)
        print("\n--- footprint at %d deg: %.2f x %.2f mm ---" % (rot, w, h))
        cands = []
        y = mod.EDGE_ALLOW
        while y + h <= B - mod.EDGE_ALLOW + 1e-6:
            x = mod.EDGE_ALLOW
            while x + w <= B - mod.EDGE_ALLOW + 1e-6:
                rect = (x, y, x + w, y + h)
                for side in ("F", "B"):
                    blk = blockers(side, rect)
                    if len(blk) <= 2:
                        copper = mod.pads_ok_at(obs, side, offs, x, y, set(),
                                               mod.COPPER_GAP, mod.EDGE_ALLOW, None)
                        cands.append((len(blk), 0 if copper else 1, side,
                                      round(x, 2), round(y, 2), blk))
                x += args.step
            y += args.step
        if not cands:
            print("  no position with <=2 courtyard blockers anywhere")
            continue
        cands.sort(key=lambda c: (c[0], c[1]))
        for blk, copper_bad, side, x, y, names in cands[:args.top]:
            print("  %s (%6.2f,%6.2f)  blockers %d %s  copper-free %s"
                  % (side, x, y, blk, names if names else "", not copper_bad))
        if cands[0][0] == 0 and not cands[0][1]:
            print("  -> a zero-blocker copper-free position exists; the adder "
                  "should have placed it, so check its rotation loop")


if __name__ == "__main__":
    main()
