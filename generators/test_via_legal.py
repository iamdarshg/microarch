"""Every via on the board must belong to a class a fabricator can actually build.

THE THREE LEGAL CLASSES ON THIS STACK (1.60 mm, 8 copper layers, outer
dielectric 0.10 mm):

  laser microvia     F.Cu->In1.Cu or In6.Cu->B.Cu, drill 0.100 mm
                     one 0.10 mm dielectric deep, 1:1 aspect. Reaches only the
                     FIRST inner layer, because a laser stops at the next copper.
  through via        F.Cu->B.Cu, drill 0.200 mm, 1.60 mm deep, 8:1
                     standard mechanical capability (8:1 is the common ceiling;
                     0.20 is also the smallest mechanical drill in common use).
  buried/blind HDI   0.100 mm drill spanning a MIDDLE dielectric stack

The third class is where a board usually becomes unbuildable. A laser microvia
is *sequential-lamination only*: each laser step adds a dielectric layer, so a
via from In1.Cu to In2.Cu at 0.10 mm cannot be lasered (it is not on the
surface) and cannot be drilled mechanically (0.10 mm is below mechanical
capability, and 0.10 mm through 0.20 mm of resin is 2:1 in a hole that a bit
that size cannot clear). Real HDI boards that need a buried interconnect either
use a larger drill or accept the extra lamination cycle at much higher cost.

So the test is a classification, not a number: a 0.100 mm drill is legal ONLY
when its span is exactly one outer dielectric. Anything else at 0.100 mm is
reported with its depth and aspect ratio so the fix is obvious.
"""
import io
import sys

import pcbnew

# Depth of each copper layer from the top surface, in mm, from the stackup
# (dielectrics 0.100 / 0.200 / 0.200 / 0.320 / 0.200 / 0.200 / 0.100).
LAYER_Z = {
    pcbnew.F_Cu: 0.000,
    pcbnew.In1_Cu: 0.135,
    pcbnew.In2_Cu: 0.370,
    pcbnew.In3_Cu: 0.605,
    pcbnew.In4_Cu: 0.960,
    pcbnew.In5_Cu: 1.195,
    pcbnew.In6_Cu: 1.430,
    pcbnew.B_Cu: 1.565,
}

LASER_DRILL = 0.100
LASER_DEPTH_MAX = 0.14      # one 0.10 mm prepreg plus copper foil tolerance
MIN_AESPECT_OK = 8.0        # mechanical ceiling
TOP_LAYERS = (pcbnew.F_Cu,)
BOTTOM_LAYERS = (pcbnew.B_Cu,)


def classify(top, bot, drill):
    """Return (kind, ok, why)."""
    depth = abs(LAYER_Z[bot] - LAYER_Z[top])
    aspect = depth / drill if drill > 0 else 999.0

    if drill >= 0.19 and top in TOP_LAYERS and bot in BOTTOM_LAYERS:
        if aspect <= MIN_AESPECT_OK:
            return "through", True, "8:1 mechanical"
        return "through", False, "%.1f:1 exceeds the 8:1 ceiling" % aspect

    if abs(drill - LASER_DRILL) < 0.001:
        outer_span = (top in TOP_LAYERS and bot == pcbnew.In1_Cu) or \
                     (bot in BOTTOM_LAYERS and top == pcbnew.In6_Cu)
        if outer_span and depth <= LASER_DEPTH_MAX:
            return "laser", True, "outer laser, one dielectric"
        return ("buried",
                False,
                "0.100 mm drill over %.3f mm (%.1f:1) is neither a laser "
                "(needs a surface) nor a mechanical hole" % (depth, aspect))

    # Anything else: judge purely on aspect.
    if aspect <= MIN_AESPECT_OK and drill >= 0.15:
        return "other", True, "%.1f:1 within capability" % aspect
    return "other", False, "%.2f mm drill over %.3f mm = %.1f:1" % (
        drill, depth, aspect)


def main(argv):
    path = argv[1] if len(argv) > 1 else \
        "kicad/small-board/small-board.kicad_pcb"
    board = pcbnew.LoadBoard(path)

    groups = {}
    bad = []
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        v = t
        top = v.TopLayer()
        bot = v.BottomLayer()
        drill = pcbnew.ToMM(v.GetDrillValue())
        kind, ok, why = classify(top, bot, drill)
        key = (board.GetLayerName(top), board.GetLayerName(bot),
               round(drill, 3), round(pcbnew.ToMM(v.GetWidth(top)), 3))
        g = groups.setdefault(key, {"n": 0, "kind": kind, "ok": ok,
                                    "why": why, "vias": []})
        g["n"] += 1
        if not ok:
            g["vias"].append(v)
            bad.append((key, v, why))

    print("%-9s %-9s %6s %6s %6s  %s" %
          ("top", "bottom", "drill", "width", "count", "verdict"))
    for key in sorted(groups, key=lambda k: (not groups[k]["ok"],
                                             -groups[k]["n"])):
        g = groups[key]
        print("%-9s %-9s %6.3f %6.3f %6d  %s %s" %
              (key[0], key[1], key[2], key[3], g["n"],
               "OK " if g["ok"] else "BAD", g["kind"]))
        if not g["ok"]:
            print("%38s%s" % ("", g["why"]))

    total = sum(g["n"] for g in groups.values())
    print("\nvias %d, illegal %d" % (total, len(bad)))
    if bad:
        print("\nFAIL: %d via(s) cannot be fabricated" % len(bad))
        # Where do they sit? That decides whether a fix is possible.
        by_net = {}
        for (key, v, _why) in bad:
            n = v.GetNetname() or "<no net>"
            by_net[n] = by_net.get(n, 0) + 1
        print("by net: %s" % ", ".join(
            "%s %d" % (k, c) for k, c in
            sorted(by_net.items(), key=lambda kv: -kv[1])[:12]))
        return 1
    print("PASS: every via is in a fabricable class")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))