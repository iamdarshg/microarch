"""Are the router's shorts caused by the pads its writer dropped?

Why: copperline's KiCad writer emits a file with no netless pads at all (256 -> 0,
issue #65). If the router's search also treated those pads as absent, its tracks
would run straight over real copper and the resulting board would short -- while
the report still says `input_legal true`. That is a specific, checkable claim, so
it should be checked rather than asserted.

Method: take the DRC shorting rows on the transplanted board, resolve each item's
position, and ask whether a position falls inside the copper box of any pad that
carries NO net on the true board. Those are exactly the pads the writer dropped.

Usage: short_vs_netless.py <trueboard.kicad_pcb> <drc.json>
"""
import json
import sys

import pcbnew

board_path, drc_path = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(board_path)

# Copper boxes of every netless pad: the population the writer drops.
netless = []
for fp in board.GetFootprints():
    ref = str(fp.GetReference())
    for p in fp.Pads():
        if p.GetNetCode() <= 0:
            b = p.GetBoundingBox()
            netless.append((ref, p.GetNumber(),
                            b.GetLeft() / 1e6, b.GetTop() / 1e6,
                            b.GetRight() / 1e6, b.GetBottom() / 1e6))
print("netless pads on the true board: %d" % len(netless))

rep = json.load(open(drc_path, encoding="utf-8"))
shorts = [v for v in rep.get("violations", []) if v.get("type") == "shorting_items"]
print("shorting rows: %d" % len(shorts))

hits = 0
owners = {}
checked = 0
for v in shorts:
    for it in v.get("items", []):
        pos = it.get("pos") or {}
        x, y = pos.get("x"), pos.get("y")
        if x is None or y is None:
            continue
        checked += 1
        for ref, num, x0, y0, x1, y1 in netless:
            if x0 <= x <= x1 and y0 <= y <= y1:
                hits += 1
                owners[ref] = owners.get(ref, 0) + 1
                break

print("items with a position: %d" % checked)
print("items sitting inside a DROPPED netless pad: %d" % hits)
for ref, c in sorted(owners.items(), key=lambda kv: -kv[1]):
    print("   %-8s %d" % (ref, c))