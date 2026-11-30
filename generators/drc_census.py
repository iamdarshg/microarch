"""Rule census for a kicad-cli DRC JSON report.

WHY NOT `erc_summary.py`: that tool parses an ERC *text* report and looks for a
"Found N violations" summary line, so on a DRC JSON it reports "no summary
line" and nothing else. The census here counts the JSON's own violation records
by rule, which is the only figure worth quoting -- kicad-cli caps each rule at
199 markers, so the printed total is a floor, never a quality number.

    python -X utf8 generators/drc_census.py work/drc.json [rule ...]
"""
import json
import sys


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    with open(argv[1], "rb") as f:
        d = json.load(f)
    rows = []
    for v in d.get("violations", []):
        rows.append(v.get("type", "?"))
    c = {}
    for r in rows:
        c[r] = c.get(r, 0) + 1
    print("%d violations in %s" % (len(rows), argv[1]))
    want = set(argv[2:])
    for k in sorted(c, key=lambda s: (-c[s], s)):
        if want and k not in want:
            continue
        print("  %-30s %4d" % (k, c[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))