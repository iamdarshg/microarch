"""Is the remaining routing gap caused by pad geometry, or by the copper already there?

THE QUESTION THIS ANSWERS. `route_short.py` closed 4 of 81 fully-open two-pad nets
and reported "no path" for the rest. Two very different diagnoses fit that:

  (a) pad geometry - the pads are walled in by their neighbours, so no router could
      reach them, and nothing but a land-pattern change would help; or
  (b) existing copper - the tracks already routed partition the two signal layers
      into pockets, so a router that can only ADD copper cannot get through, while
      a router that can rip up and reroute could.

The answer decides what to do next, so it is measured rather than argued: route the
same 81 nets twice, once against the real board and once with every track and via
removed (pads and holes kept). The difference is the cost of the copper that is
already there.

Run with KiCad's python:
    python -X utf8 generators/gap_cause.py work/pre_short.kicad_pcb
"""
import collections
import math
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew
import route_short as R


def route(field_obstacles, nm, a, c, pads_unused=None):
    """Return (found, reason) for one net using the given obstacle set."""
    segs, vias = field_obstacles
    ax, ay, als = a[2], a[3], a[4]
    cx, cy, cls = c[2], c[3], c[4]
    field = R.Field()
    for L in R.SIGNAL_LAYERS:
        field.block_edge(L, R.EDGE + R.TRACK_W / 2)
        for (r, onm, ocu) in R.OTHER_RECT:
            if onm != nm and L in ocu:
                field.block_rect(L, r[0], r[1], r[2], r[3],
                                 R.CLR + R.TRACK_W / 2 + R.GRID_PAD)
        for onm, ss in segs.items():
            if onm == nm:
                continue
            for (sx, sy, ex, ey, lay, hw) in ss:
                if lay == L:
                    field.block_seg(L, sx, sy, ex, ey,
                                    R.CLR + R.TRACK_W / 2 + hw / 2 + R.GRID_PAD)
        for (vx, vy, dia, vnm) in vias:
            if vnm != nm:
                field.block_disc(L, vx, vy, R.CLR + R.TRACK_W / 2 + dia / 2 + R.GRID_PAD)
    si, sj = field.ij(ax, ay)
    gi, gj = field.ij(cx, cy)
    hard = {L: [r for (r, onm, cu) in R.OTHER_RECT if onm != nm and L in cu]
            for L in R.SIGNAL_LAYERS}
    for L in R.SIGNAL_LAYERS:
        field.ok[L][si * field.n + sj] = 1
        field.ok[L][gi * field.n + gj] = 1
        field.unblock_disc(L, ax, ay, R.ESCAPE_R, keep=hard[L])
        field.unblock_disc(L, cx, cy, R.ESCAPE_R, keep=hard[L])
    sl = [L for L in R.SIGNAL_LAYERS if L in als]
    gl = [L for L in R.SIGNAL_LAYERS if L in cls]
    if not sl or not gl:
        return False, "no outer-layer pad"
    p = R.astar(field, sl, gl, (si, sj), (gi, gj))
    return (p is not None), ("" if p else "no path")


def main():
    board_path = sys.argv[1] if len(sys.argv) > 1 else "work/pre_short.kicad_pcb"
    tg_path = sys.argv[2] if len(sys.argv) > 2 else "work/short_targets.pkl"
    b, pads, pad_rect, other_rect, segs, vias = R.load(board_path)
    R.OTHER_RECT = other_rect
    targets = pickle.load(open(tg_path, "rb"))
    print("targets: %d fully-open two-pad nets" % len(targets))

    real = (segs, vias)
    empty = (collections.defaultdict(list), [])

    tally = collections.Counter()
    changed = []
    for (nm, a, c) in targets:
        ok_real, why_real = route(real, nm, a, c)
        ok_empty, why_empty = route(empty, nm, a, c)
        if ok_empty:
            tally["routable on an EMPTY board"] += 1
        else:
            tally["unroutable even with no tracks (%s)" % (why_empty or "?")] += 1
        if ok_empty and not ok_real:
            tally["blocked ONLY by existing copper"] += 1
            changed.append(nm.split("/")[-1])
        elif ok_real:
            tally["routable as the board stands"] += 1

    print()
    for k, v in tally.most_common():
        print("  %-46s %3d" % (k, v))
    if changed:
        print("\n  blocked solely by copper already on the board (%d):" % len(changed))
        print("   " + ", ".join(sorted(changed)))
    print("\nVERDICT: %s" % (
        "the gap is the copper already routed - a rip-up-and-reroute pass or more "
        "signal layers closes it; the land pattern is not the wall"
        if tally["blocked ONLY by existing copper"] > tally["routable as the board stands"]
        else "the land pattern is the binding constraint for most of these nets"))


if __name__ == "__main__":
    sys.exit(main())