"""Close the second path that still writes an unbuildable through-drill floor.

`rules.write_board_settings()` is a SEPARATE function from the netclass writer and
it hard-coded `ds.m_MinThroughDrill = 0.10 mm`. That is the laser number applied
to a mechanical process: 0.10 mm plated through 1.60 mm is 16:1, and it was
already proven wrong once by the DSN carrying `Via[0-7]_200:100_um` into a router
that then used it for every via on the board.

The reason this matters beyond tidiness: the two functions are called at
different times by different scripts (`write_board_settings` from the DSN export
path, the netclass block from build/apply time), so fixing one leaves the other
free to reintroduce the defect at a moment nobody is looking. The test
`test_via_aspect.py` reads `rules.CLASSES`, so it cannot see this number at all.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "rules.py")

OLD = "    ds.m_MinThroughDrill = int(0.10 * MILLION)"
NEW = ("    # 0.20, not 0.10: a through via is plated through 1.60 mm of board, so a\n"
       "    # 0.10 mm floor permits a 16:1 hole that cannot be made. The 0.10 mm\n"
       "    # number belongs to the laser microvia, which is 0.10 mm deep, not\n"
       "    # 1.60 mm -- that pair is set from MICROVIA by the netclass writers.\n"
       "    ds.m_MinThroughDrill = int(MIN_THROUGH_DRILL * MILLION)\n"
       "    ds.m_MicroViasMinSize = int(0.20 * MILLION)\n"
       "    ds.m_MicroViasMinDrill = int(0.10 * MILLION)")

# MIN_THROUGH_DRILL is defined in the netclass section above, so this function
# can reach it; assert that rather than assuming.
GUARD = "MIN_THROUGH_DRILL = 0.20"


def main():
    src = io.open(RULES, encoding="utf-8").read()

    if GUARD not in src:
        raise SystemExit("FAIL: MIN_THROUGH_DRILL is not defined in rules.py; "
                         "the netclass patch was not applied first")

    n = src.count(OLD)
    if n != 1:
        raise SystemExit("FAIL: the min-drill anchor matched %d times, expected 1. "
                         "Refusing to write a partial patch." % n)

    src = src.replace(OLD, NEW)
    io.open(RULES, "w", encoding="utf-8", newline="\n").write(src)
    print("patched write_board_settings: min through drill 0.10 -> %.2f mm"
          % 0.20)
    print("  and it now also sets the laser pair 0.20/0.10")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())