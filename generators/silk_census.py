"""Report what is on the silkscreen layers and how the reference text is sized.

Written because `silk_overlap` (199) is the largest non-unconnected DRC block and
the 3D render shows designators stacked on each other, but reading the render
cannot tell silk from F.Fab -- both print light text. This counts per layer and
per text size so a fix targets the layer DRC actually checks.
"""
import collections

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"

b = pcbnew.LoadBoard(BOARD)
by_layer = collections.Counter()
sizes = collections.Counter()
fields = collections.Counter()
for f in b.GetFootprints():
    for t in (f.Reference(), f.Value()):
        if t.IsVisible():
            by_layer[pcbnew.LayerName(t.GetLayer())] += 1
            sizes[(pcbnew.LayerName(t.GetLayer()),
                   round(t.GetTextSize().x / MM, 3))] += 1
            fields[t.GetLayer()] += 1
    for it in f.GraphicalItems():
        by_layer[pcbnew.LayerName(it.GetLayer())] += 1

print("visible text/graphics items per layer:")
for k, v in by_layer.most_common():
    print("  %-16s %d" % (k, v))
print("visible field text by size:")
for (lay, sz), v in sorted(sizes.items()):
    print("  %-16s %.3f mm  x%d" % (lay, sz, v))
print("reference fields on silk: %d"
      % (fields[pcbnew.F_SilkS] + fields[pcbnew.B_SilkS]))
print("reference fields on fab : %d"
      % (fields[pcbnew.F_Fab] + fields[pcbnew.B_Fab]))