"""Reconcile the board against the schematic.

The board carried 11 footprints that the schematic no longer contains
(R401/R402/R403/R803/R1103 and TP101/TP102/TP801..804) and lacked 11 that it
does (C1103/C1104/C1503/C333/C426/C427/J1201/J1301/TP807/U1202/U1501). An
assembly house builds what the CPL says, so a board that disagrees with its own
schematic is a defective deliverable even where every net is routed.

This removes the stale set. It does not place the missing set: those need free
area that the board does not have (J1201 is a 24.90 x 6.47 mm ribbon header and
U1501/U1202 have no legal site -- all three measured with generators/find_room.py
and generators/mic_raster.py), so they are reported rather than forced.

Removal is two-step -- collect, then Remove -- because board.Remove() inside an
iteration corrupts this pcbnew build's SWIG wrapper.
"""
import sys

import pcbnew

ROOT = r"D:\CodeProjects\small-board"
BOARD = ROOT + r"\kicad\small-board\small-board.kicad_pcb"

STALE = ["R401", "R402", "R403", "R803", "R1103",
         "TP101", "TP102", "TP801", "TP802", "TP803", "TP804"]


def main(argv):
    board_p = argv[0] if argv else BOARD
    out_p = argv[1] if len(argv) > 1 else board_p
    b = pcbnew.LoadBoard(board_p)

    by_ref = {f.GetReference(): f for f in b.GetFootprints()}
    doomed, missing = [], []
    for r in STALE:
        if r in by_ref:
            doomed.append(by_ref[r])
        else:
            missing.append(r)

    # Count the copper this will orphan so the consequence is stated, not hidden.
    gone_nets = set()
    for f in doomed:
        for p in f.Pads():
            if p.GetNetCode() > 0:
                gone_nets.add(p.GetNetname())

    print("stale footprints to remove: %d" % len(doomed))
    for f in doomed:
        pos = f.GetPosition()
        print("  %-8s %-34s (%.2f, %.2f) layer %s"
              % (f.GetReference(), str(f.GetFPID().GetLibItemName()),
                 pos.x / 1e6, pos.y / 1e6, b.GetLayerName(f.GetLayer())))
    if missing:
        print("already absent: %s" % ", ".join(missing))
    print("nets touched by those parts: %d" % len(gone_nets))
    for n in sorted(gone_nets):
        print("   %s" % n)

    for f in doomed:
        b.Remove(f)

    # Tracks whose net lost every pad are now floating; that is expected and is
    # reported by dangle_count.py afterwards.
    b.Save(out_p)
    print("saved %s" % out_p)


if __name__ == "__main__":
    main(sys.argv[1:])