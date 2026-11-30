"""Name the nets involved in every shorting item, and group by net pair.

WHY: kicad-cli caps each rule at 199 markers, so "shorting_items 199" says
nothing about how many shorts exist or which nets are involved. This reads the
JSON report (the complete one) and prints every distinct shorted net pair with a
count, so the fix targets a cause instead of a symptom.

Usage:
  python -X utf8 generators/short_pairs.py <drc.json> [--only DSI]
"""
import collections
import json
import sys


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    only = ""
    if "--only" in argv:
        only = argv[argv.index("--only") + 1]

    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)

    pairs = collections.Counter()
    layers = collections.Counter()
    for v in doc.get("violations", []):
        if v.get("type") != "shorting_items":
            continue
        nets = []
        for it in v.get("items", []):
            d = it.get("description", "")
            nets.append(d)
        key = " || ".join(sorted(nets))
        if only and only.lower() not in key.lower():
            continue
        pairs[key] += 1
        layers[v.get("layer", "?")] += 1

    print("distinct shorted combinations: %d" % len(pairs))
    for key, n in pairs.most_common(40):
        print("  %3d  %s" % (n, key[:170]))
    if layers:
        print("by layer:")
        for k, n in layers.most_common():
            print("  %3d  %s" % (n, k))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))