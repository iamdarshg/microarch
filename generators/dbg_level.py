"""Name which sub-condition of level_ok() refuses each lane level.

level_ok() ANDs five tests, and a refusal prints only the endpoint, so the
reason a lane has zero candidate levels was invisible. This prints each test
separately with the blocking net, because guessing which one failed has been
wrong every time (the In6 vertical measured free 2.0-25.0 at x 13.70 while the
lane still reported 0 candidates).

    python -X utf8 generators/dbg_level.py [board] [lane ...]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_channel as LC          # noqa: E402
import lane_route2 as R2           # noqa: E402
from route_short import MM          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LN = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2",
      pcbnew.In3_Cu: "In3", pcbnew.In4_Cu: "In4", pcbnew.In5_Cu: "In5",
      pcbnew.In6_Cu: "In6", pcbnew.B_Cu: "B"}


def main(argv):
    board_p = argv[1] if len(argv) > 1 else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    want = argv[2:] or ["DSI_CLKN", "DSI_CLKP", "DSI_D0N", "DSI_D0P",
                        "DSI_D3N", "DSI_D3P"]
    board = pcbnew.LoadBoard(board_p)
    g = LC.fill_grid(board)
    lanes = LC.lane_ends(board)
    if want:
        lanes = {k: v for k, v in lanes.items() if k in set(want)}
    cols = R2.land_columns(lanes)
    dls = R2.down_layers(lanes)
    for nm in want:
        e = lanes[nm]
        fx, sx, sy = e["fx"], e["sx"], e["sy"]
        cx, dl = cols[nm], dls[nm]
        print("%s  fx=%.2f sx=%.2f sy=%.2f col=%.2f down=%s" % (
            nm, fx / MM, sx / MM, sy / MM, cx / MM, LN[dl]))
        for ul in (pcbnew.In6_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu):
            if ul == dl:
                continue
            first = None
            for y in range(int(21.0 * MM), int(26.0 * MM), int(0.2 * MM)):
                ok_up = R2.free_v(g, ul, fx, int(LC.STUB_TOP * MM), y,
                                  e["code"])
                ok_dn = R2.free_v(g, dl, cx, y, sy, e["code"])
                ok_uv = g.free_via(fx, y, ul, R2.H_LAYER, e["code"])
                ok_dv = g.free_via(cx, y, dl, R2.H_LAYER, e["code"])
                ok_h = g.free_h(R2.H_LAYER, y, fx, cx, e["code"])
                if ok_up and ok_dn and ok_uv and ok_dv and ok_h:
                    first = y
                    break
            if first is None:
                y = int(22.0 * MM)
                print("   up=%s down=%s : REFUSED" % (LN[ul], LN[dl]))
                print("     vertical %s at x %.2f 2.02..22.00 : %s" % (
                    LN[ul], fx / MM,
                    "free" if R2.free_v(g, ul, fx,
                                        int(LC.STUB_TOP * MM), y,
                                        e["code"]) else "BLOCKED"))
                print("     vertical %s at x %.2f 22.00..%.2f : %s" % (
                    LN[dl], cx / MM, sy / MM,
                    "free" if R2.free_v(g, dl, cx, y, sy,
                                        e["code"]) else "BLOCKED"))
                print("     via %s-%s at fx : %s" % (
                    LN[ul], LN[R2.H_LAYER],
                    "free" if g.free_via(fx, y, ul, R2.H_LAYER,
                                         e["code"]) else "BLOCKED"))
                print("     via %s-%s at cx : %s" % (
                    LN[dl], LN[R2.H_LAYER],
                    "free" if g.free_via(cx, y, dl, R2.H_LAYER,
                                         e["code"]) else "BLOCKED"))
                print("     horizontal %s %.2f..%.2f : %s" % (
                    LN[R2.H_LAYER], fx / MM, cx / MM,
                    "free" if g.free_h(R2.H_LAYER, y, fx, cx,
                                       e["code"]) else "BLOCKED"))
            else:
                print("   up=%s down=%s : first level %.2f" % (
                    LN[ul], LN[dl], first / MM))
        print("")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
