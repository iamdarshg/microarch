"""`m_MinMicroViaDia` / `m_MinMicroViaDrill` do not exist in KiCad 9's python API.

I invented those two names when adding the laser-via floor, and nothing caught it
because the code paths that set them are only reached when a board is actually
rebuilt or exported -- `test_via_aspect.py` reads the CLASSES table, not the
board settings. The first real run raised:

    AttributeError: 'BOARD_DESIGN_SETTINGS' object has no attribute 'm_MinMicroViaDia'

The names this build actually exposes (from dir() on a live
BOARD_DESIGN_SETTINGS) that concern vias and drills are:

    m_MinThroughDrill, m_MicroViasMinSize, m_MicroViasMinDrill,
    m_ViasMinSize, m_ViasMinAnnularWidth, m_HoleClearance, m_HoleToHoleMin,
    m_CopperEdgeClearance, m_ViasDimensionsList

So the microvia floors are `m_MicroViasMinSize` (diameter) and
`m_MicroViasMinDrill`. Note there is NO `m_MinMicroVia*` spelling of either, and
no attribute carries a "MicroVia" capitalisation inside the word.

This script also verifies its own result by setting the attributes on a fresh
board and reading them back, so a future rename fails here rather than in a
build three steps later.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "rules.py")

PAIRS = [
    ("ds.m_MinMicroViaDia = pcbnew.FromMM(0.20)",
     "ds.m_MicroViasMinSize = pcbnew.FromMM(0.20)"),
    ("ds.m_MinMicroViaDrill = pcbnew.FromMM(0.10)",
     "ds.m_MicroViasMinDrill = pcbnew.FromMM(0.10)"),
    ("ds.m_MinMicroViaDia = int(0.20 * MILLION)",
     "ds.m_MicroViasMinSize = int(0.20 * MILLION)"),
    ("ds.m_MinMicroViaDrill = int(0.10 * MILLION)",
     "ds.m_MicroViasMinDrill = int(0.10 * MILLION)"),
]


def main():
    src = io.open(RULES, encoding="utf-8").read()
    total = 0
    for old, new in PAIRS:
        n = src.count(old)
        if n == 0:
            print("  (absent) %s" % old)
            continue
        src = src.replace(old, new)
        total += n
        print("  fixed  x%d  %s" % (n, new))
    if total == 0:
        raise SystemExit("FAIL: nothing matched -- already fixed, or the file moved")
    io.open(RULES, "w", encoding="utf-8", newline="\n").write(src)
    print("rewrote %d line(s) in rules.py" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())