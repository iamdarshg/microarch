"""Correct the via split in the "what is NOT done" paragraph.

The hand-written paragraph said "470 vias (386 laser microvia + 84 through)".
The 84 was wrong twice over: it was 470-386, and it lumped the 40 blind/buried
HDI barrels in with the 54 through vias because summarize_board.py classified
"microvia or else through". Measured split, now three-way in the tool:
376 microvia + 40 blind/buried + 54 through.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD = """   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 04:46): **1084 segments,
   470 vias (386 laser microvia + 84 through), 24 zones, `shorting_items = 0`,"""
NEW = """   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 05:38): **1084 segments,
   470 vias (376 laser microvia + 40 blind/buried HDI + 54 through), 24 zones,
   `shorting_items = 0`,"""
assert s.count(OLD) == 1, "via-split anchor count %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

OLD2 = """   segments on any plane layer.** The 84 through vias are GND stitching; every
   other via is a blind/buried HDI barrel, which is what the drill census shows
   (386 of 460 holes at 0.100 mm)."""
NEW2 = """   segments on any plane layer.** The 54 through vias are GND stitching. The 416
   HDI barrels are what the drill census shows: 386 of the 460 holes are 0.100 mm
   laser drills (the two-layer microvia pairs) and the rest are the blind/buried
   barrels the MIPI lane router adds. `summarize_board.py` used to call every
   non-microvia "through", which overstated the drill cost of the board by 40
   holes of the wrong process class."""
assert s.count(OLD2) == 1, "through-via anchor count %d" % s.count(OLD2)
s = s.replace(OLD2, NEW2, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("via split corrected to 376 / 40 / 54")