"""Name the net a PWR_FLAG sits on, by matching labels within a radius.

Written because inline python containing regex quotes cannot survive PowerShell:
the `[^\"]` class is parsed as a .NET type argument and the whole command dies
before python runs. Every non-trivial query has to be a file.
"""
import io
import re
import sys

P = r"D:\CodeProjects\small-board\kicad\small-board\01_soc.kicad_sch"
QT = re.compile(r'\(global_label "([^"]+)"\s*\(at ([\d.]+) ([\d.]+)')
LB = re.compile(r'\(label "([^"]+)"\s*\(at ([\d.]+) ([\d.]+)')
WV = re.compile(r'\(wire \(pts \(xy ([\d.]+) ([\d.]+)\) \(xy ([\d.]+) ([\d.]+)\)')

X, Y, R = 115.57, 243.84, 8.0
s = io.open(P, encoding="utf-8").read()
print("labels within %.1f mm of the flag:" % R)
for rx in (QT, LB):
    for m in rx.finditer(s):
        x, y = float(m.group(2)), float(m.group(3))
        if abs(x - X) <= R and abs(y - Y) <= R:
            print("  %-18s at %.2f %.2f" % (m.group(1), x, y))
print("wires with an endpoint near the flag:")
for m in WV.finditer(s):
    x1, y1, x2, y2 = [float(v) for v in m.groups()]
    if (abs(x1 - X) < 3 and abs(y1 - Y) < 3) or (abs(x2 - X) < 3 and abs(y2 - Y) < 3):
        print("  (%.2f,%.2f) -> (%.2f,%.2f)" % (x1, y1, x2, y2))