"""Search lane commit orders in ONE process and report the best.

WHY IN ONE PROCESS. Each `lane_route2.py` invocation loads a 3 MB board,
rebuilds the 0.1 mm occupancy grid and then routes once -- several minutes for a
single answer -- and the router's result depends on commit order, which the
measured runs show plainly: the inward order (D3 first) gives 7 of 10 while the
outward order gives 4 of 10. Trying orders by re-running the script is therefore
the wrong shape. Here the board is loaded once and only the grid is rebuilt per
order, which is the cheap part.

    python -X utf8 generators/lane_orders.py [--board B] [--n 12] [--pad 5.0]
"""
import os
import random
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lane_channel as LC          # noqa: E402
import lane_route2 as R2           # noqa: E402
from route_short import MM          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def one(board, lanes, pad, order):
    """Plan every lane once against a fresh grid, in the given commit order."""
    g = LC.fill_grid(board)
    cols = R2.land_columns(lanes)
    dls = R2.down_layers(lanes)
    chosen, cands, ups = R2.assign_levels(g, lanes, cols, dls,
                                          int(21.0 * MM), int(34.0 * MM),
                                          int(0.4 * MM),
                                          ul_cands=(pcbnew.In6_Cu,
                                                    pcbnew.In3_Cu))
    R2.ORDER = tuple(order)
    plans = R2.plan(g, lanes, chosen, cols, dls, pad, int(1.5 * MM),
                    ups=ups, board=board, verbose=False)
    return [nm for nm in lanes if plans.get(nm)], plans


def main(argv):
    # The LANE-FREE board by default. Pointing this at the shipped board (which
    # already carries five routed lanes) makes every order return the same four
    # successes and the same six refusals, because the refusals are then caused
    # by the board's own committed copper rather than by the order under test --
    # measured: identical output for eight different orders, versus 7 of 10 for
    # the same inward order on work/head_board.kicad_pcb.
    board_p = os.path.join(ROOT, "work", "head_board.kicad_pcb")
    n = 12
    pad = 5.0
    seed = 1
    for i, a in enumerate(argv):
        if a == "--board" and i + 1 < len(argv):
            board_p = argv[i + 1]
        if a == "--n" and i + 1 < len(argv):
            n = int(argv[i + 1])
        if a == "--pad" and i + 1 < len(argv):
            pad = float(argv[i + 1])
        if a == "--seed" and i + 1 < len(argv):
            seed = int(argv[i + 1])

    board = pcbnew.LoadBoard(board_p)
    lanes = LC.lane_ends(board)
    names = sorted(lanes)
    # The two deterministic extremes first: they are the measured best and worst,
    # so they are the baseline any random order has to beat.
    inward = ["DSI_D3N", "DSI_D3P", "DSI_D2N", "DSI_D2P", "DSI_D1P",
              "DSI_D1N", "DSI_D0N", "DSI_D0P", "DSI_CLKP", "DSI_CLKN"]
    outward = list(reversed(inward))
    rnd = random.Random(seed)
    orders = [inward, outward]
    while len(orders) < n:
        o = list(names)
        rnd.shuffle(o)
        orders.append(o)

    best, best_order, best_plans = [], None, None
    print("trying %d commit orders (pad %.1f mm)" % (len(orders), pad))
    for k, o in enumerate(orders):
        got, plans = one(board, lanes, pad, o)
        print("  order %2d: %2d of %d  iterated %s" % (
            k, len(got), len(lanes), " ".join(R2.LAST_ORDER[:3])))
        print("            %s" % " ".join(got))
        sys.stdout.flush()
        if len(got) > len(best):
            best, best_order, best_plans = got, o, plans
            print("    BEST so far, refused: %s" % " ".join(
                nm for nm in names if nm not in got))
    print("\nbest %d of %d" % (len(best), len(lanes)))
    print("order: %s" % ",".join(best_order or ()))
    print("refused: %s" % " ".join(nm for nm in names if nm not in best))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
