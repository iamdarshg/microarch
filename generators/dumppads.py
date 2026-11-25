"""Print a footprint's pad list, with duplicate-number analysis.

Needed because two very different footprints look alike in a pad count: a real
0.5 mm FPC connector has 30 signal pads plus 2 mechanical (shield) pads, while a
broken export can repeat numbers. `re.findall(r'\\(pad "', s)` also fails on
files easyeda2kicad writes with a tab-indented `(pad` at the start of a line, so
the scan is line-based.
"""
import re
import sys


def pads(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            m = re.match(r"\s*\(pad\s+\"?([^\s\")]+)\"?", ln)
            if m:
                out.append(m.group(1))
    return out


def main(argv):
    for p in argv[1:]:
        got = pads(p)
        uniq = sorted(set(got))
        print(p)
        print("  pads", len(got), "unique", len(uniq))
        dup = {n: got.count(n) for n in uniq if got.count(n) > 1}
        if dup:
            print("  duplicated numbers:", dup)
        print("  numbers:", ",".join(uniq))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
