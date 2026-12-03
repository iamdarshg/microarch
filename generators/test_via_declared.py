"""Assert this board's declared vias against the FABRICATOR's cited rules.

WHY THE NUMBERS ARE NOT IN THIS FILE. The previous version of this test hard-coded
`MAX_ASPECT = 10.0` and a 0.14 mm laser depth. Those were my guesses, and because
they lived in a test they looked authoritative: the test went green on a rule
nobody had agreed to, and I then wrote "7 of 8 net classes are unbuildable" into a
commit message. The fabricator's published rule for this exact process is 16:1 for
mechanical through/buried holes, and a laser blind via must be 0.075-0.15 mm in
diameter. Both differ from what I asserted.

So the rules now live in `generators/fab_rules.py`, each one citing the JLCPCB page
it came from, and this test only compares the DESIGN against them. When a number
changes it changes in one place, with its citation.

The test reads `CLASSES` and `MICROVIA` out of `generators/rules.py` as text, so it
checks what actually ships rather than a copy. Pure python, no pcbnew, so it runs
anywhere.

Exit 0 = every declared via is fabricable. Exit 1 = at least one is not, and the
row says which rule it breaks.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import fab_rules as F  # noqa: E402

RULES = os.path.join(HERE, "rules.py")

# This board's stack, mm. Must match rules.py / the .kicad_pro stackup.
THICKNESS = 1.60
OUTER_DIELECTRIC = 0.100


def read_classes():
    """Pull (name, clearance, track, via_dia, via_drill) tuples out of rules.py."""
    src = io.open(RULES, encoding="utf-8").read()
    start = src.index("CLASSES = [")
    end = src.index("]", start)
    body = src[start:end]
    out = []
    for m in re.finditer(
            r'\("([A-Za-z0-9_]+)",\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)',
            body):
        out.append((m.group(1), float(m.group(4)), float(m.group(5))))
    return out


def read_microvia():
    src = io.open(RULES, encoding="utf-8").read()
    start = src.index("MICROVIA = {")
    end = src.index("}", start)
    out = {}
    for m in re.finditer(r'"([A-Za-z0-9_]+)":\s*\(([\d.]+),\s*([\d.]+)\)',
                         src[start:end]):
        out[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return out


def main():
    classes = read_classes()
    micro = read_microvia()
    if not classes:
        print("FAIL: could not parse CLASSES out of rules.py")
        return 1
    if not micro:
        print("FAIL: could not parse MICROVIA out of rules.py")
        return 1

    print("board %.2f mm, outer dielectric %.3f mm, %d classes"
          % (THICKNESS, OUTER_DIELECTRIC, len(classes)))
    print("%-9s %7s %7s %8s   %7s %7s %8s" %
          ("class", "via_d", "via_dr", "through", "uv_d", "uv_dr", "laser"))

    fails = []

    for name, vdia, vdrill in classes:
        # What does the fabricator say about a through hole of this size on this
        # board? `judge` wants layer names and a drill.
        kind, ok, why = F.judge("F.Cu", "B.Cu", vdrill)
        aspect = THICKNESS / vdrill
        # Diameter only matters for the annular ring, checked below.
        ring = (vdia - vdrill) / 2.0
        ring_ok = ring >= 0.075 - 0.001
        tflag = "ok" if ok else "BAD"
        if ok and not ring_ok:
            tflag = "BAD"
            why = "annular ring %.3f mm < 0.075 mm" % ring
        if not (ok and ring_ok):
            fails.append((name, "through", vdia, vdrill, why))

        # The laser pair. Read JLCPCB's field names carefully:
        #   "Blind Via Diameter (A) 0.075-0.15 mm ... the corresponding pad
        #    diameter should be at least 0.15 mm larger than the blind-via
        #    diameter."
        # So the 0.075-0.15 RANGE is the HOLE diameter (KiCad's microvia_drill),
        # and the capture pad (KiCad's microvia_diameter) must be hole + 0.15,
        # i.e. an annular ring of 0.075. Comparing the RANGE against the capture
        # pad -- which my first version did -- reports the wrong defect.
        if name in micro:
            md, mr = micro[name]
            lkind, lok, lwhy = F.judge("F.Cu", "In1.Cu", mr)
            hole_ok = 0.075 - 0.001 <= mr <= 0.15 + 0.001
            lring = (md - mr) / 2.0
            lring_ok = lring >= 0.075 - 0.001
            lflag = "ok" if (lok and hole_ok and lring_ok) else "BAD"
            if not hole_ok:
                lwhy = ("hole %.3f mm outside the laser range 0.075-0.15"
                        % mr)
            elif not lring_ok:
                lwhy = ("annular ring %.3f mm < 0.075 (pad %.3f must be >= "
                        "hole %.3f + 0.15 = %.3f)"
                        % (lring, md, mr, mr + 0.15))
            elif lok:
                lwhy = "%s, hole %.3f in 0.075-0.15, ring %.3f" % (
                    lkind, mr, lring)
            if not (lok and hole_ok and lring_ok):
                fails.append((name, "laser", md, mr, lwhy))
        else:
            md = mr = None
            lflag = "-"
            lwhy = ""

        print("%-9s %7.3f %7.3f %8s   %7s %7s %8s" %
              (name, vdia, vdrill, "%s %.2f:1" % (tflag, aspect),
               ("%.3f" % md) if md else "-",
               ("%.3f" % mr) if mr else "-",
               lflag))
        if not ok:
            print("%38sthrough: %s" % ("", why))
        if lflag == "BAD":
            print("%38slaser: %s" % ("", lwhy))

    print()
    if fails:
        print("FAIL: %d declared via class(es) are outside the cited capability"
              % len(fails))
        for n, k, d, r, why in fails:
            print("  %-9s %-6s %.3f/%.3f  %s" % (n, k, d, r, why))
        print("\nCited: JLCPCB HDI FAQ Q6 -- mechanical through/buried aspect "
              "<= 16:1, minimum through-hole 0.15 mm;\n"
              "        JLCPCB Rigid PCB Capabilities -- blind via 0.075-0.15 mm "
              "laser drilled, dielectric 0.05-0.127 mm;\n"
              "        JLCPCB HDI FAQ Q5 -- blind-via depth:diameter <= 1:1;\n"
              "        JLCPCB HDI FAQ Q9 -- blind/buried annular ring >= 0.075 mm.")
        return 1

    # The board-level floor must not license a hole the shop refuses.
    src = io.open(RULES, encoding="utf-8").read()
    m = re.search(r"MIN_THROUGH_DRILL\s*=\s*([\d.]+)", src)
    if m:
        floor = float(m.group(1))
        if floor < 0.15 - 0.001:
            print("FAIL: MIN_THROUGH_DRILL %.3f mm is below the 0.15 mm "
                  "mechanical through-hole minimum" % floor)
            return 1
        print("MIN_THROUGH_DRILL %.3f mm >= 0.15 mm mechanical floor: ok" % floor)
    else:
        print("FAIL: MIN_THROUGH_DRILL not found in rules.py")
        return 1

    # And it must not license an aspect the shop refuses.
    if THICKNESS / F.best_through_drill() > F.MAX_THROUGH_ASPECT:
        print("FAIL: the 0.15 mm floor implies %.1f:1, above the 16:1 maximum"
              % (THICKNESS / F.best_through_drill()))
        return 1

    print("\nPASS: every declared via is inside the cited fabricator capability")
    return 0


if __name__ == "__main__":
    sys.exit(main())