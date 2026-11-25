"""Sheet 13 -- the RK3562 ground units (165 VSS / AVSS balls).

WHY THIS SHEET EXISTS AT ALL, AND WHY IT WAS MISSING FOR SIX SHEETS

The generated RK3562 symbol has twelve units, and units 2, 3 and 4 are nothing
but ground balls: 55 each, 165 total. Sheets 01-09 placed units 1, 5, 6, 7, 8,
9, 10, 11 and 12 -- every unit that carries a signal -- and never placed 2, 3 or
4. Each sheet's netlist looked clean, because a unit that is not placed has no
pins to be dangling.

The assembled-netlist check found it immediately: 446 symbol pins were in no
net, and the overwhelming majority were `VSS_*`. On a real board that is 165
unconnected ground balls under the SoC.

The fix is not to scatter them onto the signal sheets. A human draws a BGA
ground bank as its own page: three units, each with a left and a right column of
ground pins, each column collected by one spine, one `GND` symbol per column.
That is exactly what this sheet does, and it is why the sheet is one of the
shortest in the set.

`Part.spine` is the tool: it chains the column into segments with a junction at
every tap (a junction inside one long wire does NOT connect in KiCad) and drops
a single power symbol at a clear end.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from ic_sheet import Part                              # noqa: E402
from sch_idioms import Sheet                           # noqa: E402

PROJECT = "small-board"
SHEET = "13_soc_gnd.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"

# One unit per block of the page; y spacing clears a 68.58 mm pin column.
UNITS = ((2, 120.0), (3, 220.0), (4, 320.0))


def build(sch):
    S = Sheet(sch, PROJECT)

    S.text("RK3562 ground balls: 165 VSS / AVSS in symbol units 2, 3 and 4",
           40.0, 44.0, size=2.032, bold=True)
    S.text("These units carry no signals, so they are not on the interface "
           "sheets. Leaving them unplaced would have left 165 BGA ground balls",
           40.0, 54.0, size=1.016, italic=True)
    S.text("unconnected while every per-sheet netlist still reported success: a "
           "unit that is never placed has no pins to dangle.",
           40.0, 58.0, size=1.016, italic=True)

    total = 0
    for unit, y in UNITS:
        S.section(f"U1.{unit} - ground bank {unit - 1} of 3", 40.0, y - 44.0,
                  w=170.0)
        p = Part(S, SOC, "U1", "RK3562", 130.0, y, unit=unit,
                 footprint=SOC_FP,
                 description=f"RK3562 ground unit {unit} "
                             f"(VSS / AVSS balls)")
        nums = list(p.pins)
        assert len(nums) == 55, (unit, len(nums))
        # One spine per side. `dist` differs left/right only to keep the two
        # spine axes from sharing an x coordinate, which would let the two
        # labels' anchors coincide.
        p.spine(nums, None, dist=6.35, gnd_at_end="power:GND", tag="GND")
        total += len(nums)
        S.text(f"{len(nums)} balls, all to GND", 40.0, y + 40.0, size=1.016,
               italic=True)

    assert total == 165, total
    S.text("Total ground balls on the SoC: %d. Verified by "
           "generators/verify_project.py, which refuses to pass if any symbol "
           "pin appears in no net." % total, 40.0, 372.0, size=1.016,
           italic=True)
    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "RK3562 ground balls - 165 VSS / AVSS",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "Units 2, 3, 4 of the SoC symbol",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("13_soc_gnd")
    out = os.path.join(ROOT, "kicad", PROJECT, SHEET)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
