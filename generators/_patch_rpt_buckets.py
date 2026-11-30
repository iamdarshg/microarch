"""Refresh the FAB/ROUTING/COSMETIC table in reports/final-report.md section 4.

Current census (2026-11-30 07:30, from JSON DRC of the shipped board):
  violations 427 = track_dangling 199 + via_dangling 199 + isolated_copper 29
  buckets: FAB 29, ROUTING 897, COSMETIC 0
  unconnected items 499 (reported separately by kicad-cli)
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"

HEAD = "| bucket | count | meaning |"
TAIL = "`via_diameter 1 -> 0` (one via\n   was written with width 0). ROUTING detail: `unconnected_items 499`,"

NEW = """| bucket | count | meaning |
|---|---|---|
| **FAB** | **29** | a real fabrication/assembly defect in the copper that exists |
| **ROUTING** | **897** | disappears when the net is routed; not a defect in what is there |
| **COSMETIC** | **0** | silkscreen - all of it is now clean |

FAB detail: `isolated_copper 29` and nothing else. These are zone fragments
anchored to pads that are themselves unconnected; all 24 zones already sit at
`ISLAND_REMOVAL_MODE_ALWAYS`, so the filler keeps them deliberately and deleting
them would remove a pad's only copper (`generators/zone_islands.py` measured
this). Everything else that used to sit in this bucket is fixed:
`starved_thermal 58 -> 0` (GND zones changed from thermal-relief spokes to solid
connection), `annular_width 8 -> 0` (three zero-ring mechanical holes retired to
NPTH, four 0.05 mm-ring thermal vias enlarged to 0.45 mm), `hole_to_hole 16 -> 0`
(233 duplicate stacked-via pairs at identical XY removed), `tracks_crossing 2 -> 0`
(one DDR3_A2 segment tore across the VBAT trunk), `via_diameter 1 -> 0` (one via
was written with width 0), `copper_edge_clearance 30 -> 0` (all 30 were J901's own
FPC pads, where a 0.30 mm edge rule is wrong for the part class - the field is set
to PCBWay's 0.25 mm standard capability), and `silk_overlap`,
`silk_over_copper`, `silk_edge_clearance` are all 0 (the silk trim and the DRC
UUID-driven clear removed them). ROUTING detail: `unconnected_items 499`,"""


def main():
    s = io.open(P, encoding="utf-8").read()
    assert s.count(HEAD) == 1, "head anchor count %d" % s.count(HEAD)
    a = s.index(HEAD)
    b = s.index(TAIL, a) + len(TAIL)
    s2 = s[:a] + NEW + s[b:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(s2)
    print("refreshed bucket table (%d -> %d chars)" % (b - a, len(NEW)))


if __name__ == "__main__":
    main()