"""Break down DRC blocks by rule AND by the kind of item on each side.

Written because the rule census alone misled me: `silk_overlap` stayed at exactly
199 after removing 556 passive silk SHAPES, and the samples show why -- those
overlaps are between REFERENCE TEXT FIELDS, which are not `GraphicalItems()` and
so were never touched by the shape trim.

Note the report total: kicad-cli prints "Found N violations / M unconnected
items" where N EXCLUDES the M. So the real list is N + M blocks, and the number
to drive down is N.
"""
import collections
import re
import sys

BLOCK = re.compile(r"^\[(\w+)\]")
ITEM = re.compile(r"^\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): (.+)$")


def main():
    path = sys.argv[1]
    want = sys.argv[2] if len(sys.argv) > 2 else None
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()

    rules = collections.Counter()
    detail = collections.defaultdict(collections.Counter)
    cur = None
    items = []
    for ln in lines:
        m = BLOCK.match(ln)
        if m:
            cur = m.group(1)
            rules[cur] += 1
            items = []
            continue
        m = ITEM.match(ln)
        if m and cur:
            kind = m.group(3)
            if "Reference field" in kind:
                kind = "Reference field"
            elif "Value field" in kind:
                kind = "Value field"
            elif kind.startswith("Pad "):
                kind = "Pad"
            elif kind.startswith("Footprint "):
                kind = "Footprint"
            elif kind.startswith("Segment of"):
                kind = "Segment of " + kind.split()[-2] if len(kind.split()) > 2 else kind
            elif kind.startswith("Track"):
                kind = "Track"
            elif kind.startswith("Via"):
                kind = "Via"
            elif kind.startswith("Zone"):
                kind = "Zone"
            detail[cur][kind] += 1

    print("%-24s %6s" % ("rule", "blocks"))
    for k, v in rules.most_common():
        print("%-24s %6d" % (k, v))
    print("total blocks: %d" % sum(rules.values()))

    if want:
        print("\n--- %s: item kinds ---" % want)
        for k, v in detail[want].most_common(24):
            print("  %-34s %5d" % (k, v))


if __name__ == "__main__":
    main()