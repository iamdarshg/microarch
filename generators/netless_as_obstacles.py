"""Give every netless pad its own dummy net, so the router treats it as an
obstacle instead of deleting it.

THE DEFECT THIS WORKS AROUND (copperline issue #65): the router's KiCad writer
drops every pad with no net -- 256 of them on this board -- so the board the
router sees has 1727 pads where the real board has 1878. Its tracks are then
planned through space it believes is empty, and when the copper is transplanted
onto the true land pattern it lands inside shield pads and no-connect balls:
measured 200 `shorting_items` on the last attempt.

WHY DUMMY NETS RATHER THAN GND: the 256 pads are a mix of mechanical shield,
BGA keep-outs and genuine no-connect balls. Tying them to GND would be a real
electrical change (and for the SoC's NC balls a real mistake), so instead each
gets a unique net of its own. A pad with a unique net is a solid obstacle with
zero connectivity requirement -- exactly the obstacle the true board presents.

WHY THE TRANSPLANT STILL WORKS: transplant_copper.py matches copper by net NAME
and skips names the base board does not have, so tracks on dummy nets (there
should be none) cannot reach the real board, and the real nets are unaffected.
"""
import re
import sys

import pcbnew

MM = 1000000.0


def main(src, out):
    board = pcbnew.LoadBoard(src)
    made = 0
    per_ref = {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            if pad.GetNetCode() != 0:
                continue
            num = pad.GetNumber() or "0"
            name = "OBS_%s_%s" % (ref, num)
            net = board.FindNet(name)
            if net is None:
                net = pcbnew.NETINFO_ITEM(board, name)
                board.Add(net)
            pad.SetNet(net)
            made += 1
            per_ref[ref] = per_ref.get(ref, 0) + 1

    pcbnew.SaveBoard(out, board)

    total_pads = sum(len(fp.Pads()) for fp in board.GetFootprints())
    netless = sum(1 for fp in board.GetFootprints()
                  for p in fp.Pads() if p.GetNetCode() == 0)
    print("assigned dummy nets to %d pad(s) across %d footprint(s)"
          % (made, len(per_ref)))
    print("result: %d pads, %d still netless" % (total_pads, netless))
    top = sorted(per_ref.items(), key=lambda kv: -kv[1])[:10]
    print("largest: %s" % ", ".join("%s=%d" % kv for kv in top))
    print("wrote %s" % out)
    if netless:
        raise SystemExit("FAIL: %d pad(s) still have no net" % netless)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])