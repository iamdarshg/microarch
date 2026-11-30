"""Per-net copper census: segment count, total length, and longest segment.

Written because one routed lane emitted 117 tracks. A lane is ~25 mm long, so a
healthy route is 3 to 8 segments; 117 means the path is a 0.1 mm staircase (the
A* grid step) and `simplify()` is only removing collinear duplicates, not the
stair treads. Staircase copper is not just ugly: every tread is a separate
parallel edge 0.1 mm from its neighbour, which is where the clearance and
shorting violations come from.

`--max-seg N` exits 1 when any net exceeds N segments, so this can gate a run.

Usage:
  python -X utf8 generators/net_census.py <board> [NET ...] [--max-seg N]
"""
import sys

import pcbnew

MM = 1e6


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    board = pcbnew.LoadBoard(argv[0])
    want = [a for a in argv[1:] if not a.startswith("--")]
    max_seg = None
    if "--max-seg" in argv:
        max_seg = int(argv[argv.index("--max-seg") + 1])
    names = {}
    for n in board.GetNetInfo().NetsByNetcode().values():
        names[n.GetNetCode()] = n.GetNetname()

    seg = {}
    vias = {}
    for t in board.GetTracks():
        code = t.GetNetCode()
        if t.Type() == pcbnew.PCB_VIA_T:
            vias[code] = vias.get(code, 0) + 1
            continue
        d = seg.setdefault(code, [0, 0.0, 0.0])
        d[0] += 1
        L = t.GetLength() / MM
        d[1] += L
        d[2] = max(d[2], L)

    rows = []
    for code, d in seg.items():
        nm = names.get(code, "code%d" % code)
        if want and nm not in want:
            continue
        rows.append((nm, d[0], d[1], d[2], vias.get(code, 0)))
    rows.sort(key=lambda r: -r[1])
    print("%-22s %6s %9s %9s %5s" % ("net", "segs", "len_mm", "max_seg", "vias"))
    for nm, c, L, mx, v in rows:
        flag = ""
        if max_seg is not None and c > max_seg:
            flag = "  <-- STAIRCASE"
        print("%-22s %6d %9.2f %9.3f %5d%s" % (nm, c, L, mx, v, flag))
    if max_seg is not None:
        bad = [r for r in rows if r[1] > max_seg]
        if bad:
            print("FAIL: %d net(s) exceed %d segments" % (len(bad), max_seg))
            return 1
        print("PASS: every net is under %d segments" % max_seg)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))