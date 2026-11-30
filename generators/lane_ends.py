"""Dump both ends of every DSI and CSI lane, so a router can be parameterised.

The DSI router hard-codes J901 and STUB_TOP 2.018. CSI lands on J1001 at a
different row, so its stub top, its finger row and its SoC via rows all differ
and must be measured rather than assumed.

    python -X utf8 generators/lane_ends.py [board]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from route_short import MM          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LN = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In3_Cu: "In3",
      pcbnew.In4_Cu: "In4", pcbnew.In6_Cu: "In6", pcbnew.B_Cu: "B"}


def main(argv):
    p = argv[1] if len(argv) > 1 else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    b = pcbnew.LoadBoard(p)
    for ref in ("J901", "J1001"):
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            print("%s: not on the board" % ref)
            continue
        pads = [q for q in fp.Pads() if q.GetNetname().startswith(
            ("DSI_", "CSI_"))]
        if not pads:
            continue
        ys = sorted(set(int(q.GetPosition().y) for q in pads))
        xs = [q.GetPosition().x for q in pads]
        print("%s  %d pads  row y %s  x %.3f..%.3f  pitch %.3f" % (
            ref, len(pads), ",".join("%.3f" % (y / MM) for y in ys),
            min(xs) / MM, max(xs) / MM,
            (max(xs) - min(xs)) / MM / max(1, len(xs) - 1)))
        for q in sorted(pads, key=lambda r: r.GetPosition().x):
            print("    %-10s x %.3f  y %.3f" % (
                q.GetNetname(), q.GetPosition().x / MM,
                q.GetPosition().y / MM))
    print("\nSoC-side vias on lane nets:")
    seen = {}
    for t in b.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        nm = t.GetNetname()
        if not nm.startswith(("DSI_", "CSI_")):
            continue
        seen.setdefault(nm, []).append((t.GetPosition(), t.TopLayer(),
                                       t.BottomLayer()))
    for nm in sorted(seen):
        for pos, t1, t2 in seen[nm]:
            print("    %-10s (%7.3f,%7.3f)  %s-%s" % (
                nm, pos.x / MM, pos.y / MM, LN.get(t1, "?"),
                LN.get(t2, "?")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))