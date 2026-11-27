"""List all label texts by kind in a .kicad_sch (multi-line tolerant)."""
import re
import sys
import collections

path = sys.argv[1]
text = open(path, encoding='utf-8').read()

found = collections.defaultdict(list)
for m in re.finditer(r'\((label|global_label|hierarchical_label)\s+"([^"]*)"',
                     text):
    found[m.group(2)].append(m.group(1))

print("DISTINCT LABELLED NAMES: %d" % len(found))
for n in sorted(found):
    kinds = sorted(set(found[n]))
    print("  %-20s %-28s x%d" % (n, ",".join(kinds), len(found[n])))

dup = {n: v for n, v in found.items() if len(set(v)) > 1}
print("\nSAME NAME, BOTH LOCAL AND GLOBAL (%d):" % len(dup))
for n, v in dup.items():
    print("  %-20s %s" % (n, v))