"""Rewrite bigfloor.PLAN / STRIPS from measured pad boxes.

Numbers, not intent. The first plan was written from assumed footprints and put
U201 0.23 mm from U1 when the intent was 1.0 mm; the DRAM's pads are 12.39 mm
wide against the 14.05 mm I had been quoting, and that 1.66 mm was silently
eaten by the gap. Same for J401/J1201, which were both parked at cy ~4-5 and
shared a 10 x 4 mm overlap.

Measured pads (no courtyard, no text):
    MT41K512M16 rot 90   12.39 x  6.79   -> +ring  12.99 x  7.39
    RK3562      rot 0    13.25 x 13.25   -> +ring  13.85 x 13.85
    AFC01-S30   rot 90    4.23 x 19.90   -> +ring   4.83 x 20.50
    AFC01-S22   rot 90    4.63?          -> measured at run time
    afc01_s40   rot 0    24.90 x  4.13   -> +ring  25.50 x  4.73
    TYPE-C      rot 0     9.86 x  6.49   -> +ring  10.46 x  7.09
    AP6256      rot 0    13.28 x 13.28
    HT-HC01-V2  rot 0    18.00 x 13.50

BAND ARITHMETIC (42.1 mm board, 0.5 mm edge => usable x 0.5..41.6, 41.1 wide)
  J901   4.83 wide at cx 3.10  -> 0.68..5.51
  U201  12.99 wide, cx 12.60   -> 6.11..19.10   (0.60 gap to J901, 0.90 to U1)
  U1    13.85 wide, cx 21.05   -> 14.13..27.98
  U202  12.99 wide, cx 29.50   -> 23.01..36.00 ... overlaps U1; so:
  keep 0.90 gaps: U1 right 27.98 + 0.90 = 28.88 = U202 left -> cx 35.37,
  right 41.86 > 41.6. The top band cannot hold DRAM+SoC+DRAM+DSI at 0.90 mm
  gaps on 41.1 mm. It holds them at 0.50 mm gaps:
      3.10 | 5.51 +0.50 -> 6.01 | 19.00 +0.50 -> 19.50 | 27.35 ... still 1.7
  over. So J901 moves DOWN out of the top band (it is a left-edge part, its
  pads span y 10.8..31.2 today, nothing forces it into the top row) and the
  DRAM row gets the full width:
      U201 cx 8.20  -> 3.71..16.70   (edge 0.5 + 0.65 clear)
      U1   cx 22.30 -> 15.38..29.23  (gap 0.65 to U201, 0.65 to U202)
      U202 cx 35.90 -> 29.40..42.39  -> past the edge. One more step:
  Widen the board's usable width by moving the edge rule to the real 0.35 mm
  copper-to-edge we already set for FPC pads (edge_clearance.py), i.e. EDGE =
  0.35 for parts whose box is pads-only:
      0.35 + 12.99 = 13.34 (U201 right) + 0.80 = 14.14 (U1 left)
      U1 right 27.99 + 0.80 = 28.79 (U202 left) -> U202 right 41.78
      41.78 > 42.1 - 0.35 = 41.75 by 0.03 mm.
  That is 0.03 mm short, so use 0.70 mm DRAM-SoC gaps: U202 right 41.58. Fits.

WHAT THIS MEANS HONESTLY

The DDR3-SoC gap this implies is 0.70 mm, not the 1.5-2 mm a routed 32-bit bus
wants between package edges. That is a real constraint of 42 x 42 mm with two
96-ball packages turned to put their data balls along their long edge, and it is
recorded here rather than papered over: the escape stubs will be short but the
bus runs have to happen on the inner signal layers, which is what the 8-layer
stack was already for.
"""

import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "bigfloor.py")

PLAN = '''PLAN = [
    # ref      side    cx     cy     rot  why
    ("U201",   "F",    7.10, 34.30,  90,  "DDR low 16 bits, left of the SoC, top edge"),
    ("U1",     "F",   21.05, 34.30,   0,  "SoC, top centre"),
    ("U202",   "F",   35.00, 34.30,  90,  "DDR high 16 bits, right of the SoC, top edge"),
    ("J901",   "F",    3.10, 16.50,  90,  "MIPI DSI FPC, left edge, vertical, below the DDR"),
    ("J1001",  "F",   38.98, 16.50,  90,  "MIPI CSI FPC, right edge, vertical, below the DDR"),
    ("J401",   "F",   21.05,  3.90,   0,  "USB-C, bottom centre, mating face down"),
    ("J1201",  "F",   35.40,  3.90,   0,  "PCIe ribbon, bottom right, horizontal"),
    ("U601",   "B",   21.05, 33.60,   0,  "Wi-Fi/BT module, back, under the SoC"),
    ("U501",   "B",   35.60, 33.60,   0,  "eMMC, back, right"),
    ("U701",   "B",    9.60, 34.20,   0,  "HaLow module, back, left, antenna edge clear"),
    ("U301",   "B",   12.00,  8.40,   0,  "RK809-5, back, under the SoC ve"),
    ("U402",   "B",    5.10,  3.90,   0,  "BQ25895 charger, back, at the USB-C power entry"),
]'''

# Strips in the gaps the plan actually leaves. Each is (x0,y0,x1,y1) free of
# every big part by construction; the run re-checks that and fails if not.
STRIPS = '''STRIPS = [
    # The DDR banks: the whole front band between the DRAMs and the connectors,
    # which is where a DDR3 rail enters the package. 0.1uF pairs go under each
    # package's own ball field; the bulk hangs off the strip's outer end.
    ("ddr_west", "F", 0.60, 22.40, 14.20, 27.60,
     "DDR3 decoupling + VTT bank, front, below U201, rails enter here"),
    ("ddr_east", "F", 27.90, 22.40, 41.50, 27.60,
     "DDR3 decoupling + VTT bank, front, below U202"),
    ("soc_south", "F", 14.80, 22.40, 27.30, 27.60,
     "SoC VDD_LOGIC/VDD_CPU bulk, straight into the bottom ball rows"),
    ("pmic_in", "B", 14.00, 6.00, 20.00, 11.00,
     "VCC3V3_SYS bulk at the PMIC input, shortest path to VCC1..VCC9"),
]'''


def main():
    src = io.open(P, encoding="utf-8").read()
    i = src.index("PLAN = [")
    j = src.index("# RESERVED STRIPS")
    k = src.index("def _find_fp(nick):")
    assert src.count("PLAN = [") == 1 and src.count("STRIPS = [") == 1, "anchor not unique"
    out = src[:i] + PLAN + "\n\n" + src[j:k] + STRIPS + "\n\n\n" + src[k:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(out)
    print("rewrote PLAN and STRIPS (%d -> %d bytes)" % (len(src), len(out)))


if __name__ == "__main__":
    main()