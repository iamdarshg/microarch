"""Dump every track and via belonging to the named nets, with coordinates.

Reason this exists: DRC reported "Track [DSI_D3P] on In4.Cu, length 0.2000 mm
at (5.600, 21.000)" while the router's plan says D3P's level is 21.40, so no
D3P copper should exist at y = 21.00 at all. Reasoning from the plan could not
explain it; reading the board can.

Usage:
  python -X utf8 generators/dump_net.py <board> NET[,NET] [--layer In4]
"""
import sys

import pcbnew

MM = 1e6


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    board = pcbnew.LoadBoard(argv[0])
    want = set(x.strip() for x in argv[1].split(",") if x.strip())
    only_layer = None
    if "--layer" in argv:
        nm = argv[argv.index("--layer") + 1]
        only_layer = getattr(pcbnew, nm)
    codes = {}
    for c in want:
        n = board.FindNet(c)
        if n is not None:
            codes[n.GetNetCode()] = c
    print("nets found: %s" % ", ".join(sorted(codes.values())))
    for t in board.GetTracks():
        code = t.GetNetCode()
        if code not in codes:
            continue
        p = t.GetPosition()
        if t.Type() == pcbnew.PCB_VIA_T:
            print("  VIA  %-9s %-8s (%.3f, %.3f)  span %s->%s" % (
                codes[code], "", p.x / MM, p.y / MM,
                t.TopLayer(), t.BottomLayer()))
            continue
        L = t.GetLayer()
        if only_layer is not None and L != only_layer:
            continue
        s, e = t.GetStart(), t.GetEnd()
        print("  TRK  %-9s L%-2d (%.3f, %.3f) -> (%.3f, %.3f)  len %.3f" % (
            codes[code], L, s.x / MM, s.y / MM, e.x / MM, e.y / MM,
            t.GetLength() / MM))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))