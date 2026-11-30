"""Name the copper inside a small disc, per layer, by net.

Used to answer "what is blocking this cell" with a fact. Guessing which net
blocks a lane endpoint has been wrong several times (the In6 vertical measured
free while the lane reported zero candidates), so this prints the truth.

    python -X utf8 generators/who_at.py X Y [radius_mm] [board] [layer ...]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from route_short import MM          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LN = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2",
      pcbnew.In3_Cu: "In3", pcbnew.In4_Cu: "In4", pcbnew.In5_Cu: "In5",
      pcbnew.In6_Cu: "In6", pcbnew.B_Cu: "B"}


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    x = float(argv[1]) * MM
    y = float(argv[2]) * MM
    r = float(argv[3]) * MM if len(argv) > 3 else 0.30 * MM
    rest = [a for a in argv[4:] if not a.endswith(".kicad_pcb")]
    boards = [a for a in argv[4:] if a.endswith(".kicad_pcb")]
    path = boards[0] if boards else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    want = set(rest) or set(LN.values())
    b = pcbnew.LoadBoard(path)
    print("%s  disc r %.2f mm at (%.3f, %.3f)" % (
        os.path.basename(path), r / MM, x / MM, y / MM))
    hits = {}
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if abs(p.x - x) <= r + t.GetWidth(pcbnew.F_Cu) // 2 and \
               abs(p.y - y) <= r + t.GetWidth(pcbnew.F_Cu) // 2:
                for L in range(0, 32):
                    pass
                key = "via %s-%s" % (LN.get(t.TopLayer(), "?"),
                                     LN.get(t.BottomLayer(), "?"))
                if key.split()[1].split("-")[0] in want or not rest:
                    hits.setdefault(key, {}).setdefault(
                        t.GetNetname(), 0)
                    hits[key][t.GetNetname()] += 1
            continue
        s, e = t.GetStart(), t.GetEnd()
        lo_x, hi_x = min(s.x, e.x) - r, max(s.x, e.x) + r
        lo_y, hi_y = min(s.y, e.y) - r, max(s.y, e.y) + r
        if not (lo_x <= x <= hi_x and lo_y <= y <= hi_y):
            continue
        for L in t.GetLayerSet().Seq():
            nm = LN.get(L, "?")
            if nm not in want:
                continue
            hits.setdefault(nm, {}).setdefault(t.GetNetname(), 0)
            hits[nm][t.GetNetname()] += 1
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            p = pad.GetPosition()
            if abs(p.x - x) > r + 2 * MM or abs(p.y - y) > r + 2 * MM:
                continue
            for L in pad.GetLayerSet().Seq():
                nm = LN.get(L, "?")
                if nm not in want:
                    continue
                key = "%s %s.%s" % (nm, fp.GetReference(), pad.GetNumber())
                hits.setdefault(key, {}).setdefault(pad.GetNetname(), 0)
                hits[key][pad.GetNetname()] += 1
    for k in sorted(hits):
        print("  %-14s %s" % (k, ", ".join(
            "%s x%d" % (n, c) for n, c in sorted(hits[k].items()))))
    if not hits:
        print("  nothing found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))