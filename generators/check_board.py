"""Check the built board against the board outline, not against a render.

PLACEMENT CAN LOOK WRONG IN A RENDER FOR GOOD REASONS

A 3D render shows back-side parts through nothing -- they are simply not visible
from above -- and it draws each footprint's silkscreen rectangle wherever the
vendor put it, which for a connector often extends past the pads. So "the
connector looks off the board" may be an artefact.

What is NOT an artefact is a pad outside Edge.Cuts, and that is a board the fab
will reject or trim. So this checks pads (the thing that must be inside) and
reports, per side, how much of the board's area is empty, because a large empty
region means the packer put everything in one corner and the routing will be
long for no reason.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from placement import BOARD_SIZE


def main(pcb_path):
    import pcbnew

    board = pcbnew.LoadBoard(pcb_path)
    W, H = BOARD_SIZE
    MM = 1e6

    print("board %.1f x %.1f mm, %d footprints, %d nets"
          % (W, H, len(board.GetFootprints()), board.GetNetCount()))

    # ---- pads outside the outline ------------------------------------------
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
            if x < 0 or y < 0 or x > W or y > H:
                out.append((fp.GetReference(), p.GetNumber(), round(x, 2),
                            round(y, 2)))
    if out:
        print("\nPADS OUTSIDE THE OUTLINE: %d" % len(out))
        for ref, num, x, y in out[:20]:
            print("  %-6s pad %-4s at (%.2f, %.2f)" % (ref, num, x, y))
    else:
        print("\npads outside the outline: 0")

    # ---- occupied area per side, on a 1 mm grid ----------------------------
    for side, want in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
        cells = set()
        for fp in board.GetFootprints():
            if fp.GetLayer() != want:
                continue
            for p in fp.Pads():
                x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
                cells.add((int(x), int(y)))
        frac = 100.0 * len(cells) / (W * H)
        print("%s side: %d pads on %d mm2 cells = %.1f%% of the board touched"
              % (side, sum(1 for fp in board.GetFootprints()
                           if fp.GetLayer() == want for _ in fp.Pads()),
                 len(cells), frac))

    # ---- the four quadrant pad counts, to see if the packing is lopsided ---
    quads = {}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            x, y = p.GetPosition().x / MM, p.GetPosition().y / MM
            q = ("N" if y < H / 2 else "S") + ("W" if x < W / 2 else "E")
            quads[q] = quads.get(q, 0) + 1
    print("\npads per quadrant: " + ", ".join(
        "%s=%d" % (k, quads.get(k, 0)) for k in ("NW", "NE", "SW", "SE")))

    # ---- parts with no net at all (a mechanical part is fine, a big one is not)
    orphan = []
    for fp in board.GetFootprints():
        if all(p.GetNetCode() == 0 for p in fp.Pads()):
            orphan.append(fp.GetReference())
    if orphan:
        print("\nfootprints with no net on any pad: %s" % orphan[:12])

    return len(out)


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1]) else 0)
