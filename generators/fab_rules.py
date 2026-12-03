"""The chosen fabricator's via rules, cited, with the checks that follow from them.

WHY THIS FILE EXISTS SEPARATELY FROM THE TESTS. Both `test_via_aspect.py` and
`test_via_legal.py` previously hard-coded an 8:1 aspect ceiling for through vias.
That number is the common *mechanical* rule of thumb, and it is not what the
fabricator we are quoting says. Encoding a guess in a test makes the test look
authoritative while it enforces a rule nobody agreed to -- and it produced a
wrong headline ("113 vias cannot be fabricated") that I put in a commit message
before checking the shop's own capability page.

THE CITED RULES (JLCPCB HDI capability, primary source, fetched 2026-12-03):

  jlcpcb.com/capabilities/pcb-capabilities  (Rigid PCB Capabilities, HDI row)
    盲孔 Blind Via Diameter      0.075 - 0.15 mm      laser drilled
    Buried Via Diameter (standard)  multiple 0.15 - 0.55 mm  mechanical, resin filled
    Buried Via Diameter (extreme)   down to 0.10 mm, ONLY when the dielectric the
                                    mechanical buried via penetrates is <= 1.0 mm

  jlcpcb.com/help/article/hdi-pcb-capabilities-faq  (HDI FAQ, last updated 2026-11-09)
    Q6  "The aspect ratio for mechanical buried vias and through vias must be
         <= 16:1. We can process HDI boards up to 2.4 mm thick, with a
         corresponding minimum through-hole size of 0.15 mm."
    Through-Hole Diameter (C)  >= 0.15 mm, mechanical, pad >= +0.10 mm
    Blind Via Diameter (A)     0.075 - 0.15 mm, laser, pad >= +0.15 mm
    Blind-Via Dielectric (G)   0.05 - 0.127 mm
    Buried-Via Core (H)        >= 0.30 mm
    Q5  "The blind-via thickness-to-diameter ratio must be <= 1:1 ... with a
         0.1 mm dielectric thickness, the minimum blind-via diameter is 0.1 mm."
    Q9  annular ring for blind/buried >= 0.075 mm (pad >= hole + 0.15 mm)

So, on this board's real 1.60 mm stack:

  THROUGH  0.15 mm drill is the FLOOR (not the aspect, which allows 16:1).
           1.60 / 0.15 = 10.7:1  -> inside 16:1, legal.
           1.60 / 0.20 = 8.0:1   -> legal, and 0.20 is a standard drill.
           1.60 / 0.10 = 16.0:1  -> aspect is at the limit, BUT 0.100 mm is below
                                    the 0.15 mm mechanical through-hole minimum,
                                    and a laser cannot drill through the board.
                                    This is the actual defect, not the aspect.

  LASER BLIND  0.10 mm drill is legal ONLY across an OUTER dielectric of
           0.05..0.127 mm, i.e. F.Cu->In1.Cu (0.100 mm) or In6.Cu->B.Cu. The
           ratio must be <= 1:1 so 0.10 mm hole over 0.10 mm dielectric is exactly
           at the limit and is the documented default laser size.

  BURIED   needs core thickness >= 0.30 mm and a drill of 0.15 mm, or 0.10 mm
           only within the <= 1.0 mm extreme rule. On this stack the In-
           to-In prepregs are 0.200 mm and the only 0.320 mm core is In3->In4,
           so most inner-to-inner spans on this board are NOT legal buried vias.

Everything here is a pure function so the tests can import it without pcbnew.
"""
from collections import namedtuple

Rule = namedtuple("Rule", "key order probe max_depth_mm min_drill_mm max_drill_mm why")

