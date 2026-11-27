"""Find cross-file duplicate (ref, unit) instances -- the annotation-error source."""
import re
import glob
import collections

occ = collections.defaultdict(list)
for f in sorted(glob.glob('kicad/small-board/*.kicad_sch')):
    t = open(f, encoding='utf-8').read()
    for m in re.finditer(r'\(lib_id "([^"]*)"\)', t):
        win = t[m.start():m.start() + 4000]
        r = re.search(r'\(property "Reference" "([^"]*)"', win)
        u = re.search(r'\(unit (\d+)\)', win)
        if r:
            occ[(r.group(1), u.group(1) if u else '1')].append(
                f.rsplit('/', 1)[-1])

print("CROSS-FILE DUPLICATE (ref, unit):")
n = 0
for k, v in sorted(occ.items()):
    if k[0].startswith("#"):
        continue
    if len(set(v)) > 1:
        n += 1
        print("  ref %-6s unit %-3s -> %s" % (k[0], k[1], sorted(set(v))))
print("count:", n)