"""Find the exact per-rule cap in kicad-cli's DRC report.

`track_dangling` and `via_dangling` have read exactly 199 through the deletion of
100 tracks, while `silk_overlap` legitimately fell 199 -> 20. So some rules are
truncated and others are not, and the truncation is per rule, at some marker count.
Knowing the boundary matters because every "DRC is N" statement in the reports
currently understates the dangling totals.
"""
import collections
import json
import shutil

import pcbnew

MM = 1000000.0
SRC = r"kicad\small-board\small-board.kicad_pcb"
DST = r"work\cap_test2.kicad_pcb"


def main():
    shutil.copyfile(SRC, DST)
    b = pcbnew.LoadBoard(DST)

    # delete MORE copper: a wider corner plus a band, to push dangling well up
    victims = []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        s = t.GetStart()
        if s.x / MM < 18.0 and s.y / MM < 18.0:
            victims.append(t)
    for t in victims:
        b.Remove(t)
    b.Save(DST)
    print("deleted %d tracks" % len(victims))
    return 0


if __name__ == "__main__":
    main()