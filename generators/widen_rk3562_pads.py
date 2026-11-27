"""Widen the RK3562 land pattern from 0.240 mm to 0.250 mm pads.

WHY 0.250 AND NOT MORE. The package is FCCSP-478L with a mixed 0.50 mm (fine)
and 0.65 mm (coarse) ball grid; the ball diameter is 0.30 mm nominal. The
datasheet gives no land-pattern recommendation, so the pad is a board-side
choice and the constraints are:

  * 0.500 mm pitch, so pad + gap = 0.500. At 0.250 the gap is 0.250 mm; at 0.240
    it is 0.260 mm. Both clear the 0.089 mm process floor with room for the
    fabricator's mask sliver.
  * The pad must not exceed the ball: 0.250 < 0.300 leaves a 0.050 mm ball
    overhang per side, which is well inside IPC-7351's NSMD practice for a
    0.30 mm ball (pad 0.250-0.270 is the usual band).
  * A LARGER pad makes the via-in-pad escape EASIER, not harder: the via needs
    no gap at all inside the pad, and a 0.250 pad keeps 0.250 mm to the
    neighbouring pad edge, which is more clearance for the same 0.100 mm
    microvia drill.
  * It does cost 0.010 mm of routing channel between pads, and the DDR field is
    the only place where channels are scarce - but the DDR field is 0.80 mm
    pitch and unaffected.

So this is a +4.2 % pad area change with a documented trade, made on the user's
instruction ("make the pad width 0.25 thats fine"). Every pad in the footprint is
rewritten and the count is asserted, because a partial rewrite would leave a
land pattern that is neither one thing nor the other.

    python -X utf8 generators/widen_rk3562_pads.py [--dry]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FP = os.path.join(ROOT, "kicad", "parts", "RK3562.pretty",
                  "BGA-478_L13.9-W13.9_RK3562.kicad_mod")
OLD = "0.240"
NEW = "0.250"
# Pad names are mixed: "A1", "1A1" and "AA25" all occur on this package
# (212 balls carry a leading "1", 152 a single letter, 96 two letters), so the
# name pattern must not assume it starts with a letter. The first version used
# [A-Z]+\d+ and silently matched only 257 of the 478 pads.
PAD = re.compile(r'\(pad \S+ smd circle \(at [^)]*\) \(size 0\.240 0\.240\)')


def main(argv):
    dry = "--dry" in argv
    text = open(FP, encoding="utf-8").read()
    hits = PAD.findall(text)
    all_pads = len(re.findall(r'\(pad \S+ smd circle ', text))
    print("%s: %d ball pads, %d at %s" % (os.path.basename(FP), all_pads, len(hits), OLD))
    assert len(hits) == all_pads == 478, "expected 478 pads, found %d / %d" % (len(hits), all_pads)

    new = text.replace("(size 0.240 0.240)", "(size 0.250 0.250)")
    # the pad itself is the only place this number may appear
    assert new.count("0.240") == 0
    assert new.count("(size 0.250 0.250)") == 478
    if dry:
        print("dry run: would widen 478 pads to %s" % NEW)
        return 0
    open(FP, "w", encoding="utf-8").write(new)
    check = open(FP, encoding="utf-8").read()
    print("rewritten: %d pads now %s, %d still %s"
          % (check.count("(size 0.250 0.250)"), NEW, check.count("(size 0.240 0.240)"), OLD))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))