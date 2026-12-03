"""Confirm the planned boxes against the real footprints ON the board.

Why this exists: bigfloor measures pads on a scratch board, but the packer
consumes these numbers in a different space (courtyard centre, per-side). Three
different sizes have been quoted for the same part in this project already, so
the plan's numbers are checked here against the pads of the footprints as they
actually sit in work/floor7.kicad_pcb -- same objects, same layer filter.

Reported per part: planned box, real pad box on the board, and either the pad
box fits inside the planned box (the plan reserved at least the copper) or how
much it pokes out.
"""

import io
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLAN = os.path.join(ROOT, "work", "bigfloor.json")
BOARD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "work", "floor7.kicad_pcb")


def pads_box(fp):
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetX(), bb.GetRight()]
        ys += [bb.GetY(), bb.GetBottom()]
    if not xs:
        return None
    return (min(xs) / 1e6, min(ys) / 1e6, max(xs) / 1e6, max(ys) / 1e6)


def main():
    d = json.load(io.open(PLAN, encoding="utf-8"))
    b = pcbnew.LoadBoard(BOARD)
    by = {f.GetReference(): f for f in b.GetFootprints()}
    print("board: %s   footprints %d" % (os.path.basename(BOARD), len(by)))
    print("%-6s %-2s %-30s %-30s %s"
          % ("ref", "sd", "planned box (x0,y0,x1,y1)", "real pad box", "verdict"))
    bad = 0
    for ref, p in sorted(d["plan"].items()):
        fp = by.get(ref)
        if fp is None:
            print("%-6s -- part is not on this board" % ref)
            bad += 1
            continue
        pb = (p["cx"] - p["w"] / 2, p["cy"] - p["h"] / 2,
              p["cx"] + p["w"] / 2, p["cy"] + p["h"] / 2)
        rb = pads_box(fp)
        side = "B" if fp.IsFlipped() else "F"
        # The pad box must sit inside the planned box, which already carries a
        # 0.25 mm ring on every side.
        over = [round(rb[i] - pb[i], 2) if i < 2 else round(pb[i] - rb[i], 2)
                for i in range(4)]
        inside = min(over) >= -0.01
        if not inside:
            bad += 1
        print("%-6s %-2s (%5.2f,%5.2f,%5.2f,%5.2f)  (%5.2f,%5.2f,%5.2f,%5.2f)  %s"
              % (ref, side, pb[0], pb[1], pb[2], pb[3], rb[0], rb[1], rb[2], rb[3],
                 "ok" if inside else "POKES OUT by %s" % (over,)))
        if side != p["side"]:
            print("   side mismatch: plan says %s, board says %s" % (p["side"], side))
            bad += 1
    print("planned parts: %d   problems: %d" % (len(d["plan"]), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())