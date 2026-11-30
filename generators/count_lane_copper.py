"""Count existing copper on the DSI/CSI lane nets, per layer.

WHY. Eight different commit orders returned byte-identical lane sets, which is
impossible as a routing result -- the measured spread between orders is 4 to 7
of 10. The one explanation that fits is that every lane is refused at its
START CELL before any order-dependent copper exists, i.e. the input board
already carries copper on these nets. This counts it, so the answer is a number.

    python -X utf8 generators/count_lane_copper.py board1 [board2 ...]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_channel as LC          # noqa: E402
from route_short import MM          # noqa: E402

LN = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2",
      pcbnew.In3_Cu: "In3", pcbnew.In4_Cu: "In4", pcbnew.In5_Cu: "In5",
      pcbnew.In6_Cu: "In6", pcbnew.B_Cu: "B"}


def main(argv):
    for path in argv[1:]:
        b = pcbnew.LoadBoard(path)
        codes = {}
        for nm in ("DSI", "CSI"):
            pass
        want = set()
        for t in b.GetTracks():
            n = b.FindNet(t.GetNetCode())
            name = n.GetNetname() if n else ""
            if name.startswith(("DSI_", "CSI_")):
                want.add(t.GetNetCode())
        print("%s" % path)
        tot = {}
        for t in b.GetTracks():
            if t.GetNetCode() not in want:
                continue
            if isinstance(t, pcbnew.PCB_VIA):
                lay = "via %s-%s" % (LN.get(t.TopLayer(), "?"),
                                     LN.get(t.BottomLayer(), "?"))
            else:
                lay = LN.get(t.GetLayer(), "?")
            tot[lay] = tot.get(lay, 0) + 1
        print("  tracks+vias on lane nets: %d across %d nets" % (
            sum(tot.values()), len(want)))
        for k in sorted(tot, key=lambda s: -tot[s]):
            print("    %-12s %d" % (k, tot[k]))
        # the decisive figure: on the layers this router adds copper to
        add = sum(v for k, v in tot.items()
                  if k in ("In3", "In4", "In6") or "In6" in k or "In3" in k
                  or "In4" in k)
        print("  on In3/In4/In6 (router's layers): %d" % add)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
