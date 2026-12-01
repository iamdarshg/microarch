"""Write the agreed floorplan into placement.py: four pinned parts, rest biased.

WHY ONLY FOUR PINS

The user's floorplan fixes the compute cluster and the USB-C, and says they may
move the big chips themselves anyway ("you dont need to be perfect with the
passives i may move the big chips around anwyays").  Pinning all ten big parts
was measured to fail for a reason that is not a bug in the floorplan:
refine.collides() tests DRILLED PADS against parts on the far side, and three of
those pairs are unavoidable when both ends are pinned --

    U1   (front) <-> U501 (back)  the eMMC's land pattern carries drilled pads
    U701 (back)  <-> U501 (back)  castellations are copper on both faces
    J901 (front) <-> U501 (back)  FPC mounting lugs are drilled

The packer resolves exactly these by placing one of the pair itself, so the
biased parts stay packable and the mechanically-constrained parts stay fixed.

COORDINATE SPACE: pack.build() reads a PINNED entry as the CENTRE of the part's
courtyard and subtracts the centre-minus-origin offset on the way out
(pack.py:365).  The four values below were solved from boxes and verified with
pack._clear() -- the same test that rejects a conflict at build time.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "placement.py")

NEW = '''PINNED = {
    # COORDINATE SPACE IS THE COURTYARD CENTRE, NOT THE FOOTPRINT ORIGIN.
    # pack.build() reads each entry as the centre of the part's courtyard and
    # subtracts the centre-minus-origin offset on the way out (pack.py:365), so
    # an ORIGIN here places every part one offset away from the plan.
    #
    # ONLY THE MECHANICALLY FORCED PARTS ARE PINNED. The radios, eMMC, PMIC and
    # FPC connectors are biased instead: refine.collides() tests DRILLED PADS
    # against parts on the far side, and pinning both ends of those pairs makes
    # an unavoidable conflict (eMMC drilled pads under the SoC, HaLow
    # castellations under the SoC, J901's mounting lugs under the eMMC). The
    # packer resolves those by placing one side itself.

    # ---- compute cluster: DDR straddling the SoC on the top edge ----
    # Every RK3562 DDR3 ball is on the SoC's TOP edge, so the DRAMs go above it.
    # At rot 90 a DRAM is 14.05 wide x 8.05 tall; at rot 0 it is 8.05 x 14.05 and
    # does not fit the strip between the board edge and the SoC. Their courtyards
    # are 0.46 mm apart, which clears the refiner's 0.25 mm tolerance.
    "U201": ( 13.80,   5.17,  90, "F"),  # DQ0-15   box  6.78..20.83, 1.15..9.20
    "U202": ( 28.31,   5.17,  90, "F"),  # DQ16-31  box 21.29..35.34, 1.15..9.20
    "U1":   ( 21.05,  17.30,   0, "F"),  # RK3562   box 14.08..28.03, 10.33..24.28

    # ---- USB-C dead centre on the bottom edge, mating face to the edge ----
    # A mechanical constraint on the enclosure, not a routing preference.
    "J401": ( 21.05,  37.48,   0, "F"),  # box 16.55..25.55, 33.78..41.18
}

SIDE_OF = {r: v[3] for r, v in PINNED.items()}

# Bias rectangles: (x0, y0, x1, y1) — the packer centres each courtyard inside
# its box and resolves the far-side drilled-pad conflicts itself.
BIAS = {
    # MIPI ribbons vertical on the left and right edges. They are 19.9 and
    # 15.9 mm wide, so they cannot sit horizontally beside a 9.9 mm USB-C
    # (45.7 mm against 41.1 mm usable), and the SoC's DSI and CSI balls both
    # face the bottom edge, so the vertical edges save 20 lanes a trip round
    # the board.
    "J901":  (0.60, 10.00, 8.00, 32.00),    # DSI 30-pin, left edge
    "J1001": (34.00, 10.00, 41.40, 32.00),  # CSI 22-pin, right edge

    # Radios on the BACK: their U.FL feeds then leave toward the side edges
    # without crossing the DDR field on the front.
    "U601":  (1.00, 1.00, 14.50, 15.00),    # AP6256, back top-left
    "U701":  (21.00, 25.50, 41.00, 41.00),  # HaLow,  back bottom-right
    "U501":  (1.00, 18.00, 13.00, 32.00),   # eMMC,   back left, clear of J901
    "U301":  (1.00, 33.00, 9.00, 41.40),    # RK809-5 back bottom-left

    # Power and audio, kept near the parts they serve.
    "U402":  (22.00, 26.00, 32.00, 34.00),  # charger, near the USB-C vbus
    "U403":  (32.00, 33.00, 41.00, 41.00),  # 3V3 buck-boost, back
    "U404":  (22.00, 34.00, 30.00, 41.00),  # fuel gauge, back, by the battery
    "U405":  (15.00, 36.00, 21.00, 41.00),  # USB2 mux, back, under the USB-C
    "U401":  (28.00, 34.00, 34.00, 41.00),  # Type-C CC controller, by USB-C
    "Y101":  (13.00, 26.00, 20.00, 31.00),  # 24 MHz crystal, at the SoC corner
    "Y301":  (10.00, 33.00, 16.00, 39.00),  # PMIC 32k, by the PMIC
    "U1101": (34.00, 17.00, 41.00, 25.00),  # speaker amp, quiet corner
    "U1103": (34.00, 26.00, 40.00, 33.00),  # I2S mic, far from the speakers
    "U203":  (26.00, 10.00, 33.00, 16.00),  # VTT regulator, by the DRAM field
}
'''

src = io.open(PATH, encoding="utf-8").read()
assert src.count("PINNED = {") == 1, "PINNED is defined more than once"
start = src.index("PINNED = {")
marker = "BIAS = {"
if marker not in src[start:]:
    raise SystemExit("BIAS block not found after PINNED")
bstart = src.index(marker, start)
# BIAS ends at the ORDER list.
oend = src.index("ORDER = [", bstart)
out = src[:start] + NEW + "\n" + src[oend:]
assert out.count('"U301":  (1.00, 33.00') == 1
assert out.count("PINNED = {") == 1 and out.count("BIAS = {") == 1
assert "ORDER = [" in out
io.open(PATH, "w", encoding="utf-8", newline="\n").write(out)
print("placement.py: 4 PINNED + %d BIAS (%d -> %d bytes)"
      % (NEW.count('": (') - 4, len(src), len(out)))