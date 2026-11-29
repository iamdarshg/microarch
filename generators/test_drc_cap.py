"""Test whether kicad-cli caps DRC markers of a rule at 199.

Evidence that made this necessary: `track_dangling` and `via_dangling` have both
read exactly 199 in every DRC run for days, through deletions, placements and silk
edits -- two different rules landing on the identical count every time. And
`silk_overlap` stayed at 199 across three reports even after its composition changed
completely (Reference-field items fell 160 -> 22). A rule whose count never moves
while its contents change is a truncated report, not a measurement.

The test: delete a block of copper on a scratch copy and re-run. If the dangling
count changes, it is real. If it stays 199, the report is capped.
"""
import shutil
import sys

import pcbnew

MM = 1000000.0
SRC = r"kicad\small-board\small-board.kicad_pcb"
DST = r"work\cap_test.kicad_pcb"


def main():
    shutil.copyfile(SRC, DST)
    b = pcbnew.LoadBoard(DST)

    before = len(b.GetTracks())
    victims = []
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        s = t.GetStart()
        if s.x / MM < 12.0 and s.y / MM < 12.0:
            victims.append(t)
    for t in victims:
        b.Remove(t)
    b.Save(DST)
    print("tracks %d -> %d (deleted %d in the x<12,y<12 corner)"
          % (before, before - len(victims), len(victims)))
    return 0


if __name__ == "__main__":
    sys.exit(main())