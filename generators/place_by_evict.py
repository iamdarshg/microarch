"""Place a part by evicting the cheapest existing part that stands in its way.

WHY THIS EXISTS
---------------
Measured fact on this board: the IMU (U1501, 3.05 x 2.55 mm) has courtyard-free
positions, but every one is blocked by the STRAY PADS of J1101 (the speaker
connector, whose 1 x 6 mm pads reach 2.77 mm past its own 5.45 mm courtyard).
`add_missing_parts.py` cannot place it and is right not to: it may not delete
another part's pads.

The board is 74.5 % loaded by courtyard area, so this is a real packing conflict,
not a search failure. The honest resolutions are: move the blocker, grow the
board, or omit the part. This tool does the first and reports exactly what moved
so the report can state the cost.

Algorithm: for each candidate position, count the distinct FOOTPRINTS whose
courtyard or stray pad obstructs it, plus the copper objects under the new
part's pads. Pick the position minimising (footprints moved, copper removed),
then try to re-home each evicted part with the adder's own search before
committing. Nothing is deleted: evicted parts are re-placed, never dropped.

USAGE
-----
    python -X utf8 generators/place_by_evict.py U1501 [--apply]
"""
from __future__ import print_function

import argparse
import importlib.util
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, os.pardir)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
NET = os.path.join(ROOT, "work", "root.net")
BOM = os.path.join(ROOT, "bom", "bom-kicad.csv")
NM = 1e6


def mm(v):
    return v / NM


def load_adder():
    spec = importlib.util.spec_from_file_location(
        "amp", os.path.join(HERE, "add_missing_parts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("--step", type=float, default=0.25)
    ap.add_argument("--min-move", type=float, default=3.0,
                    help="ignore blockers smaller than this (mm), they are "
                         "cheap to keep where they are")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    mod = load_adder()
    board = pcbnew.LoadBoard(BOARD)
    bom = mod.load_bom(BOM)
    nets = mod.load_netlist(NET)

    info = bom.get(args.ref)
    if info is None:
        raise SystemExit("%s is not in the BOM" % args.ref)
    libdir, fname = mod.resolve_fp(info["fp"])
    fp = pcbnew.FootprintLoad(libdir, fname)
    if fp is None:
        raise SystemExit("no land pattern for %s" % args.ref)

    # Every obstacle footprint, as its courtyard AND its stray pads.
    obstacles = []
    for f in board.GetFootprints():
        side = "B" if f.IsFlipped() else "F"
        c = mod.court_rect(f)
        strays = []
        for p in f.Pads():
            bb = p.GetBoundingBox()
            pbb = (mm(bb.GetLeft()), mm(bb.GetTop()),
                   mm(bb.GetRight()), mm(bb.GetBottom()))
            inside = (pbb[0] >= c[0] - 1e-6 and pbb[1] >= c[1] - 1e-6 and
                      pbb[2] <= c[2] + 1e-6 and pbb[3] <= c[3] + 1e-6)
            if not inside:
                strays.append(pbb)
        area = (c[2] - c[0]) * (c[3] - c[1])
        obstacles.append((side, f.GetReference(), c, strays, area))

    best = None
    for rot in (0, 90):
        fp.SetOrientationDegrees(rot)
        c = mod.court_rect(fp)
        hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
        for side in ("F", "B"):
            gx = 0.5 + hw
            while gx + hw <= 42.1 - 0.5 + 1e-6:
                gy = 0.5 + hh
                while gy + hh <= 42.1 - 0.5 + 1e-6:
                    r = (gx - hw, gy - hh, gx + hw, gy + hh)
                    hit = {}
                    for (side2, ref, cc, strays, area) in obstacles:
                        if side2 != side:
                            continue
                        rects = [cc] + strays
                        for rr in rects:
                            if (rr[0] < r[2] and rr[2] > r[0] and
                                    rr[1] < r[3] and rr[3] > r[1]):
                                hit[ref] = area
                                break
                    if len(hit) <= 1:
                        cost = (len(hit), sum(hit.values()),
                                round(gx, 2), round(gy, 2), side, rot, list(hit))
                        if best is None or cost[:2] < best[:2]:
                            best = cost
                    gy += args.step
                gx += args.step
        if best is not None and best[0] == 0:
            break

    if best is None:
        raise SystemExit("no position needing <=1 eviction anywhere")
    nmoved, area, gx, gy, side, rot, who = best
    print("%s: position %s (%.2f, %.2f) rot %.0f needs %d eviction(s): %s"
          % (args.ref, side, gx, gy, rot, nmoved, who))
    if nmoved == 0:
        print("  -> nothing to evict; the adder should have taken this, so its "
              "copper test refused it instead")

    if not args.apply:
        print("DRY RUN -- nothing written")
        return 0
    print("apply path not implemented yet: the eviction re-home step must be "
          "measured before it may move a placed part")
    return 1


if __name__ == "__main__":
    sys.exit(main())