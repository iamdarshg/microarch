"""Delete vias whose two ends are the same copper layer.

Safe by construction: such a via sits at a point where the horizontal In4 track
ends and the In4 down-leg begins, so the two tracks already meet there. The via
contributes no connection and cannot be manufactured.

Two-step removal, because board.Remove() inside an iteration corrupts this
pcbnew build's SWIG wrapper (learned the hard way on the silk cleanup): collect
the victims into a list FIRST, then remove.

    python -X utf8 generators\drop_bad_vias.py <board> [out]
"""
import sys

import pcbnew

DEPTH = {pcbnew.F_Cu: 0, pcbnew.In1_Cu: 1, pcbnew.In2_Cu: 2, pcbnew.In3_Cu: 3,
         pcbnew.In4_Cu: 4, pcbnew.In5_Cu: 5, pcbnew.In6_Cu: 6, pcbnew.B_Cu: 7}


def bad(v):
    ls = [l for l in v.GetLayerSet().Seq() if l in DEPTH]
    if not ls:
        return False
    ds = [DEPTH[l] for l in ls]
    return min(ds) == max(ds)


def main(argv):
    board_p = argv[0] if argv else \
        r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"
    out_p = argv[1] if len(argv) > 1 else board_p
    b = pcbnew.LoadBoard(board_p)

    doomed = []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and bad(t):
            doomed.append(t)

    print("degenerate vias found: %d" % len(doomed))
    for v in doomed:
        p = v.GetPosition()
        print("  %-14s (%.3f, %.3f)  %s -> %s"
              % (v.GetNetname(), p.x / 1e6, p.y / 1e6,
                 b.GetLayerName(v.TopLayer()), b.GetLayerName(v.BottomLayer())))
    for v in doomed:
        b.Remove(v)
    if doomed:
        b.Save(out_p)
        print("removed and saved %s" % out_p)
    else:
        print("nothing to do")


if __name__ == "__main__":
    main(sys.argv[1:])