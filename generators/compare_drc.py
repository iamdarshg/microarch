"""Compare two KiCad DRC reports: totals and per-rule census side by side.

Exists because inline python with Windows paths keeps dying on a unicode escape
error ("truncated escape" on a backslash-U sequence) and because comparing
runs by eye is how a regression gets missed.

Usage: python compare_drc.py <a.rpt> <a-label> [<b.rpt> <b-label> ...]
"""
import collections
import re
import sys


def census(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"\*\* Found (\d+) DRC violations", text)
    total = int(m.group(1)) if m else -1
    u = re.search(r"\*\* Found (\d+) unconnected items", text)
    unconn = int(u.group(1)) if u else -1
    c = collections.Counter()
    for b in re.split(r"\n(?=\[)", text):
        mm = re.match(r"\[(\w+)\]", b)
        if mm:
            c[mm.group(1)] += 1
    return total, unconn, c


def main(argv):
    pairs = list(zip(argv[1::2], argv[2::2]))
    if not pairs:
        raise SystemExit(__doc__)
    rows = [(label,) + census(path) for path, label in pairs]

    print("%-34s %7s %12s" % ("report", "drc", "unconnected"))
    for label, total, unconn, _ in rows:
        print("%-34s %7d %12d" % (label, total, unconn))

    keys = sorted({k for _, _, _, c in rows for k in c})
    for k in keys:
        vals = [c.get(k, 0) for _, _, _, c in rows]
        if all(v == 0 for v in vals):
            continue
        print("  %-26s %s" % (k, "  ".join("%6d" % v for v in vals)))


if __name__ == "__main__":
    main(sys.argv)