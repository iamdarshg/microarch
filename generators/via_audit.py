"""Ground truth for via objects: read the board TEXT, do not ask pcbnew.

WHY NOT USE pcbnew

`pcbnew.LoadBoard` on this 2.6 MB board with 423 vias and 294 footprints takes
minutes and sometimes never returns (a previous run of the same diagnostic had to
be killed after 5 minutes at 92 MB RSS). For reading a handful of numeric fields
the board file is already the authority, and the sexpr is exactly what KiCad will
reload. So: parse.

Confirmed bug this file was written to catch: `via_in_pad.py` called
`SetLayerPair(F.Cu, In1.Cu)` and then `SetViaType(VIATYPE_MICROVIA)`, and every
via came out as `(layers "F.Cu" "B.Cu")` -- a full-stack microvia, which DRC
reports as `annular_width 0.05 < 0.10` and `via_diameter 0.20 < 0.30` because a
through-barrel must satisfy the through rules, not the microvia rules.

Usage:
    python -X utf8 generators/via_audit.py [board.kicad_pcb]
"""
import io
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    with io.open(pcb, encoding="utf-8", errors="replace") as fh:
        text = fh.read()

    spans = Counter()
    kinds = Counter()
    sizes = Counter()
    drills = Counter()
    for m in re.finditer(r"\(via\s+(\w+)\s*(.*?)\n\t\)", text, re.S):
        kind = m.group(1)
        body = m.group(2)
        kinds[kind] += 1
        lay = re.search(r'\(layers\s+"([^"]+)"\s+"([^"]+)"\)', body)
        spans["%s -> %s" % (lay.group(1), lay.group(2)) if lay else "?"] += 1
        sz = re.search(r"\(size\s+([\d.]+)\)", body)
        if sz:
            sizes[sz.group(1)] += 1
        dr = re.search(r"\(drill\s+([\d.]+)\)", body)
        if dr:
            drills[dr.group(1)] += 1

    total = sum(kinds.values())
    print("%s: %d vias" % (os.path.basename(pcb), total))
    print("  kinds:", dict(kinds))
    print("  sizes:", dict(sizes))
    print("  drills:", dict(drills))
    print("  spans:")
    for k, v in spans.most_common():
        flag = ""
        if k == "F.Cu -> B.Cu" and kinds.get("micro"):
            flag = "  <-- FULL-STACK microvia, invalid"
        elif k.startswith("B.Cu -> "):
            flag = "  (back-side part: must end at In6.Cu)"
        print("    %-16s %5d%s" % (k, v, flag))
    bad = spans.get("F.Cu -> B.Cu", 0)
    # A back-side part's microvia goes B.Cu -> In6.Cu. If it instead goes
    # B.Cu -> In1.Cu it crosses the whole core in one microvia, which no
    # fabricator can make and which DRC will judge as a through via.
    bad_back = sum(v for k, v in spans.items()
                   if k.startswith("B.Cu -> ") and k != "B.Cu -> In6.Cu")
    if kinds.get("micro") and bad:
        print("\nFAIL: %d microvias span the whole stack; a microvia must end at "
              "the first inner layer it reaches" % bad)
        return 1
    if kinds.get("micro") and bad_back:
        print("\nFAIL: %d back-side microvias do not end at In6.Cu" % bad_back)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))