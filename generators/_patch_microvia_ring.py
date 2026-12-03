"""Set the laser via pair to 0.25/0.10, a value the fabricator actually cites.

WHY 0.25 AND NOT 0.20. `generators/test_via_declared.py` computes the annular ring
a declared pair implies and compares it against JLCPCB's HDI FAQ Q9 ("blind/buried
via annular ring >= 0.075 mm") and the Rigid PCB Capabilities row ("pad diameter
should be at least 0.15 mm larger than the blind-via diameter"). 0.20 capture pad
over a 0.10 hole leaves 0.050 mm of ring, and 8 of 8 classes shipped that.

0.25 over 0.10 leaves 0.075 mm, which is the quoted minimum and is also exactly
the RK3562's own 0.250 mm BGA pad -- so the microvia lands inside a pad that the
land pattern already draws, and the escape needs no additional capture geometry.

Only the pad number changes. The hole stays 0.10: that is JLCPCB's default laser
hole, it is >= the 0.100 mm outer dielectric so Q5's depth:diameter <= 1:1 holds,
and it is inside the 0.075-0.15 laser range.

Idempotent: re-running finds (0.25, 0.10) already present and reports no change.
"""
import io
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "rules.py")

src = io.open(RULES, encoding="utf-8").read()

NEW_DIA, NEW_DRILL = 0.25, 0.10

start = src.index("MICROVIA = {")
end = src.index("}", start)
block = src[start:end]

if block.count('(0.25, 0.10)') == 8:
    print("already set to (0.25, 0.10) in all 8 classes; nothing to do")
    raise SystemExit(0)

# Rewrite every value tuple, keeping the keys and the layout.
new_block, n = re.subn(r'"([A-Za-z0-9_]+)":\s*\(([\d.]+),\s*([\d.]+)\)',
                       lambda m: '"%s": (%.2f, %.2f)' % (m.group(1),
                                                          NEW_DIA, NEW_DRILL),
                       block)
if n != 8:
    raise SystemExit("FAIL: expected 8 MICROVIA entries, matched %d" % n)

out = src[:start] + new_block + src[end:]

# The comment above the dict must state the new number, or the next reader is
# told 0.20/0.10 is correct while the code says otherwise.
OLD_NOTE = ("# This is what makes a 0.5 mm-pitch BGA escapable: the pads leave a "
            "0.26 mm gap,")
if OLD_NOTE in out:
    out = out.replace(
        OLD_NOTE,
        "# 0.25 over a 0.10 hole is the smallest pair whose annular ring meets the\n"
        "# fabricator's 0.075 mm blind-via minimum (0.10 + 2 x 0.075 = 0.25), and\n"
        "# 0.25 is exactly the RK3562's own BGA pad, so no extra capture pad is\n"
        "# needed.\n"
        "#\n"
        + OLD_NOTE)

io.open(RULES, "w", encoding="utf-8", newline="\n").write(out)
print("rewrote %d MICROVIA entries to pad %.2f / hole %.2f" % (n, NEW_DIA,
                                                               NEW_DRILL))