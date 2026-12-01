"""Replace the PINNED / BIAS block in generators/placement.py with solved values.

WHY THIS IS A FILE AND NOT AN INLINE EDIT

The block being replaced is 40 lines of prose plus two dicts, and inline
PowerShell hosting python with quoted dict literals dies as a ParserError. Every
anchor is asserted to appear exactly once so a silent no-match cannot leave the
old coordinates in place -- which has happened twice in this project and both
times the next build reproduced the previous failure exactly.

The values come from generators/solve_floorplan.py, which converts the courtyard
BOXES a human reasons about into the footprint ORIGINS the packer wants. Doing
that by hand is what produced boxes that overlapped: J401's courtyard centre sits
1.415 mm below its origin, and a rotated DRAM moves that offset into the other
axis.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "placement.py")

NEW = '''PINNED = {
    # EVERY COORDINATE HERE IS A FOOTPRINT ORIGIN, NOT A COURTYARD CENTRE.
    # Generators solve_floorplan.py derives these from the boxes below and prints
    # the block; pasting its output here is the only supported way to change a
    # pinned position, because hand-adding half a courtyard size silently
    # produced overlapping parts (J401's courtyard centre is 1.415 mm below its
    # origin, and a rotated DRAM moves that offset into the other axis).

    # ---- the compute cluster: DDR straddling the SoC, all on the top edge ----
    # The RK3562's 74 DDR3 balls are ALL on its top edge, so the DRAMs belong
    # above it. At rot 0 a DRAM is 8.05 x 14.05 and does not fit the 9.8 mm strip
    # between the board edge and the SoC; at rot 90 it is 14.05 x 8.05. Their
    # courtyards are 0.20 mm apart, so both byte lanes sit almost directly under
    # their own balls with a straight escape.
    "U201": (13.93,  5.17, 90, "F"),   # DQ0-15   box  6.90..20.95, 1.15..9.20
    "U202": (28.18,  5.17, 90, "F"),   # DQ16-31  box 21.15..35.20, 1.15..9.20
    "U1":   (21.05, 17.30,  0, "F"),   # RK3562   box 14.08..28.03, 10.33..24.28

    # ---- USB-C dead centre on the bottom edge, mating face to the edge ----
    # Its position is a mechanical constraint on the enclosure, not a routing
    # preference: 8.99 mm wide at x centre 21.05 against a board centre of 21.00.
    "J401": (21.05, 36.07,  0, "F"),   # box 16.55..25.55, 33.78..41.18

    # ---- MIPI ribbons: vertical, left and right, flanking the SoC ----
    # They are 19.9 and 15.9 mm wide and cannot sit horizontally beside the
    # USB-C (19.9 + 9.9 + 15.9 = 45.7 mm against 41.1 mm usable), and the SoC's
    # DSI and CSI balls both face the bottom edge, so the vertical edges are the
    # only placement that does not send 20 lanes around the board.
    "J901":  ( 4.88, 20.92, 90, "F"),  # DSI 30-pin box  0.50.. 5.90, 11.30..30.75
    "J1001": (36.45, 21.02, 90, "F"),  # CSI 22-pin box 35.60..41.00, 13.30..28.75

    # ---- radios and storage on the BACK, away from the MIPI pairs ----
    "U601": ( 7.03,  7.03,   0, "B"),  # AP6256       box  1.00..13.05,  1.00..13.05
    "U701": (31.12,  8.28, 180, "B"),  # HT-HC01-V2   box 21.60..40.65,  1.00..15.55
    "U501": ( 6.78, 26.52, 180, "B"),  # eMMC         box  1.00..12.55, 20.00..33.05
    "U301": (18.52, 30.52,   0, "B"),  # RK809-5      box 15.00..22.05, 27.00..34.05
}

SIDE_OF = {r: v[3] for r, v in PINNED.items()}

# Bias rectangles: (x0, y0, x1, y1) scanned first, whole-side fallback.
# These are for parts the packer still places itself, so they are boxes, not
# origins, and the packer centres each courtyard inside its box.
BIAS = {
    # Passives follow their anchor: decoupling stays with its own rail, and the
    # USB-C's parts stay near the connector rather than drifting to the far side.
    "U402":  (22.00, 26.00, 32.00, 34.00),  # charger, near the USB-C vbus
    "U403":  (33.00, 26.00, 41.00, 34.00),  # 3V3 buck-boost, top of the back
    "U404":  (22.00, 34.00, 30.00, 41.00),  # fuel gauge, back, by the battery
    "U405":  (15.00, 36.00, 21.00, 41.00),  # USB2 mux, back, under the USB-C
    "U401":  (28.00, 36.00, 35.00, 41.00),  # Type-C CC controller, by USB-C
    "Y101":  (14.00, 26.00, 21.00, 31.00),  # 24 MHz crystal, at the SoC corner
    "Y301":  (15.00, 22.00, 22.00, 27.00),  # PMIC 32k, by the PMIC
    "U1101": (33.00, 14.00, 41.00, 22.00),  # speaker amp, back, quiet corner
    "U1103": (33.00, 34.00, 40.00, 41.00),  # I2S mic, far corner from speakers
    "U203":  ( 1.00, 20.00,  9.00, 26.00),  # VTT regulator, by the DRAM field
}
'''

src = io.open(PATH, encoding="utf-8").read()
start = src.index("PINNED = {")
# The block ends where the ORDER list begins; BIAS and SIDE_OF are rebuilt above.
end = src.index("ORDER = [")
head, tail = src[:start], src[end:]
old = src[start:end]
assert "SIDE_OF" in old and "BIAS" in old, "the replaced block is not what I think"
assert old.count("PINNED = {") == 1, "PINNED appears more than once in the block"

out = head + NEW + "\n" + tail
assert out != src
io.open(PATH, "w", encoding="utf-8", newline="\n").write(out)
print("placement.py: PINNED/BIAS block replaced (%d -> %d bytes)"
      % (len(src), len(out)))