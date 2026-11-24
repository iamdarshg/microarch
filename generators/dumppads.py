"""Dump pads with coordinates, so a duplicate pad number can be judged.

easyeda2kicad sometimes splits the exposed pad of a VQFN into several pads and
reuses a lead number for them. If those extras sit in the middle of the body
they are the thermal pad; if they sit on the lead ring, the land pattern has a
real numbering defect and the schematic would silently disagree with the fab
data.
"""
import glob
import io
import re
import sys

PAD = re.compile(
    r'\(pad "?([^"\s()]+)"?\s+(\w+)\s+(\w+)\s*\(at ([-\d.]+) ([-\d.]+)'
    r'(?: ([-\d.]+))?\)\s*\(size ([-\d.]+) ([-\d.]+)\)')

for pat in sys.argv[1:]:
    print("==", pat)
    for f in sorted(glob.glob(pat)):
        s = io.open(f, encoding="utf-8").read()
        rows = []
        for m in PAD.finditer(s):
            num, kind, shape, x, y, rot, w, h = m.groups()
            rows.append((float(x), float(y), num, kind, shape, float(w), float(h)))
        print("  ", f.split("\\")[-1], "pads=%d" % len(rows))
        for x, y, num, kind, shape, w, h in sorted(rows, key=lambda r: -r[1]):
            print("     %-4s %-4s %-7s at %7.3f,%7.3f  %5.3f x %5.3f"
                  % (num, kind, shape, x, y, w, h))
