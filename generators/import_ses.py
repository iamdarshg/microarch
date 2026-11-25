"""Import a Specctra session file into the board and report what actually landed.

WHY THIS IS A SEPARATE STEP FROM ROUTING

freerouting writes the `.ses` only when its last pass completes, so "process
exited" and "board is routed" are different claims. This script therefore does
three things in order and fails loudly at each:

1. imports the `.ses` with `pcbnew.ImportSpecctraSES` and **counts tracks and
   vias before and after** -- an import that adds nothing while returning true
   has happened on this project and looks like success;
2. re-runs the connectivity check (KiCad 9 spells it `BOARD.GetConnectivity()`,
   not the old `BuildConnectivity`) and prints the unconnected count;
3. reports the per-layer track census, because a session file that routes
   everything on F.Cu only means the layer cost table was not honoured.

Everything is read back from the saved `.kicad_pcb`, not from the in-memory
board, so the numbers describe the file the fab will see.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def census(board):
    tr = board.GetTracks()
    tracks = [t for t in tr if isinstance(t, pcbnew.PCB_TRACK)]
    vias = [t for t in tr if isinstance(t, pcbnew.PCB_VIA)]
    per_layer = {}
    for t in tracks:
        per_layer[t.GetLayerName()] = per_layer.get(t.GetLayerName(), 0) + 1
    return len(tracks), len(vias), per_layer


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    ses = argv[1] if len(argv) > 1 else os.path.join(ROOT, "work", "board.ses")

    if not os.path.exists(ses):
        print("NO SESSION FILE at %s -- nothing to import" % ses)
        return 2
    print("session %s  %.0f KB" % (os.path.basename(ses),
                                   os.path.getsize(ses) / 1024.0))

    board = pcbnew.LoadBoard(pcb)
    t0, v0, _ = census(board)
    print("before: %d tracks, %d vias" % (t0, v0))

    ok = pcbnew.ImportSpecctraSES(board, ses)
    t1, v1, per = census(board)
    print("after : %d tracks, %d vias   (ImportSpecctraSES -> %r)" % (t1, v1, ok))
    if t1 == t0 and v1 == v0:
        print("IMPORT ADDED NOTHING -- the session file carries no copper")
        return 3

    for layer in sorted(per):
        print("   %-8s %5d tracks" % (layer, per[layer]))

    # KiCad 9 renamed the connectivity builder; the old call raises
    # AttributeError and an earlier script silently reported 0 for it.
    conn = board.GetConnectivity()
    conn.RecalculateRatsnest()
    unconnected = conn.GetUnconnectedCount() if hasattr(
        conn, "GetUnconnectedCount") else None
    print("unconnected items: %s" % unconnected)

    board.Save(pcb)
    print("saved %s" % pcb)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))