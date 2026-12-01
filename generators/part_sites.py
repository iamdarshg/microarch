"""Compare the board's footprints against the schematic netlist by reference.

Purpose: find parts that are schematically present but have no physical site,
and parts on the board that the schematic does not know about. Both are silent
in DRC (a missing part is simply absent; an extra part has no net) and both
matter for an assembly order.
"""
import io
import re
import sys

import pcbnew

ROOT = r"D:\CodeProjects\small-board"
BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    ROOT + r"\kicad\small-board\small-board.kicad_pcb"
NET = ROOT + r"\work\root.net"

b = pcbnew.LoadBoard(BOARD)
board = {}
for f in b.GetFootprints():
    board[f.GetReference()] = f

s = io.open(NET, encoding="utf-8").read()
refs = set(re.findall(r'\(comp \(ref "([^"]+)"', s))
# Power symbols and flags are not physical; the netlist omits them already.
print("netlist components : %d" % len(refs))
print("board footprints   : %d" % len(board))

only_net = sorted(r for r in refs if r not in board)
only_board = sorted(r for r in board if r not in refs)
print("\nschematic-only (no physical site): %d" % len(only_net))
for r in only_net:
    print("   %s" % r)
print("\nboard-only (not in the schematic): %d" % len(only_board))
for r in only_board:
    print("   %s" % r)

# A part with no net at all is placed but electrically dead.
dead = []
for r, f in sorted(board.items()):
    nets = set()
    for p in f.Pads():
        if p.GetNetCode() > 0:
            nets.add(p.GetNetname())
    if not nets:
        dead.append((r, f.GetFPID().GetLibItemName()))
print("\nplaced but on NO net: %d" % len(dead))
for r, lib in dead:
    print("   %-8s %s" % (r, lib))