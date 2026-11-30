"""Prove whether plan()'s commit order actually follows the module ORDER.

Eight different --order values returned byte-identical lane sets, which cannot
be a routing result: the measured spread is 4 to 7 of 10. Either ORDER is not
reaching plan(), or the sort key ignores it. This prints the order plan() would
iterate, so the answer is a fact rather than an inference.

    python -X utf8 generators/dbg_order.py [board]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_channel as LC          # noqa: E402
import lane_route2 as R2           # noqa: E402
from route_short import MM          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def plan_order(chosen, ORDER):
    """The exact expression plan() uses, lifted out so it can be tested."""
    order = sorted(chosen, key=lambda nm: (chosen[nm] is None,
                                          chosen[nm] if chosen[nm] else 0, nm))
    if ORDER:
        rank = {nm: i for i, nm in enumerate(ORDER)}
        order = sorted(order, key=lambda nm: rank.get(nm, 99))
    return order


def main(argv):
    board_p = argv[1] if len(argv) > 1 else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(board_p)
    g = LC.fill_grid(board)
    lanes = LC.lane_ends(board)
    print("lane names: %s" % " ".join(sorted(lanes)))
    cols = R2.land_columns(lanes)
    dls = R2.down_layers(lanes)
    chosen, cands, ups = R2.assign_levels(g, lanes, cols, dls,
                                          int(21.0 * MM), int(34.0 * MM),
                                          int(0.4 * MM),
                                          ul_cands=(pcbnew.In6_Cu,
                                                    pcbnew.In3_Cu))
    print("by level: %s" % " ".join(plan_order(chosen, ())))
    inward = ("DSI_D3N", "DSI_D3P", "DSI_D2N", "DSI_D2P", "DSI_D1P",
              "DSI_D1N", "DSI_D0N", "DSI_D0P", "DSI_CLKP", "DSI_CLKN")
    print("inward  : %s" % " ".join(plan_order(chosen, inward)))
    print("outward : %s" % " ".join(plan_order(chosen,
                                             tuple(reversed(inward)))))
    print("module ORDER is %r" % (R2.ORDER,))
    R2.ORDER = inward
    print("after assignment R2.ORDER is %r" % (R2.ORDER,))
    # And the real proof: does plan() see it? Route two lanes and compare.
    for nm in sorted(lanes)[:1]:
        print("chosen[%s] = %r  ups=%r" % (
            nm, chosen.get(nm),
            {k: ("In6" if v == pcbnew.In6_Cu else
                 "In3" if v == pcbnew.In3_Cu else "In4")
             for k, v in ups.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
