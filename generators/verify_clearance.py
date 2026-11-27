"""Measure the clearance violations that claim actual >= required.

WHY THIS EXISTS. After the rules were corrected, `[clearance]` still lists 56
blocks whose own text is self-contradictory:

    [clearance]: Clearance violation (netclass 'Power' clearance 0.0890 mm;
                 actual 0.1200 mm)

`actual` greater than `required` is not a violation by definition, so either the
text is wrong or the number is measured differently from how it reads. Rather
than argue with the report, this measures the two items directly with pcbnew.

Performance note that cost a 10-minute stall on the first attempt: resolving
each reported item by scanning every track and every pad is O(items x objects),
and with 56 items over ~2500 objects it never returned. Everything is indexed
once into a bucketed dict keyed on the rounded position, so each lookup is O(1).

    python -X utf8 generators/verify_clearance.py [report] [board]
"""

import re
import sys

import pcbnew

MM = 1000000.0
BUCKET = 0.05


def parse(path):
    L = open(path, encoding="utf-8", errors="replace").read().splitlines()
    out = []
    for i, ln in enumerate(L):
        if not ln.startswith("[clearance]"):
            continue
        need = re.search(r"clearance ([0-9.]+) mm", ln)
        act = re.search(r"actual ([0-9.]+) mm", ln)
        if not (need and act):
            continue
        items = []
        for j in range(i + 1, min(i + 8, len(L))):
            if L[j].startswith("["):
                break
            if "@(" in L[j]:
                p = re.search(r"@\(([\d.-]+) mm, ([\d.-]+) mm\)", L[j])
                if p:
                    kind = next((k for k in ("Micro Via", "Via", "PTH pad",
                                             "Track", "Pad", "Zone")
                                 if k in L[j]), "?")
                    items.append((float(p.group(1)), float(p.group(2)), kind))
        if len(items) >= 2:
            out.append((float(need.group(1)), float(act.group(1)), items[:2]))
    return out


def key(x, y):
    return (round(x / BUCKET), round(y / BUCKET))


def index(board):
    """{(bucket): [(x, y, kind, radius, net), ...]} for every copper object."""
    idx = {}
    def add(x, y, kind, radius, net):
        idx.setdefault(key(x, y), []).append((x, y, kind, radius, net))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            q = t.GetPosition()
            # PCB_VIA::GetWidth() WITHOUT a layer argument trips a MODAL assert
            # (pcb_track.cpp(381)) that hangs the process instead of raising -
            # this is the third script on this project to die on it.
            w = t.GetWidth(list(t.GetLayerSet().Seq())[0]) / MM / 2.0
            add(q.x / MM, q.y / MM, "Via", w, t.GetNetname())
        else:
            r = t.GetWidth() / MM / 2.0
            for q in (t.GetStart(), t.GetEnd()):
                add(q.x / MM, q.y / MM, "Track", r, t.GetNetname())
    for fp in board.GetFootprints():
        for p in fp.Pads():
            q = p.GetPosition()
            add(q.x / MM, q.y / MM, "Pad", p.GetSize().x / MM / 2.0, p.GetNetname())
    return idx


def lookup(idx, x, y, kind):
    want = "Via" if kind in ("Via", "Micro Via") else kind
    for bx in range(-1, 2):
        for by in range(-1, 2):
            for (ox, oy, okind, r, net) in idx.get((key(x, y)[0] + bx,
                                                   key(x, y)[1] + by), ()):
                if abs(ox - x) < 0.03 and abs(oy - y) < 0.03:
                    if okind == want or (want == "Via" and okind == "Via"):
                        return (ox, oy, okind, r, net)
    return None


def main(argv):
    rpt = argv[0] if argv else r"work/fc6.rpt"
    path = argv[1] if len(argv) > 1 else r"kicad/small-board/small-board.kicad_pcb"
    rows = parse(rpt)
    print("%s: %d clearance blocks" % (rpt, len(rows)))
    board = pcbnew.LoadBoard(path)
    idx = index(board)
    real = unreal = unresolved = 0
    for need, act, (a, b) in rows:
        o1, o2 = lookup(idx, *a), lookup(idx, *b)
        if o1 is None or o2 is None:
            unresolved += 1
            continue
        if o1[4] == o2[4]:
            unreal += 1          # same net: never a clearance violation
            continue
        centre = abs(a[0] - b[0]) + abs(a[1] - b[1])
        gap = centre - o1[3] - o2[3]
        if gap < need - 1e-6:
            real += 1
            if real <= 5:
                print("  REAL gap %.4f < %.4f  %s[%s] / %s[%s]"
                      % (gap, need, a[2], o1[4][:18], b[2], o2[4][:18]))
        else:
            unreal += 1
    print("  real by direct measurement: %d" % real)
    print("  reported but not a gap violation: %d" % unreal)
    print("  could not resolve both items: %d" % unresolved)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))