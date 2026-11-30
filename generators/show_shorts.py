"""Print the geometry of every DRC shorting item, not just the net names.

short_pairs.py answers "which nets" and that was enough to prove the 199 shorts
were all my own lanes. It is not enough to fix them: two tracks shorting on the
same layer could be anywhere along either one, and the fix differs completely
depending on whether the collision is at a via, at a landing jog, or along a
horizontal run. This prints the item positions DRC reports, so the coordinates
can be compared against the router's own plan.

Usage:
  python -X utf8 generators/show_shorts.py <drc.json> [--limit N]
"""
import json
import sys


def items(node, acc):
    """Collect every violation, whatever shape the schema wraps it in."""
    if isinstance(node, dict):
        if node.get("type") == "shorting_items":
            acc.append(node)
        for v in node.values():
            items(v, acc)
    elif isinstance(node, list):
        for v in node:
            items(v, acc)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    limit = 12
    if "--limit" in argv:
        limit = int(argv[argv.index("--limit") + 1])
    with open(argv[0], "rb") as f:
        data = json.loads(f.read().decode("utf-8-sig"))
    acc = []
    items(data, acc)
    print("shorting items: %d" % len(acc))
    for v in acc[:limit]:
        print("-" * 70)
        for it in v.get("items", []):
            d = it.get("description", "")
            pos = it.get("pos", {})
            xy = ""
            if isinstance(pos, dict) and "x" in pos:
                xy = "(%.3f, %.3f)" % (pos["x"], pos["y"])
            print("  %-58s %s" % (d[:58], xy))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))