"""Diff two DRC JSON reports by rule and list the violations unique to one.

Reason: comparing rule COUNTS across two runs is how "5 lanes added, and the
only delta is +4 clearance" was noticed, but a count cannot say whether those 4
involve the new copper or are the same violations renamed. This prints the
violations present in B that are absent from A, matched on their normalised item
descriptions, so "new" means genuinely new.

Usage:
  python -X utf8 generators/drc_diff.py <a.json> <b.json> [--rule clearance]
"""
import json
import sys


def collect(node, acc):
    if isinstance(node, dict):
        if node.get("type") and node.get("severity") != "exclusion":
            items = []
            for it in node.get("items", []):
                d = it.get("description", "")
                p = it.get("pos", {})
                xy = ""
                if isinstance(p, dict) and "x" in p:
                    xy = "(%.3f,%.3f)" % (p["x"], p["y"])
                items.append(d + xy)
            acc.append((node["type"], tuple(items)))
        for v in node.values():
            collect(v, acc)
    elif isinstance(node, list):
        for v in node:
            collect(v, acc)


def load(path):
    with open(path, "rb") as f:
        d = json.loads(f.read().decode("utf-8-sig"))
    acc = []
    collect(d, acc)
    return acc


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    only = None
    if "--rule" in argv:
        only = argv[argv.index("--rule") + 1]
    A, B = load(argv[0]), load(argv[1])
    from collections import Counter
    ca, cb = Counter(A), Counter(B)
    new = cb - ca
    gone = ca - cb
    total = 0
    for (rule, items), n in sorted(new.items(), key=lambda x: -x[1]):
        if only and rule != only:
            continue
        for _ in range(n):
            total += 1
            print("NEW  %-22s %s" % (rule, " || ".join(items)))
    print("new violations: %d" % total)
    removed = sum((ca - cb).values())
    if removed:
        print("removed violations: %d" % removed)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))