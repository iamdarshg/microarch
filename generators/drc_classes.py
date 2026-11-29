"""Measure what remains, class by class, so the report quotes facts.

WHY THIS EXISTS. The number "1015 violations" is not a quality statement: some
classes are real copper defects, some are consequences of not being fully
routed, and one is a kicad-cli artefact that no change to the board can fix. A
report that lists the total without the split is how a reader is misled, and a
work queue built on the total is how effort gets wasted on the wrong item - this
project has already had six hours spent on two classes that were artefacts.

Classifies every violation in a DRC report as:
  FAB      a fabrication or assembly defect that must be fixed before release
  ROUTING  disappears when the net is routed; not a defect in what exists
  COSMETIC silkscreen, and one rule that is a documented kicad-cli limitation
and prints the counts plus one example of each.

    python -X utf8 generators/drc_classes.py [report]
"""

import re
import sys
from collections import Counter, OrderedDict

CLASS = OrderedDict([
    # rule                              bucket    why
    ("shorting_items", ("FAB", "two nets touching - never shippable")),
    ("clearance", ("FAB", "copper closer than the process floor")),
    ("hole_clearance", ("FAB", "drilled hole too near copper")),
    ("hole_to_hole", ("FAB", "two drilled holes too near each other")),
    ("annular_width", ("FAB", "via ring thinner than the fab can hold")),
    ("via_diameter", ("FAB", "via smaller than the process minimum")),
    ("tracks_crossing", ("FAB", "two tracks crossing on one layer")),
    ("copper_edge_clearance", ("FAB", "copper too near the board edge")),
    ("solder_mask_bridge", ("FAB", "one mask aperture bridges two nets")),
    ("starved_thermal", ("FAB", "zone spoke too thin to solder reliably")),
    ("unconnected_items", ("ROUTING", "no copper between two pads of a net")),
    ("track_dangling", ("ROUTING", "a track end reaches nothing (yet)")),
    ("via_dangling", ("ROUTING", "a via is joined on one layer only (yet)")),
    ("holes_co_located", ("ROUTING", "two drills at one point, stackup vias")),
    # ISOLATED COPPER became a real bucket when the incremental placer started
    # landing parts inside a GND pour: refilling the zones then leaves the old
    # fill fragment as copper attached to nothing. It is FAB, not ROUTING: it
    # is copper that exists and connects nothing, and a fab would etch it.
    ("isolated_copper", ("FAB", "copper island attached to nothing")),
    ("copper_sliver", ("FAB", "copper sliver thinner than the process")),
    ("silk_overlap", ("COSMETIC", "silkscreen overlaps silkscreen")),
    ("silk_over_copper", ("COSMETIC", "silkscreen over a pad")),
    ("silk_edge_clearance", ("COSMETIC", "silkscreen near the board edge")),
    ("lib_symbol_issues", ("COSMETIC", "kicad-cli ignores the project tables")),
    ("missing_unit", ("COSMETIC", "unit of a multi-unit part on another sheet")),
    ("footprint_link_issues", ("COSMETIC", "kicad-cli ignores the project tables")),
])


def main(argv):
    path = argv[0] if argv else r"work/fc7.rpt"
    L = open(path, encoding="utf-8", errors="replace").read().splitlines()
    counts = Counter()
    examples = {}
    for i, ln in enumerate(L):
        m = re.match(r"^\[([a-z_]+)\]", ln)
        if not m:
            continue
        rule = m.group(1)
        counts[rule] += 1
        if rule not in examples:
            body = [L[j].strip() for j in range(i + 1, min(i + 5, len(L)))
                    if L[j].startswith("    @(")]
            examples[rule] = (ln[:110], body[:2])

    buckets = Counter()
    total = sum(counts.values())
    print("%s: %d violation(s)" % (path, total))
    for rule, n in counts.most_common():
        bucket, why = CLASS.get(rule, ("UNCLASSIFIED", "not catalogued yet"))
        buckets[bucket] += n
        print("  %-22s %4d  %-10s %s" % (rule, n, bucket, why))
    print()
    for b in ("FAB", "ROUTING", "COSMETIC", "UNCLASSIFIED"):
        if buckets[b]:
            print("  %-12s %4d" % (b, buckets[b]))
    print("\nexamples of the FAB bucket:")
    for rule, n in counts.most_common():
        bucket, _why = CLASS.get(rule, ("UNCLASSIFIED", ""))
        if bucket != "FAB":
            continue
        head, body = examples[rule]
        print("  %s" % head)
        for b in body:
            print("      %s" % b[:120])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))