"""Rewrite the floorplan tables in generators/placement.py.

Slices between two markers so the replacement cannot partially apply, and
asserts the markers were each found exactly once -- a patch that silently
matches nothing is how an earlier floorplan "fix" did nothing at all.
"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "generators", "placement.py")

NEW = '''# ---------------------------------------------------------------------------
# FLOORPLAN (user-specified 2026-12-01, and independently what the pins demand)
#
# The user's instruction: "ddr and soc are one chip and the others scramble
# around it. the usb-c is fixed at the bottom centre and the soc and ddr are
# fixed at the top-middle centre."
#
# That is also the only placement the package supports. Every DDR3 ball on the
# RK3562 sits on the TOP edge of the die -- measured band y -6.50..-3.90 across
# the full 13 mm width (generators/pin_geography.py) -- so the two DRAMs must be
# above the SoC. Measured before this change, with an annealer free to trade:
#   U1 to U201 edge gap 10.05 mm   (empty board between them)
#   U1 to U601 edge gap  0.30 mm   (the Wi-Fi module was closer than the RAM)
#   J401 at x 14.00..23.86, y 21.25..29.49 -- the USB-C sat dead centre, where
#   no cable could ever reach it.
# ---------------------------------------------------------------------------
PINNED = {
    # The compute cluster. Not centred on the board centre by accident: the
    # SoC is at x 21.05 (board centre) and the DRAM pair straddles it, 0.79 mm
    # apart, so both byte lanes are almost directly under their own balls.
    "U1":   (21.05, 17.30, 0, "F"),   # RK3562, 13.96 x 13.95
    "U201": (13.50,  4.65, 0, "F"),   # DQ0-15  (die DDR "A" half, top-left)
    "U202": (28.60,  4.65, 0, "F"),   # DQ16-31 (die DDR "B" half, top-right)
    # USB-C at the bottom centre, mating face ON the edge (y 41.60). Its body
    # occupies y 33.36..41.60, leaving the bottom-left and bottom-right corners
    # free for the two FPC connectors. This is the one part whose position is a
    # mechanical constraint on the enclosure, not a routing preference.
    "J401": (21.05, 37.48, 0, "F"),
}

SIDE_OF = {r: v[3] for r, v in PINNED.items()}

# Bias rectangles: (x0, y0, x1, y1) scanned first, whole-side fallback.
#
# The two MIPI FPC connectors are 19.9 and 15.9 mm wide, so they cannot sit
# horizontally in the bottom band next to a 9.9 mm USB-C (19.9 + 9.9 + 15.9 =
# 45.7 mm against 41.1 mm usable). They go vertically on the left and right
# edges, flanking the SoC, whose DSI/CSI balls are on the bottom edge.
BIAS = {
    "J901":  (0.50, 9.00, 9.00, 33.00),    # DSI 30-pin, vertical, left edge
    "J1001": (32.00, 9.00, 41.60, 33.00),  # CSI 22-pin, vertical, right edge
    # Radios on the BACK: their U.FL feeds then leave toward the side edges
    # without crossing the DDR field on the front.
    "U601":  (0.50, 25.00, 15.00, 41.60),  # AP6256, back, bottom-left
    "U701":  (25.00, 25.00, 41.60, 41.60), # HaLow,  back, bottom-right
    "U301":  (14.00, 25.50, 28.00, 41.60), # RK809-5 back, under USB-C
    "U501":  (14.00, 9.50, 28.00, 25.00),  # eMMC back, directly under the SoC
    "U402":  (0.50, 25.00, 10.00, 41.60),  # charger, back
}

# Packed into the middle, largest first. Compute cluster claims its rectangles
# before a radio can.
ORDER = [
    "U1", "U201", "U202",     # the compute cluster
    "J901", "J1001",          # MIPI ribbons, flanking
    "U601", "U701",           # radios
    "U301", "U501",           # PMIC and eMMC, both on the back
    "J401",                   # USB-C
    "SW401", "J402", "U402", "U1101", "U203", "D101", "U403", "J1101",
    "U1102", "U404", "U401", "U405", "U801", "Y101", "Y301", "Y601",
    "L301", "L302", "L303", "L304", "L305",
    "L401", "L402", "L501", "L601", "L701",
    "FB101", "FB601", "FB701",
    "TP101", "TP102", "TP103", "TP801", "TP802", "TP803", "TP804",
    "J601", "J701",
]

SIDES = {
    # Back side: power, storage and the radios. None of these needs a sight
    # line or a cable, and putting them on the back leaves the front for the
    # DDR field and the two ribbon connectors.
    "U301": "B", "U501": "B", "U203": "B", "U404": "B",
    "U601": "B", "U701": "B", "J701": "B",
    "J1101": "B", "J402": "B", "SW401": "B", "U402": "B", "U403": "B",
    "L301": "B", "L302": "B", "L303": "B", "L304": "B", "L305": "B",
    "U1101": "B", "FB701": "B", "L701": "B", "Y301": "B",
    # Front side: everything with a cable, an antenna feed or a sight line.
    "U1": "F", "U201": "F", "U202": "F", "J401": "F", "J901": "F",
    "J1001": "F", "J601": "F", "U401": "F", "L401": "F", "L402": "F",
    "U801": "F", "U405": "F", "D101": "F", "Y101": "F", "U1102": "F",
    "Y601": "F", "L601": "F", "FB601": "F", "FB101": "F",
}

# The DRAMs keep their long axis east-west so the two of them form one row
# immediately above the SoC's DDR balls, which is the shortest possible bus.
ROT = {
    "U201": 0,
    "U202": 0,
}

'''

OLD_START = "PINNED = {"
OLD_END = "PLACEMENT = PINNED"

s = io.open(P, encoding="utf-8").read()
assert s.count(OLD_START) == 1, "PINNED marker count %d" % s.count(OLD_START)
assert s.count(OLD_END) == 1, "PLACEMENT marker count %d" % s.count(OLD_END)

i = s.index(OLD_START)
j = s.index(OLD_END)
out = s[:i] + NEW + s[j:]
io.open(P, "w", encoding="utf-8", newline="\n").write(out)
print("patched %s: replaced %d chars with %d"
      % (os.path.relpath(P, ROOT), j - i, len(NEW)))