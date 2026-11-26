"""Histogram every via on a board: diameter x drill x type x span x net, and
detect co-located duplicates by position.

WHY. DRC said a merged board has 199 `via_diameter` (0.2 mm through vias against
a 0.5 mm minimum), 199 `holes_co_located` and 199 `shorting_items`, while the
board it was merged onto had 6 / 15 / 82. Three counts of the same magnitude is
either three defects or one defect counted three ways, and the difference
matters: one defect means one fix.

`PCB_VIA::GetWidth()` NEEDS a layer argument on this pcbnew build -- calling it
without one trips a modal assert and the process HANGS rather than raising.
Always pass `list(v.GetLayerSet().Seq())[0]`.

Usage: python -X utf8 generators\\via_hist.py <board.kicad_pcb> [--dups N]
"""
import sys
from collections import Counter, defaultdict

import pcbnew

MM = 1000000.0


def main(argv):
    if not argv:
        print("usage: via_hist.py <board.kicad_pcb> [--dups N]")
        return 2
    b = pcbnew.LoadBoard(argv[0])
    show = 8
    if "--dups" in argv:
        show = int(argv[argv.index("--dups") + 1])

    by_kind = Counter()
    by_dia = Counter()
    by_span = Counter()
    by_net = Counter()
    at = defaultdict(list)  # (x, y) -> [(net, dia, drill, span, kind)]

    for t in b.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        ls = list(t.GetLayerSet().Seq())
        dia = t.GetWidth(ls[0]) / MM
        drill = t.GetDrillValue() / MM
        span = "%s-%s" % (b.GetLayerName(ls[0]), b.GetLayerName(ls[-1]))
        kind = {pcbnew.VIATYPE_THROUGH: "thru",
                pcbnew.VIATYPE_MICROVIA: "micro",
                pcbnew.VIATYPE_BLIND_BURIED: "blind"}.get(t.GetViaType(), "?")
        by_kind[kind] += 1
        by_dia["%.3f" % dia] += 1
        by_span[span] += 1
        by_net[t.GetNetname() or "<no net>"] += 1
        p = t.GetPosition()
        at[(round(p.x / MM, 3), round(p.y / MM, 3))].append(
            (t.GetNetname() or "<no net>", dia, drill, span, kind))

    total = sum(by_kind.values())
    print("%s: %d vias" % (argv[0].split("\\")[-1], total))
    print("kind: %s" % dict(by_kind))
    print("diameter (mm): %s" % dict(sorted(by_dia.items())))
    print("span: %s" % dict(by_span))
    print("top nets: %s" % dict(by_net.most_common(6)))

    dup = {k: v for k, v in at.items() if len(v) > 1}
    print("co-located positions: %d (occupying %d vias)"
          % (len(dup), sum(len(v) for v in dup.values())))
    same_net = sum(1 for v in dup.values() if len({e[0] for e in v}) == 1)
    print("  of which all-one-net: %d, mixed-net: %d"
          % (same_net, len(dup) - same_net))
    for k, v in sorted(dup.items())[:show]:
        print("  %s: %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))