HOLES = [
    Rule("through", 1, "F.Cu->B.Cu", 1.60, 0.15, 0.55,
         "mechanical through via: drill >= 0.15 mm, aspect <= 16:1"),
    Rule("laser_top", 2, "F.Cu->In1.Cu", 0.127, 0.075, 0.15,
         "laser blind via: drill 0.075-0.15 mm, depth 0.05-0.127 mm, ratio <= 1:1"),
    Rule("laser_bot", 3, "In6.Cu->B.Cu", 0.127, 0.075, 0.15,
         "laser blind via from the back, same rules as the front"),
    Rule("buried_core", 4, "core, both ends internal", 1.0, 0.10, 0.55,
         "mechanical buried via: core >= 0.30 mm, 0.10 mm only if depth <= 1.0 mm"),
    Rule("skip", 5, "one end outer, skips >=2 inner layers", 1.0, 0.15, 0.55,
         "a skip via is produced as stacked blind+buried, so each leg must be "
         "legal on its own; the router may not emit it as one hole"),
]

MAX_THROUGH_ASPECT = 16.0
MAX_LASER_ASPECT = 1.0
MAX_BURIED_CORE_ASPECT = 1.0 / 0.10 * 0.10  # informational only
MIN_CORE_MM = 0.30

# Finished board thickness, mm. The 16:1 ceiling is quoted against THIS for a
# through hole, not against the copper span between the two outer planes (which
# is 0.035 mm short at each surface).
BOARD_THICKNESS = 1.60

# This board's copper planes, mm from the top surface (dielectric + 0.035 foil).
LAYER_Z = {
    "F.Cu": 0.000, "In1.Cu": 0.135, "In2.Cu": 0.370, "In3.Cu": 0.605,
    "In4.Cu": 0.960, "In5.Cu": 1.195, "In6.Cu": 1.430, "B.Cu": 1.565,
}
ORDER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]

# Depth of the ONLY core on this stack, and of each prepreg.
CORE_MM = 0.320  # In3.Cu -> In4.Cu


def span_mm(top, bot):
    return abs(LAYER_Z[bot] - LAYER_Z[top])


# Dielectric thickness between two COPPER PLANES, mm. This is what the
# fabricator's laser rules are quoted against: "the dielectric thickness of the
# blind via must be 0.05-0.127 mm". `span_mm` above is the copper-to-copper
# distance and is 0.035 mm larger at each end because it includes the foil, so
# comparing span_mm against 0.127 reported this board's F.Cu->In1.Cu laser via
# (0.100 mm dielectric) as "depth 0.135 mm exceeds 0.127 mm" -- a false failure
# caused by my own measurement, not by the board.
DIELECTRIC_MM = {
    ("F.Cu", "In1.Cu"): 0.100,
    ("In1.Cu", "In2.Cu"): 0.200,
    ("In2.Cu", "In3.Cu"): 0.200,
    ("In3.Cu", "In4.Cu"): 0.320,   # the only core
    ("In4.Cu", "In5.Cu"): 0.200,
    ("In5.Cu", "In6.Cu"): 0.200,
    ("In6.Cu", "B.Cu"): 0.100,
}


def dielectric_mm(top, bot):
    """Dielectric thickness between two copper planes, in mm."""
    a, b = ORDER.index(top), ORDER.index(bot)
    if a > b:
        a, b = b, a
    total = 0.0
    for i in range(a, b):
        total += DIELECTRIC_MM[(ORDER[i], ORDER[i + 1])]
    return total


def is_outer(layer):
    return layer in ("F.Cu", "B.Cu")


