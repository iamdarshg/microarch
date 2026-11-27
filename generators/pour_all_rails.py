"""Pour every remaining rail onto an inner layer, ordered by pad count.

WHY THIS AND NOT ONE RAIL PER LAYER. An earlier experiment concluded "one rail
per inner layer" because a multi-rail-per-layer attempt shredded itself - In3
VCC_DDR reached 1008.6 mm2 while VTT on the same layer got 0.5 mm2. The cause
was not sharing a layer; it was that every zone covered the WHOLE BOARD (these
rails are distributed, so every pad bbox is the board) and all zones had the
same priority, so the filler ran in insertion order and each later zone received
only what the earlier one left.

Two measured changes make sharing work:

  1. CLAMP each zone to its own pad bbox + MARGIN, so two rails on one layer
     claim different rectangles and only overlap where the board really is dense.
  2. ORDER BY PAD COUNT, descending: the biggest rail gets the highest priority,
     so the rail with the most to lose is the one that survives the overlap.
     Equal priority is what made the earlier attempt order-dependent.

Proof on this board: VTT + VCC3V3_SYS on In1.Cu gave VTT 643.6 mm2 and
VCC3V3_SYS 487.5 mm2, with VCC3V3_SYS connectivity 10 -> 21 pads and VTT
unchanged at 9. Isolated pads 603 -> 593, open links 877 -> 868.

Order is fixed by pad count so the result is reproducible, not search-dependent.

    python -X utf8 generators/pour_all_rails.py [board] [--dry] [--limit N]
"""

import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pour_one  # noqa: E402  (shares the zone + via code so sizes cannot drift)

MM = 1000000.0
# Only the inner signal layers: In2/In5 are the ground return planes (the whole
# reason this stackup is 8 layers) and must stay solid.
CANDIDATE_LAYERS = ("In1.Cu", "In3.Cu", "In4.Cu", "In6.Cu")

# Rails worth pouring: two or more pads, power distribution, still incomplete.
# GND is deliberately absent - it is already poured on four layers.
RAILS = ("VCC3V3_SYS", "VCC_1V8", "VDD_LOGIC", "VSYS", "DDR_VREF",
         "WIFI_VBAT", "VBUS_C", "VBAT", "VDD_CPU", "VCCA_1V8", "VDD_GPU",
         "VDD_NPU", "VCCIO1", "VCCIO2", "VCCIO3", "VCCIO4", "VDDA_0V9")


def pad_count(b, net):
    return sum(1 for fp in b.GetFootprints() for p in fp.Pads()
               if p.GetNetname() == net)


def load(b):
    """Filled copper area already on each candidate layer, mm^2.

    The first version of this function picked the layer where a rail already had
    the most vias, and every single rail therefore chose In1.Cu - which is how you
    pour sixteen rails onto one layer. Balancing by existing area is the rule that
    matches the physics: two rails may share a layer, but they cannot both be
    large there.
    """
    area = {n: 0.0 for n in CANDIDATE_LAYERS}
    for z in b.Zones():
        for lid in z.GetLayerSet().Seq():
            name = b.GetLayerName(lid)
            if name in area:
                p = z.GetFilledPolysList(lid)
                if p.OutlineCount():
                    area[name] += p.Area() / 1e12
    return area


def best_layer(b, net):
    """Least-loaded candidate layer, so rails spread instead of stacking."""
    a = load(b)
    # keep a nail's layer if it already has a pour there (a zone is expensive to
    # abandon and two zones on one net/layer would be a duplicate)
    for lid in CANDIDATE_LAYERS:
        for z in b.Zones():
            if z.GetNetname() == net and b.GetLayerID(lid) in z.GetLayerSet().Seq():
                return lid
    return min(CANDIDATE_LAYERS, key=lambda n: a[n])


def main(argv):
    dry = "--dry" in argv
    limit = None
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")

    b = pcbnew.LoadBoard(path)

    work = [(pad_count(b, n), n) for n in RAILS]
    work = [(c, n) for c, n in work if c >= 2]
    work.sort(reverse=True)
    if limit:
        work = work[:limit]

    print("%s: %d rails worth pouring" % (os.path.basename(path), len(work)))

    if dry:
        b2 = pcbnew.LoadBoard(path)
        for c, n in work:
            print("   %-14s %3d pads -> %s" % (n, c, best_layer(b2, n)))
        return 0

    # Highest priority to the rail with the most pads. Pour_one.priority is a
    # module constant, so it is set per call here rather than passed through.
    for i, (count, net) in enumerate(work):
        # RELOAD before choosing: pour_one saves and reloads its own copy, so the
        # board object this loop holds would otherwise still show the pre-pour
        # zones and every rail would pick the same layer. That exact bug chose
        # In1.Cu for all sixteen rails on the first dry run.
        b = pcbnew.LoadBoard(path)
        layer = best_layer(b, net)
        pour_one.PRIORITY = 10 + len(work) - i
        print("   %-14s %3d pads -> %s (priority %d)"
              % (net, count, layer, pour_one.PRIORITY))
        pour_one.main([net, layer, path])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))