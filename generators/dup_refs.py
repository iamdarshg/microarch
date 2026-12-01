"""Find duplicate references on the board.

pcbnew will happily hold two footprints with the same reference, and nothing
downstream complains: DRC checks geometry, the netlist is a separate file, and
a CPL built from the board would list the part twice and the assembly house
would ask which one to build. Counted after an incremental placement run that
took the board from 311 to 324 footprints while the schematic has 322.
"""
import collections
import sys

import pcbnew

BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"

b = pcbnew.LoadBoard(BOARD)
fps = list(b.GetFootprints())
by = collections.Counter(f.GetReference() for f in fps)

print("board footprints: %d   distinct references: %d" % (len(fps), len(by)))
dups = [(r, n) for r, n in by.items() if n > 1]
if not dups:
    print("no duplicate references")
for r, n in sorted(dups):
    print("\n%s appears %d times:" % (r, n))
    for f in fps:
        if f.GetReference() != r:
            continue
        p = f.GetPosition()
        print("   %-34s (%.3f, %.3f)  layer %-5s  lib %s"
              % (str(f.GetFPID().GetLibItemName()), p.x / 1e6, p.y / 1e6,
                 b.GetLayerName(f.GetLayer()), f.GetFPID().GetLibNickname()))