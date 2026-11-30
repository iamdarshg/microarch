"""All free vertical spans per lane x, on In3 and In1, with no early return.

The previous helper returned the FIRST run longer than 2 mm instead of the best
one, so a 25 mm free run behind a short blocked gap was reported as a 4 mm run.
That is a measurement bug and it made In3 look blocked near U1 when it is not.

This prints every run of at least 1.0 mm, for both layers, so the shape of the
free space is visible instead of summarised away.
"""
import sys

sys.path.insert(0, "generators")

import pcbnew

import lane_channel as LC

MM = 1e6
MIN = int(1.0 * MM)
STEP = int(0.1 * MM)

b = pcbnew.LoadBoard(r"kicad\small-board\small-board.kicad_pcb")
g = LC.fill_grid(b)
lanes = LC.lane_ends(b)


def spans(g, L, x, y0, y1, allow):
    out, start = [], None
    y = y0
    while y <= y1:
        if g.free_v(L, x, y, y, allow):
            if start is None:
                start = y
        elif start is not None:
            if y - STEP - start >= MIN:
                out.append((start, y - STEP))
            start = None
        y += STEP
    if start is not None and y1 - start >= MIN:
        out.append((start, y1))
    return out


for L, name in ((pcbnew.In3_Cu, "In3"), (pcbnew.In1_Cu, "In1")):
    print("=== %s vertical spans, y 1.5..26.0, min 1.0 mm ===" % name)
    for nm in LC.DSI_LANES:
        e = lanes[nm]
        for tag in ("fx", "sx"):
            x = e[tag]
            sp = spans(g, L, x, int(1.5 * MM), int(26.0 * MM), e["code"])
            print("  %-9s %s x=%5.2f  %s" % (
                nm, tag, x, "  ".join("%.1f-%.1f" % (a / MM, c / MM)
                                      for a, c in sp) or "-- none --"))
    print()