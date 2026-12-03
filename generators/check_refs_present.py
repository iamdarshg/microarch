"""Check which schematic refs actually have a footprint on a board.

Purpose: `reports/final-report.md` section 5 item 10 lists nine parts said to have
"no land pattern on the board". That claim was written before the owner took over
placement, and a deliverable that tells someone not to order assembly because a
part is absent is worse than useless if the part is now present. Verify, then
either correct the text or keep it.

Usage: check_refs_present.py <board.kicad_pcb> [REF ...]
"""
import sys

import pcbnew

src = sys.argv[1]
want = sys.argv[2:] or [
    "J1201", "J1301", "U1202", "U1501", "C333", "C426", "C427", "C1503", "TP807",
]
board = pcbnew.LoadBoard(src)
have = {}
for fp in board.GetFootprints():
    have[str(fp.GetReference())] = fp

print("board %s: %d footprints" % (src, len(have)))
inside = board.GetBoardEdgesBoundingBox()
x0, y0, x1, y1 = (inside.GetLeft() / 1e6, inside.GetTop() / 1e6,
                  inside.GetRight() / 1e6, inside.GetBottom() / 1e6)
print("outline %.2f x %.2f mm" % (x1 - x0, y1 - y0))

missing = []
for r in want:
    fp = have.get(r)
    if fp is None:
        print("%-7s ABSENT from the board" % r)
        missing.append(r)
        continue
    p = fp.GetPosition()
    cx, cy = p.x / 1e6, p.y / 1e6
    pad = fp.Pads()
    # Accumulate as plain numbers: mixing a BOX2I with a tuple makes the next
    # min() fail with "tuple has no attribute GetLeft".
    bb = None
    for pd in pad:
        b = pd.GetBoundingBox()
        box = (b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom())
        bb = box if bb is None else (min(bb[0], box[0]), min(bb[1], box[1]),
                                     max(bb[2], box[2]), max(bb[3], box[3]))
    size = ("%.2f x %.2f" % ((bb[2] - bb[0]) / 1e6, (bb[3] - bb[1]) / 1e6)) \
        if bb else "no pads"
    out = not (x0 <= cx <= x1 and y0 <= cy <= y1)
    print("%-7s at (%.2f, %.2f) side %s pads %d size %s%s"
          % (r, cx, cy, "B" if fp.IsFlipped() else "F", len(list(pad)), size,
             "  <-- OUTSIDE THE OUTLINE (hand-place tray)" if out else ""))
print("absent: %d%s" % (len(missing), (": " + " ".join(missing)) if missing else ""))