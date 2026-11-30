"""Rewrite report section 5 item 9 (the DRC paragraph) from the current census.

Measured 2026-11-30 07:30 from the project directory:
  kicad-cli pcb drc --severity-all --units mm -> "Found 499 unconnected items",
  text report 926 blocks, JSON violations 427:
      track_dangling 199 (the kicad-cli per-rule cap; true value unknown and >199)
      via_dangling   199 (same cap)
      isolated_copper 29
  = 427 violations + 499 unconnected = 926 blocks.  silk_overlap, silk_over_copper,
  silk_edge_clearance, copper_edge_clearance, clearance, shorting_items are all 0.

Why a file and not an inline here-string: PowerShell treats a backtick-u inside a
double-quoted here-string as a unicode escape and dies with "The Unicode escape
sequence is not valid."
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"

HEAD = "9. **PCB DRC, final measured run:"
TAIL = "     silkscreen overshooting its own pads."

NEW = """9. **PCB DRC, final measured run: `Found 499 unconnected items` and 427
   violations, with `shorting_items = 0`** (from the project directory,
   `kicad-cli pcb drc --severity-all --units mm`; the text report holds 926 rule
   blocks = 427 violations + 499 unconnected, and the JSON report's `violations`
   array holds exactly the 427). `generators/drc_classes.py` buckets every
   violation, because the total alone is not a quality statement:
   - **FAB 29** - real defects in copper that exists, all of them one rule:
     `isolated_copper 29`. These are zone fragments anchored to pads that are
     themselves unconnected; all 24 zones are already at
     `ISLAND_REMOVAL_MODE_ALWAYS`, so the filler keeps them deliberately and
     deleting them would remove a pad's only copper. Measured with
     `generators/zone_islands.py`. Reported, not deleted.
   - **ROUTING 897** - disappears when the net is routed, not a defect in what
     exists: `unconnected_items 499`, `track_dangling 199`, `via_dangling 199`.
   - **COSMETIC 0** - the silkscreen work is finished. `silk_overlap`,
     `silk_over_copper` and `silk_edge_clearance` are all **0**, as are
     `copper_edge_clearance`, `clearance`, `starved_thermal`, `annular_width`,
     `hole_to_hole`, `tracks_crossing`, `via_diameter`, `solder_mask_bridge` and
     `shorting_items`. Zero pieces of copper are closer than the 0.089 mm process
     floor.

   **Do not quote the scalar `Found N violations` as a quality figure.**
   `track_dangling` and `via_dangling` read exactly **199** in every run for days
   across deletions, placements and silk edits, because kicad-cli **caps DRC
   markers at 199 per rule**. Proof, both run on copies of this board:
   `generators/test_drc_cap.py` deleted 100 tracks and both rules stayed at 199
   while `silk_overlap` correctly fell 199 -> 20; `generators/test_drc_cap2.py`
   deleted 299 tracks and new rules appeared (`clearance 505`,
   `hole_clearance 208`, `annular_width 199`, `via_diameter 199`) with the
   dangling pair still at 199. The true dangling counts are therefore unknown and
   larger than 199. Count rule blocks on line-start `^\\[rule\\]`, never with a
   substring match (rule names appear inside text)."""


def main():
    s = io.open(P, encoding="utf-8").read()
    assert s.count(HEAD) == 1, "head anchor count %d" % s.count(HEAD)
    a = s.index(HEAD)
    b = s.index(TAIL, a) + len(TAIL)
    s2 = s[:a] + NEW + s[b:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(s2)
    print("rewrote section 5 item 9 (%d -> %d chars)" % (b - a, len(NEW)))


if __name__ == "__main__":
    main()