def judge(top, bot, drill_mm):
    """Return (kind, ok, reason). Pure; no pcbnew."""
    if top not in LAYER_Z or bot not in LAYER_Z:
        return "unknown", False, "layer not in the stackup"
    a, b = ORDER.index(top), ORDER.index(bot)
    if a > b:
        top, bot, a, b = bot, top, b, a
    # Copper-to-copper, used for the aspect of a hole that passes through every
    # layer; dielectric-only, used everywhere the rule is quoted against
    # dielectric (laser blind depth, buried depth).
    depth = span_mm(top, bot)
    diel = dielectric_mm(top, bot)
    aspect = depth / drill_mm if drill_mm > 0 else 999.0

    # 1. Full through hole.
    if top == "F.Cu" and bot == "B.Cu":
        through_aspect = BOARD_THICKNESS / drill_mm if drill_mm > 0 else 999.0
        if drill_mm < 0.15:
            return ("through", False,
                    "0.100 mm through-hole is below the 0.15 mm mechanical "
                    "minimum; a laser cannot drill through the whole board")
        if drill_mm > 0.55:
            return ("through", False, "%.3f mm exceeds the 0.55 mm maximum" % drill_mm)
        if through_aspect > MAX_THROUGH_ASPECT:
            return ("through", False, "%.1f:1 exceeds 16:1" % through_aspect)
        return ("through", True, "%.1f:1, drill %.3f mm" % (through_aspect, drill_mm))

    # 2. Laser blind from an outer surface to the FIRST inner layer.
    if top == "F.Cu" and b == 1:
        if not (0.075 <= drill_mm <= 0.15):
            return ("laser_top", False,
                    "%.3f mm is outside the laser range 0.075-0.15" % drill_mm)
        if diel > 0.127 + 1e-9:
            return ("laser_top", False,
                    "dielectric %.3f mm exceeds 0.127 mm" % diel)
        if drill_mm / diel < MAX_LASER_ASPECT - 0.01:
            return ("laser_top", False,
                    "%.2f:1 depth:diameter exceeds the 1:1 laser ratio"
                    % (diel / drill_mm))
        return ("laser_top", True,
                "laser %.3f mm hole, %.3f mm dielectric, %.2f:1"
                % (drill_mm, diel, diel / drill_mm))
    if bot == "B.Cu" and a == len(ORDER) - 2:
        if not (0.075 <= drill_mm <= 0.15):
            return ("laser_bot", False,
                    "%.3f mm is outside the laser range 0.075-0.15" % drill_mm)
        if diel > 0.127 + 1e-9:
            return ("laser_bot", False,
                    "dielectric %.3f mm exceeds 0.127 mm" % diel)
        if drill_mm / diel < MAX_LASER_ASPECT - 0.01:
            return ("laser_bot", False,
                    "%.2f:1 exceeds the 1:1 laser ratio" % (diel / drill_mm))
        return ("laser_bot", True,
                "laser %.3f mm hole, %.3f mm dielectric, %.2f:1"
                % (drill_mm, diel, diel / drill_mm))

    # 3. Both ends internal: must cross the core, and the core is 0.320 mm.
    if not is_outer(top) and not is_outer(bot):
        crosses_core = a <= 3 and b >= 4          # In3..In4 boundary
        if not crosses_core:
            return ("buried", False,
                    "%s->%s does not cross the %.3f mm core; it spans prepreg "
                    "only, which JLC cannot plate as a buried via (core >= 0.30 mm)"
                    % (top, bot, CORE_MM))
        if drill_mm < 0.15 and diel > 1.0:
            return ("buried", False,
                    "%.3f mm drill only allowed when dielectric <= 1.0 mm; here "
                    "%.3f mm" % (drill_mm, diel))
        if drill_mm < 0.10:
            return ("buried", False, "%.3f mm below the 0.10 mm extreme minimum" % drill_mm)
        if drill_mm < 0.15:
            return ("buried", True,
                    "extreme 0.10 mm buried, dielectric %.3f mm <= 1.0 mm" % diel)
        return ("buried", True, "buried %.3f mm across the core" % drill_mm)

    # 4. One end outer, skips inner layers.
    return ("skip", False,
            "%s->%s skips inner layers and is not a single hole; it must be drawn "
            "as stacked blind+buried vias, each leg legal on its own" % (top, bot))


def best_through_drill():
    """Smallest through drill that satisfies the 0.15 mm floor, in mm."""
    return 0.15


def drill_for_aspect(aspect_target, thickness=1.60):
    return thickness / aspect_target