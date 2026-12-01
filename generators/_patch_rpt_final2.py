"""Rewrite reports/final-report.md DRC + "what is NOT done" blocks from measured values.

Written as a file because the anchors contain || and backticks, which break a
PowerShell here-string, and because the previous two report edits silently split
sentences when the splice point was not a sentence boundary.
"""
import io, sys

P = r"D:\CodeProjects\small-board\reports\final-report.md"
s = io.open(P, encoding="utf-8").read()

OLD_DRC_START = "**DRC on the routed board (2026-11-30 07:30).**"
OLD_DRC_END = "`track_dangling 199`, `via_dangling 199`.\n"
i = s.index(OLD_DRC_START)
j = s.index(OLD_DRC_END, i) + len(OLD_DRC_END)

NEW_DRC = """**DRC on the routed board (2026-12-01 04:40).** `Found 499 unconnected items` and
436 violations, `shorting_items = 0`.

**Every DRC figure in this report before 2026-12-01 was measured against the
wrong rules and is superseded.** The netclass table was written through
`ds.m_NetSettings` and saved into the `.kicad_pcb`, but KiCad 9 keeps net
classes in the `.kicad_pro`; that file carried one class, `Default` at
0.2000 mm, and zero `netclass_patterns`. A deliberate 0.10/0.08 mm HDI design
was therefore being judged against KiCad's factory table. `generators/
netclasses_to_pro.py` now writes the eight classes and the patterns where KiCad
reads them, and reads the file back to prove it. Measured effect on identical
copper: `clearance 368 -> 11`, `hole_clearance 80 -> 0`,
`copper_edge_clearance 61 -> 0`, total `902 -> 442`. Two further keys had to
change for that to work: the board rule names are `min_hole_clearance` and
`min_copper_edge_clearance`, and hole clearance is 0.09 mm, because a microvia
in the 0.26 mm BGA pad gap has 0.09 mm to each neighbour.

`generators/drc_classes.py` splits every violation into the three buckets that
matter, because the total on its own is not a quality statement:

| bucket | count | meaning |
|---|---|---|
| **FAB** | **27** | a real fabrication/assembly defect in the copper that exists |
| **ROUTING** | **398** | disappears when the net is routed; not a defect in what is there |
| **COSMETIC** | **0** | silkscreen - all of it is now clean |

FAB detail: `isolated_copper 27`. These are zone fragments
anchored to pads that are themselves unconnected; all 24 zones already sit at
`ISLAND_REMOVAL_MODE_ALWAYS`, so the filler keeps them deliberately and deleting
them would remove a pad's only copper (`generators/zone_islands.py` measured
this). Everything else that used to sit in this bucket is fixed:
`starved_thermal 58 -> 0` (GND zones changed from thermal-relief spokes to solid
connection), `annular_width 8 -> 0`, `hole_to_hole 16 -> 0` (233 duplicate
stacked-via pairs at identical XY removed), `tracks_crossing 2 -> 0`,
`via_diameter 1 -> 0`, and `silk_overlap`, `silk_over_copper` and
`silk_edge_clearance` are all 0.

**The eleven `clearance` violations are real and none of them is a short:** nine
MIPI lane pairs sit at 0.090 mm against the 0.100 mm MIPI class rule, and two
(`DSI_D3N/DSI_D3P`, `DSI_D0N/DSI_D0P`) at 0.070 mm, which is below even the
0.075 mm process floor. They come from the lane router packing adjacent
differential pairs onto levels 0.40 mm apart. ROUTING detail:
`unconnected_items 499`, `track_dangling 199`, `via_dangling 199` - the last two
are kicad-cli marker caps, so the true dangling figure is 268 segments, measured
by `generators/dangle_count.py` (see below).

**The three counters that matter, and why they differ:** DRC unconnected GROUPS
499 (one per disconnected island), ratsnest LINKS open 714 (one per missing
connection; higher because one group can hold several), and nets complete 74 of
278. Quoting any one of them alone as "how routed is it" is wrong.
"""

s = s[:i] + NEW_DRC + s[j:]

OLD_BOARD_START = "1. **The board is partially routed, and the copper that exists is short-free and"
OLD_BOARD_END = "`generators/dangle_count.py`.\n"
i = s.index(OLD_BOARD_START)
j = s.index(OLD_BOARD_END, i) + len(OLD_BOARD_END)

NEW_BOARD = """1. **The board is partially routed: 10 of the 20 MIPI lanes are complete, and the
   copper that exists is short-free.** Measured on
   `kicad/small-board/small-board.kicad_pcb` (2026-12-01 04:46): **1084 segments,
   470 vias (386 laser microvia + 84 through), 24 zones, `shorting_items = 0`,
   `unconnected_items = 499`, DRC 436 violations, 714 open ratsnest links, 74
   nets complete of 278 that have two or more pads, 971 of 1509 pads joined, 0
   segments on any plane layer.** The 84 through vias are GND stitching; every
   other via is a blind/buried HDI barrel, which is what the drill census shows
   (386 of 460 holes at 0.100 mm).
   **Lane status, per net, from `generators/lane_conn.py`:** complete are
   `DSI_D0P D0N D1P D1N D2N D3P D3N` and `CSI_CLK0N D1N D3P`. Not routed:
   `DSI_CLKP CLKN D2P` and seven CSI lanes. Each refusal is named by the router
   with the blocking net, e.g. `UP refused: (13.70,2.02)=DSI_D3P`, which is one
   lane's finger stub sitting in a neighbour's column.
   **169 floating segments were deleted after the netclass fix.** They were
   islands -- track groups touching no pad on any shared layer -- so removing
   them cost no connection and dropped the open ratsnest count from 772 to 714
   (58 links recovered) while leaving all 10 lanes complete. The kicad-cli
   capture above did not move, because its `track_dangling`/`via_dangling`
   figures are capped at 199 per rule; the true census went from 403 dangling
   segments to 268, measured by `generators/dangle_count.py`. The 268 that
   remain are not islands: each has at least one end touching a real track or
   pad, so deleting them would cut a live connection.
"""

s = s[:i] + NEW_BOARD + s[j:]

io.open(P, "w", encoding="utf-8", newline="").write(s)
print("rewrote", P)
for k in ("436 violations", "714 open ratsnest", "10 of the 20 MIPI lanes", "268 dangling"):
    print(("ok   " if k in s else "MISS "), k)