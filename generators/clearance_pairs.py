"""Group DRC clearance violations by the PAIR OF NET NAMES involved.

The rule census says "clearance 368" and stops there, which says nothing about
whether those are 368 real defects or one systematic mistake repeated. Grouping
by net pair answers that: a single repeated pair is a layout decision, a long
tail of distinct pairs is real congestion.

    python -X utf8 generators/clearance_pairs.py <drc.json> [--rule clearance]
                                                 [--limit 25]
"""
import json
import re
import sys


def nets_of(desc):
    return tuple(sorted(set(re.findall(r"\[([^\]]+)\]", desc or ""))))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    rule = "clearance"
    limit = 25
    for i, a in enumerate(argv):
        if a == "--rule" and i + 1 < len(argv):
            rule = argv[i + 1]
        if a == "--limit" and i + 1 < len(argv):
            limit = int(argv[i + 1])
    with open(argv[1], "r", encoding="utf-8") as f:
        d = json.load(f)
    groups = {}
    for v in d.get("violations", []):
        if v.get("type") != rule:
            continue
        items = v.get("items", [])
        pair = nets_of(" ".join(it.get("description", "") for it in items))
        kinds = " | ".join(sorted(set(
            (it.get("description", "") or "").split(" ")[0]
            for it in items)))
        key = (pair, kinds)
        g = groups.setdefault(key, {"n": 0, "why": v.get("description", "")})
        g["n"] += 1
    total = sum(g["n"] for g in groups.values())
    print("%s: %d violations in %d distinct (net pair, item kinds) groups"
          % (rule, total, len(groups)))
    for (pair, kinds), g in sorted(groups.items(),
                                   key=lambda kv: -kv[1]["n"])[:limit]:
        print("  %4d  %-42s  %s" % (
            g["n"], " / ".join(pair) or "(no net)", kinds))
        if g["why"]:
            print("        %s" % g["why"][:110])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
