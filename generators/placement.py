"""Placement INTENT -- which edge, in which order, and why -- not coordinates.

WHY INTENT AND NOT POSITIONS

Two versions of this file carried hand-typed (x, y) for the big parts and both
produced collisions, because the courtyards are far larger than the package names
imply: the DSI FPC is 18.5 mm wide on a 40 mm board, the AP6256 is 12.4 mm
square, the HaLow module 17.1 x 12.6, the RK3562 13.6 mm square. Typing "J401 at
(6.0, 24.0)" and then discovering it clips the AP6256 above it is avoidable
work: the requirement was never the coordinate, it was "on the west edge, south
of the radio, with the button below it".

So this file states exactly that, and `pack.py` resolves it against the real
land patterns. Only the four antennas keep absolute coordinates, because a corner
is a real position and diagonal separation between the two radios is the whole
point.

THE ARGUMENTS, KEPT BECAUSE THEY ARE THE DESIGN

* J901 / J1001 on the NORTH edge. The display and camera ribbons leave the same
  face of the enclosure, and the SoC's DSI (unit 8) and CSI (unit 9) balls are on
  its north side, so these are also the shortest lane runs.
* J601 at the NORTH-WEST corner, J701 at the SOUTH-EAST corner. Diagonally
  opposite is the most isolation a 40 x 42 mm board can give between a 2.4/5 GHz
  radio and an 868/915 MHz one, and both end up as far as possible from the
  SoC/DDR cluster in the middle.
* U601 (AP6256) immediately inboard of J601, pointing away from the DDR.
  U701 (HaLow) immediately inboard of J701, away from the bucks.
* J401 on the WEST edge: USB-C is the only cable carrying 1.5 A and its body is
  9.3 mm wide, so it needs an edge cut-out. SW401 (power) and J402 (battery pack
  lead) follow it southwards down the same edge, so a finger reaches the button
  and the pack lead is short.
* The SoC and the two DRAMs are packed FIRST into the empty middle, because a
  32-bit DDR3L bus wants the three parts adjacent and nothing may sit between
  them -- that is the one placement constraint that decides whether the board
  routes at all.
* The PMIC, its five inductors and the eMMC go on the BACK, directly under the
  SoC: the bucks feed the SoC's own supply balls, so the shortest path is
  straight through the board, and 11 eMMC vias through the DDR return path would
  be 11 stubs in the one place that cannot afford them.
"""
BOARD_SIZE = (42.0, 42.0)
# Both numbers were 1.2/0.6 and both were charged ON TOP of the 0.15 mm ring that
# autoplace.fp_size already adds, so a 0402 needed 1.5 mm of clear board around
# it and the packer declared a 40 x 42 mm board full at 289 parts. The design
# rules are what decide real spacing (0.09-0.15 mm by net class), so these are
# only the coarse pre-pass numbers: keep them at the assembly house minimum.
EDGE = 0.5           # union-box keep-out = board edge rule
GAP = 0.15           # courtyard-to-courtyard spacing

# Absolute positions: only for the two ribbon connectors and the two antennas.
# Their place is a POINT -- an edge cut-out, a corner -- so it cannot be packed.
# Everything else, including the radios and the compute cluster, is packed inside
# a BIAS RECTANGLE (below): the rectangle is the design argument, the millimetres
# are arithmetic. Three earlier versions hand-typed coordinates for the radios and
# the SoC and produced collisions every time, because the courtyards (12.4 mm
# square AP6256, 13.6 mm square RK3562, 17.1 x 12.6 HaLow) are far larger than
# the package names imply.
# ---------------------------------------------------------------------------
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
    "TP805", "TP806", "TP807",
    "J601", "J701",
    # Added when the netlist was regenerated from the 2026-12-01 schematic:
    # these eleven were on the schematic but had no ORDER/SIDES entry, so the
    # packer refused to run at all ("11 parts have no side assigned"). They are
    # listed deliberately last: the compute cluster, the radios and the
    # connectors must claim their area first, and anything that genuinely has
    # no site is parked in the tray outside the outline rather than crashing.
    "U1201", "U1202", "U1103", "U1501", "J1301", "SW1301", "J1201",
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
    # Side for the eleven added with the 2026-12-01 netlist. The USB ESD and the
    # debug header belong on the front with the connector they serve; the IMU
    # and the recovery button go on the back to keep the front clear; the
    # ribbon header J1201 and the host-power switch go on the back.
    "U1201": "F", "J1301": "F", "SW1301": "B", "U1501": "B",
    "U1202": "B", "U1103": "B", "J1201": "B",
}

# The DRAMs must lie EAST-WEST. Their courtyard is 8.05 x 14.05 mm -- the
# FBGA-96 is 14.0 mm along the footprint's own axis -- so rot 0 stands it on
# end and it runs off the top edge (measured: "U201 pinned at (13.50, 4.65)
# with 8.05 x 14.05 mm runs off the 42 x 42 board"). At 90 it becomes
# 14.05 x 8.05 and the pair sits as one row above the SoC's DDR balls, which
# is the shortest bus the package allows.
ROT = {
    "U201": 90,
    "U202": 90,
}

PLACEMENT = PINNED
