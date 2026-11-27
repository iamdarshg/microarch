"""Bounds check for a .kicad_sch, ignoring the embedded lib_symbols definitions.

lib_symbols holds symbol-local geometry (negative coords, origin-centred) which
is not on the page at all. Only top-level items -- symbol instances, wires,
labels, junctions, no-connects -- have page coordinates.
"""
import re
import sys


def strip_lib_symbols(text):
    """Remove the top-level (lib_symbols ...) block by paren matching."""
    i = text.find("(lib_symbols")
    if i < 0:
        return text
    depth = 0
    j = i
    while j < len(text):
        c = text[j]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[:i] + text[j + 1:]
        j += 1
    return text[:i]


path = sys.argv[1]
raw = open(path, encoding='utf-8').read()
body = strip_lib_symbols(raw)
print("%s: stripped %d chars of lib_symbols" % (path, len(raw) - len(body)))

PAGE_W, PAGE_H = 594.0, 420.0
LO_X, HI_X, LO_Y, HI_Y = 20.0, 570.0, 20.0, 400.0

pts = []
for m in re.finditer(r'\(at ([\d.\-]+) ([\d.\-]+)', body):
    pts.append((float(m.group(1)), float(m.group(2))))

print("  page objects: %d" % len(pts))
if not pts:
    sys.exit()
print("  x %.2f .. %.2f   y %.2f .. %.2f"
      % (min(p[0] for p in pts), max(p[0] for p in pts),
         min(p[1] for p in pts), max(p[1] for p in pts)))

out = [p for p in pts if not (LO_X <= p[0] <= HI_X and LO_Y <= p[1] <= HI_Y)]
print("  OUTSIDE usable 20..570 x 20..400: %d" % len(out))
for p in out[:25]:
    print("     (%.2f, %.2f)" % p)

beyond = [p for p in pts if not (0 <= p[0] <= PAGE_W and 0 <= p[1] <= PAGE_H)]
print("  BEYOND page 594x420: %d" % len(beyond))
for p in beyond[:25]:
    print("     (%.2f, %.2f)" % p)