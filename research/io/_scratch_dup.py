"""Find duplicate (ref, unit) instances across the whole project."""
import re
import sys
import glob
import collections

root = sys.argv[1] if len(sys.argv) > 1 else "kicad/small-board"
files = sorted(glob.glob(root + "/*.kicad_sch"))
print("sheets:", len(files))

occ = collections.defaultdict(list)
for f in files:
    text = open(f, encoding="utf-8").read()
    # each symbol instance block: (symbol (lib_id "...") ... (property "Reference" "U1" ...) (unit 10)
    for m in re.finditer(r'\(lib_id "([^"]*)"\)', text):
        start = m.start()
        # take a generous window to find Reference property and unit
        win = text[start:start + 4000]
        ref = re.search(r'\(property "Reference" "([^"]*)"', win)
        unit = re.search(r'\(unit (\d+)\)', win)
        if not ref:
            continue
        r = ref.group(1)
        u = unit.group(1) if unit else "1"
        occ[(r, u)].append((f.rsplit("/", 1)[-1], m.group(1)))

print("\nMULTI-UNIT REFS (same ref, several units -- legal):")
byref = collections.defaultdict(set)
for (r, u) in occ:
    byref[r].add(u)
for r, us in sorted(byref.items()):
    if len(us) > 1:
        print("  %-6s units %s" % (r, sorted(us, key=int)))

print("\nDUPLICATE (ref, unit) PAIRS -- annotation error source:")
bad = 0
for (r, u), places in sorted(occ.items()):
    if len(places) > 1:
        same = len(set(p[0] for p in places)) < len(places)
        if same:
            bad += 1
            print("  %-6s unit %-3s x%d  %s" % (r, u, len(places), places))
print("  count:", bad)