"""Correct the final report to the board that actually ships.

Current shipped board (04d3aff): 1070 segments, 470 vias (376 microvia + 40
blind/buried + 54 through), 490 holes (416 laser), 24 zones, 716 open ratsnest
links, 73 nets complete of 278, joined 970 of 1509 pads, DRC 424 violations,
shorting_items 0, clearance 0, isolated_copper 26, 10 of 20 MIPI lanes.

The report previously said 436 violations with eleven clearance defects.
Every figure here was read from generators/report_facts.py and the DRC census
after the last board save, not copied from an earlier run.
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD = """**DRC on the routed board (2026-12-01 04:40).** `Found 499 unconnected items` and
436 violations, `shorting_items = 0`."""
NEW = """**DRC on the routed board (2026-12-01 06:44).** `Found 499 unconnected items` and
424 violations, `shorting_items = 0`, `clearance = 0`."""
assert s.count(OLD) == 1, "drc head anchor %d" % s.count(OLD)
s = s.replace(OLD, NEW, 1)

OLD2 = """**The eleven `clearance` violations are real and none of them is a short:** nine
MIPI lane pairs sit at 0.090 mm against the 0.100 mm MIPI class rule, and two
(`DSI_D3N/DSI_D3P`, `DSI_D0N/DSI_D0P`) at 0.070 mm, which is below even the
0.075 mm process floor. They come from the lane router packing adjacent
differential pairs onto levels 0.40 mm apart. ROUTING detail:
`unconnected_items 499`, `track_dangling 199`, `via_dangling 199` - the last two
are kicad-cli marker caps, so the true dangling figure is 268 segments, measured
by `generators/dangle_count.py` (see below)."""
NEW2 = """**`clearance` is now zero.** It carried eleven violations until 2026-12-01 06:44:
nine MIPI lane pairs at 0.090 mm against the 0.100 mm MIPI class rule and two at
0.070 mm, below the 0.075 mm process floor. All eleven were one arithmetic
mistake -- the lane router put each descent column at the midpoint between two
SoC vias 0.50 mm apart, leaving 0.25 mm where 0.285 mm is needed. The fix and
the two rejected alternatives are recorded in commit `04d3aff`. ROUTING detail:
`unconnected_items 499`, `track_dangling 199`, `via_dangling 199` - the last two
are kicad-cli marker caps, so the true dangling figure is 266 segments, measured
by `generators/dangle_count.py` (see below)."""
assert s.count(OLD2) == 1, "clearance para anchor %d" % s.count(OLD2)
s = s.replace(OLD2, NEW2, 1)

OLD3 = """FAB detail: `isolated_copper 27` plus the `clearance`
11 described below."""
NEW3 = """FAB detail: `isolated_copper 26` only, since `clearance`
is now 0."""
assert s.count(OLD3) == 1, "fab detail anchor %d" % s.count(OLD3)
s = s.replace(OLD3, NEW3, 1)

OLD4 = "| **FAB** | **38** |"
NEW4 = "| **FAB** | **26** |"
assert s.count(OLD4) == 1, "fab count anchor %d" % s.count(OLD4)
s = s.replace(OLD4, NEW4, 1)
OLD5 = "| **ROUTING** | **897** |"
NEW5 = "| **ROUTING** | **897** |"
if s.count(OLD5) != 1:
    raise SystemExit("routing count anchor %d" % s.count(OLD5))

OLD6 = """   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 05:38): **1084 segments,"""
NEW6 = """   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 06:44): **1070 segments,"""
assert s.count(OLD6) == 1, "board head anchor %d" % s.count(OLD6)
s = s.replace(OLD6, NEW6, 1)

OLD7 = """   `unconnected_items = 499`, DRC 436 violations, 714 open ratsnest links, 74
   nets complete of 278 that have two or more pads, 971 of 1509 pads joined, 0
   segments on any plane layer.**"""
NEW7 = """   `unconnected_items = 499`, DRC 424 violations, 716 open ratsnest links, 73
   nets complete of 278 that have two or more pads, 970 of 1509 pads joined, 0
   segments on any plane layer.**"""
assert s.count(OLD7) == 1, "board numbers anchor %d" % s.count(OLD7)
s = s.replace(OLD7, NEW7, 1)

OLD8 = """   HDI barrels are what the drill census shows: 386 of the 460 holes are 0.100 mm"""
NEW8 = """   HDI barrels are what the drill census shows: 416 of the 490 holes are 0.100 mm"""
assert s.count(OLD8) == 1, "drill anchor %d" % s.count(OLD8)
s = s.replace(OLD8, NEW8, 1)

OLD9 = """   **169 floating segments were deleted after the netclass fix.** They were"""
NEW9 = """   **165 floating segments were deleted after the netclass fix.** They were"""
assert s.count(OLD9) == 1, "floating head anchor %d" % s.count(OLD9)
s = s.replace(OLD9, NEW9, 1)

OLD10 = """   them cost no connection and dropped the open ratsnest count from 772 to 714
   (58 links recovered) while leaving all 10 lanes complete."""
NEW10 = """   them cost no connection and dropped the open ratsnest count from 772 to 716
   (56 links recovered) while leaving all 10 lanes complete."""
assert s.count(OLD10) == 1, "ratline anchor %d" % s.count(OLD10)
s = s.replace(OLD10, NEW10, 1)

OLD11 = """   figures are capped at 199 per rule; the true census went from 403 dangling
   segments to 268, measured by `generators/dangle_count.py`. The 268 that
   remain are not islands"""
NEW11 = """   figures are capped at 199 per rule; the true census went from 403 dangling
   segments to 266, measured by `generators/dangle_count.py`. The 266 that
   remain are not islands"""
assert s.count(OLD11) == 1, "dangling anchor %d" % s.count(OLD11)
s = s.replace(OLD11, NEW11, 1)

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("final report reconciled to the shipped board")
for bad in ("436 violations", "714 open", "74\n   nets complete", "268 ",
            "386 of the 460", "clearance 11"):
    print(("STALE " if bad in s else "gone  "), repr(bad))