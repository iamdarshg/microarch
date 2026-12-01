"""ERC census from kicad-cli's erc.v1 JSON.

The JSON nests violations under each sheet, unlike the DRC report which has a
top-level "violations" list -- reading the wrong shape raises KeyError and
looks like "no violations".

    python -X utf8 generators/erc_census.py work/erc_final.json [--detail RULE]
"""
import collections
import json
import sys


def load(p):
    d = json.load(open(p, encoding="utf-8"))
    out = []
    for sh in d.get("sheets", []):
        for v in sh.get("violations", []):
            v = dict(v)
            v["_sheet"] = sh.get("path", "?")
            out.append(v)
    return out


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    vs = load(argv[0])
    detail = None
    if "--detail" in argv:
        detail = argv[argv.index("--detail") + 1]

    by_rule = collections.Counter(v["type"] for v in vs)
    by_sev = collections.Counter((v.get("severity") or "?").lower() for v in vs)
    print("%s: %d violation(s)" % (argv[0], len(vs)))
    print("  severity: " + ", ".join("%s %d" % kv for kv in by_sev.most_common()))
    print("  by rule:")
    for k, n in by_rule.most_common():
        print("    %-30s %4d" % (k, n))

    if detail:
        print("\nexamples of %s:" % detail)
        shown = 0
        for v in vs:
            if v["type"] != detail:
                continue
            print("  - " + (v.get("description") or "")[:150])
            for it in v.get("items", [])[:2]:
                print("      %s" % (it.get("description") or "")[:130])
            shown += 1
            if shown >= 8:
                break


if __name__ == "__main__":
    main(sys.argv[1:])