"""Final big-part floorplan, computed from the measured pad boxes.

MEASURED (pads only), plus PAD_RING 0.25 mm on every side:

    MT41K512M16     12.39 x 6.79  -> 12.89 x 7.29 at rot 90
    RK3562          13.25 x 13.25 -> 13.75 x 13.75
    AFC01-S30       4.23 x 19.90  ->  4.73 x 20.40 at rot 90
    AFC01-S22       4.13 x 15.90  ->  4.63 x 16.40 at rot 90
    afc01_s40      24.90 x 4.13   -> 25.40 x 4.63
    TYPE-C-31-M-12  9.86 x 6.49   -> 10.36 x 6.99  (mating face 1.9 below centre)
    AP6256         13.28 x 13.28  -> 13.78 x 13.78
    KLM8G1GETF      6.75 x 6.75   ->  7.25 x  7.25
    RK809-5         7.56 x 7.56   ->  8.06 x  8.06
    HT-HC01-V2     18.00 x 13.50  -> 18.50 x 14.00
    BQ25895         4.45 x 4.45   ->  4.95 x  4.95

THE FRONT, TOP BAND (y 30.66..37.95)
    12.89 + 0.70 + 13.75 + 0.70 + 12.89 = 40.93 mm of the 41.1 mm usable width.
    cx 6.95 / 21.05 / 35.15, cy 34.30. That leaves 4.15 mm of board above the
    DDR packages for their escape field.

THE FRONT, BOTTOM BAND (y 0.5..24.7)
    J901 DSI   cx 3.10  -> x  0.74.. 5.47, y  6.0..26.4  (left edge)
    J1001 CSI  cx 38.99 -> x 36.68..41.30, y  8.4..24.8  (right edge)
    J401 USB-C cx 21.05 -> x 15.87..26.23, y  0.7.. 7.7  (bottom centre)
    J1201 does not fit on the front: it is 25.40 wide and the only front space
    left beside J401 is 15 mm. It goes on the BACK, under the USB-C's right
    shoulder, where a ribbon has room to leave the board edge.

THE BACK, TOP (modules)
    U701 HaLow  cx 10.50 -> x  1.25..19.75, y 27.20..41.20  (left, antenna clear)
    U601 AP6256 cx 29.40 -> x 22.51..36.29, y 27.20..40.98  (right of it)
    U501 eMMC   below AP6256, cx 34.00 -> x 30.38..37.63

THE BACK, BOTTOM (power + the PCIe ribbon)
    U402 BQ25895 cx  5.30 -> x  2.83.. 7.78, y  2.00.. 6.95
    U301 RK809   cx 12.60 -> x  8.57..16.63, y  2.60..10.66
    J1201 PCIe   cx 28.90 -> x 16.20..41.60, y  1.30.. 5.93
"""

import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "bigfloor.py")

PLAN = '''PLAN = [
    # ref      side    cx     cy     rot  why
    ("U201",   "F",    6.95, 34.30,  90,  "DDR low 16 bits, left of the SoC, top edge"),
    ("U1",     "F",   21.05, 34.30,   0,  "SoC, top centre"),
    ("U202",   "F",   35.15, 34.30,  90,  "DDR high 16 bits, right of the SoC, top edge"),
    ("J901",   "F",    3.10, 16.20,  90,  "MIPI DSI FPC, left edge, vertical"),
    ("J1001",  "F",   38.99, 16.60,  90,  "MIPI CSI FPC, right edge, vertical"),
    ("J401",   "F",   21.05,  4.20,   0,  "USB-C, bottom centre, mating face down"),
    ("J1201",  "B",   28.90,  3.60,   0,  "PCIe ribbon, BACK, leaves over the bottom edge"),
    ("U701",   "B",   10.50, 34.20,   0,  "HaLow module, back, left, antenna edge clear"),
    ("U601",   "B",   29.40, 34.10,   0,  "Wi-Fi/BT module, back, right of HaLow"),
    ("U501",   "B",   34.00, 19.50,   0,  "eMMC, back, right, free of both modules"),
    ("U402",   "B",    5.30,  4.50,   0,  "BQ25895 charger, back, at the USB-C power entry"),
    ("U301",   "B",   12.60,  6.60,   0,  "RK809-5, back, beside the charger"),
]'''

# Strips live in the gaps the plan leaves, same side as the part they serve.
STRIPS = '''STRIPS = [
    # The DDR3 strips are the thing the user asked for: rail entry, not leftover
    # space. One under each DRAM's own ball field, one under the SoC's power balls.
    ("ddr_west", "F", 0.70, 22.60, 13.90, 27.60,
     "DDR3 0.1uF field + bulk for U201, front, directly below its ball field"),
    ("ddr_east", "F", 28.20, 22.60, 41.40, 27.60,
     "DDR3 0.1uF field + bulk for U202, front, directly below its ball field"),
    ("soc_south", "F", 14.30, 22.60, 27.80, 27.60,
     "SoC VDD_LOGIC/VDD_CPU bulk, straight into the bottom power balls"),
    ("pmic_in", "B", 17.20, 1.20, 21.60, 8.60,
     "VCC3V3_SYS bulk at the RK809 input, shortest path to VCC1..VCC9"),
]'''


def main():
    src = io.open(P, encoding="utf-8").read()
    i = src.index("\nPLAN = [")
    j = src.index("def _find_fp(nick):")
    # Everything between the plan and _find_fp() is the STRIPS block plus any
    # comments above it; the header comment block ends at "\nPLAN = [".
    out = src[:i] + "\n" + PLAN + "\n\n" + STRIPS + "\n\n\n" + src[j:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(out)
    print("rewrote PLAN and STRIPS (%d -> %d bytes)" % (len(src), len(out)))


if __name__ == "__main__":
    main()