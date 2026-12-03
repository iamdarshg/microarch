"""Name the footprints behind copper violations, so a count becomes a work item.

A DRC census says "7 shorting items, 27 clearance" and nothing else. Each JSON
violation carries its items with UUIDs and positions, and the position is what
maps back to a footprint -- that is the only way to turn the count into a list of
parts to fix, or to prove the violation is inside ONE vendor land pattern (which
is a footprint defect, not a placement mistake) rather than between two parts.
"""
import json
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0


def _pick(args, want):
    """Take the argument that looks like `want` and leave the rest.

    This used to read sys.argv[1] as the BOARD unconditionally, so passing the
    report (the natural thing to do -- it is what drc_work.py just printed the
    path of) silently made BOARD a .json, LoadBoard returned None, and the first
    violation died on `'NoneType' object has no attribute 'GetFootprints'`
    instead of saying the board was missing.
    """
    hit = None
    rest = []
    for a in args:
        is_report = a.lower().endswith(".json")
        if hit is None and ((want == "report") == is_report):
            hit = a
        else:
            rest.append(a)
    return hit, rest


BOARD, _rest = _pick(sys.argv[1:], "board")
if BOARD is None:
    BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
REPORT, _rest = _pick(_rest, "report")
if REPORT is None:
    REPORT = os.path.join(ROOT, "work", "drc_report.json")
if not os.path.isfile(BOARD):
    raise SystemExit("no board at %s -- pass the .kicad_pcb, not the report" % BOARD)
if not os.path.isfile(REPORT):
    raise SystemExit("no DRC report at %s -- run drc_work.py first" % REPORT)

TYPES = ("shorting_items", "clearance", "solder_mask_bridge", "padstack",
         "annular_width", "hole_clearance")


def owner(b, x, y):
    """Footprint whose courtyard contains (x, y), else the nearest pad's part."""
    best, bestd = None, None
    for f in b.GetFootprints():
        for p in f.Pads():
            q = p.GetPosition()
            d = ((q.x / MM - x) ** 2 + (q.y / MM - y) ** 2) ** 0.5
            if bestd is None or d < bestd:
                best, bestd = f.GetReference(), d
    return best, bestd


def main():
    b = pcbnew.LoadBoard(BOARD)
    rep = json.load(open(REPORT, encoding="utf-8"))
    for t in TYPES:
        rows = [v for v in rep["violations"] if v.get("type") == t]
        if not rows:
            continue
        print("== %s : %d" % (t, len(rows)))
        pairs = {}
        for v in rows:
            refs = []
            for it in v.get("items", []):
                pos = it.get("pos") or {}
                x, y = pos.get("x"), pos.get("y")
                if x is None:
                    continue
                r, d = owner(b, float(x), float(y))
                refs.append("%s(%.2fmm)" % (r, d))
            key = tuple(sorted(set(r.split("(")[0] for r in refs)))
            pairs.setdefault(key, 0)
            pairs[key] += 1
        for k, n in sorted(pairs.items(), key=lambda kv: -kv[1]):
            same = "SAME PART" if len(k) == 1 else "between parts"
            print("   %-28s x%-3d  %s" % ("+".join(k), n, same))


if __name__ == "__main__":
    main()