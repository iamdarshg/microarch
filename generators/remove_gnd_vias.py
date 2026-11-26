"""Remove via-in-pad microvias whose net is GND.

WHY

`via_in_pad.py` originally dropped a microvia on EVERY netted ball of the RK3562
and the eMMC, including the 199 GND balls. That is useless work and it dangles:

    [via_dangling]: Via is not connected or connected on only one layer
        @(11.3700 mm, 11.3700 mm): Micro Via [GND] on F.Cu - In1.Cu

A GND ball is already connected to the GND pour on the face it sits on, so the
via adds no connectivity. And a microvia from F.Cu reaches only In1.Cu -- where
this stackup has NO plane (the ground planes are In2 and In5) -- so the via's
far end connects to nothing at all. 199 of 199 GND vias were in that state.

The generator is fixed at the source (it now skips GND), but the board currently
on disk was built before that fix and the router is mid-run against it. This
script repairs the existing board in place for the GND vias only, so it can be
applied without rebuilding and without disturbing any routed track.

It runs on the SAVED FILE via pcbnew, keeps every non-GND via, and prints what it
removed. Idempotent: a second run finds nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def main(argv):
    import pcbnew
    path = argv[0] if argv else BOARD
    board = pcbnew.LoadBoard(path)

    removed = 0
    kept = 0
    for t in list(board.GetTracks()):
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        net = t.GetNet()
        name = net.GetNetname() if net is not None else ""
        if name == "GND":
            board.Remove(t)
            removed += 1
        else:
            kept += 1

    if removed:
        board.Save(path)
    print("GND microvias removed: %d" % removed)
    print("other vias kept:       %d" % kept)
    print("saved: %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))