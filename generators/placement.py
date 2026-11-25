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
PINNED = {
    # Two ribbon connectors on the north face, side by side. Their COURTYARDS are
    # 20.5 and 16.1 mm, not the 18.5/14.5 the packages are called: measured from
    # the land patterns, they take 36.6 mm of the 40 mm edge, which leaves no
    # corner for an antenna. That is why J601 sits on the west edge instead.
    "J901":  (11.45, 3.5, 0, "F"),
    "J1001": (30.35, 3.5, 0, "F"),
    # THE ANTENNAS ARE NOT PINNED. They are U.FL cable connectors, so their
    # place is "next to the radio" and not a corner coordinate; pinning them was
    # what left the AP6256 19 mm and the HaLow module 28 mm from their own feeds,
    # because the connector was locked while the module could only move. They
    # are packable parts with a bias next to their radio, and the annealer's
    # proximity term then closes the gap.
}

SIDE_OF = {r: v[3] for r, v in PINNED.items()}

# Bias rectangles: (x0, y0, x1, y1) the packer scans first for that part, falling
# back to the whole side if it does not fit. Each carries its reason.
BIAS = {
    # DISJOINT RECTANGLES, AND THE COMPUTE CLUSTER GETS ITS OWN.
    # A part whose bias is blocked silently falls back to a whole-side scan,
    # which is how an earlier pass ended up with the SoC at the north-east and
    # both DRAMs at the south-west -- a 32-bit bus running diagonally across the
    # board. So these rectangles do not touch, and the packer is asked for the
    # SoC and its two DRAMs before anything else can claim the middle.
    "U1":   (8.0, 16.0, 24.0, 30.0),
    "U201": (24.0, 6.0, 40.0, 19.0),
    "U202": (24.0, 19.0, 40.0, 32.0),
    # AP6256 low in the south-west, inboard of the Wi-Fi antenna on the west
    # edge; the HaLow module takes the south-east on the BACK, inboard of its
    # own antenna -- opposite corners, opposite sides, 20 mm of board between
    # a 2.4/5 GHz radio and a 900 MHz one.
    "U601": (2.0, 27.0, 18.0, 40.0),
    "J601": (0.5, 22.0, 7.0, 31.0),
    "U701": (20.0, 27.0, 38.0, 40.0),
    "J701": (32.0, 21.0, 39.5, 30.0),
    # USB-C and the charger chain on the west edge, below the display ribbon and
    # above the radio: 1.5 A VBUS and a 90 ohm pair both want a short run.
    "J401": (0.5, 6.0, 12.0, 15.0),
    "U402": (0.5, 15.0, 9.0, 21.0),
}

# Packed into the middle, largest first. The DRAMs follow the SoC immediately
# because the DDR bus wants them adjacent.
ORDER = [
    # The big parts whose position is an argument about routing, not area.
    # COMPUTE FIRST. The SoC and its two DRAMs are the one cluster whose
    # adjacency decides whether the board routes at all, so they claim their
    # rectangles before a radio can; placing the 13.9 mm AP6256 first is what
    # pushed the SoC out of its bias on the previous pass.
    "U1",        # RK3562 13.6 square
    "U201",      # DRAM low  7.0 x 12.6
    "U202",      # DRAM high
    "U601",      # AP6256 12.4 square, inboard of its antenna
    "U701",      # HaLow 17.1 x 12.6, inboard of its antenna
    "U301",      # RK809-5 7.4 square   (back, under the SoC)
    "U501",      # eMMC 7.1 square      (back)
    "J401",      # USB-C 9.3 x 5.5
    "SW401",     # PWR button 6.6 x 4.3
    "J402",      # battery 7.3 x 2.9
    "U402",      # charger 4.4 square
    "U1101",     # amp
    "U203",      # TPS51200 VTT termination, beside the DRAMs
    "D101",      # status LED
    "U403",      # buck-boost
    "J1101",     # speaker
    "U1102",     # mic
    "U404",      # fuel gauge
    "U401",      # HUSB238
    "U405",      # USB mux
    "U801",      # ESD
    "Y101",      # 24 MHz
    "Y301",      # 32.768 kHz
    "Y601",      # 37.4 MHz
    "L301", "L302", "L303", "L304", "L305",   # buck inductors
    "L401", "L402", "L501", "L601", "L701",
    "FB101", "FB601", "FB701",
    "TP101", "TP102", "TP103", "TP801", "TP802", "TP803", "TP804",
    "J601", "J701",
]

SIDES = {"U301": "B", "U501": "B", "U203": "B", "U404": "B",
         # The front carried 2067 mm2 of parts on a 40 x 42 mm board -- 123% of
         # its area -- because every connector defaulted to it. These five do
         # not actually need to be seen from the top: the speaker and battery
         # leads exit sideways through a case slot, the power button is reached
         # through a side hole, and the charger chain sits under the front-side
         # USB-C it serves. Moving them leaves the front at 50% for the SoC,
         # its two DRAMs and the radio, and leaves room for the DDR fan-out.
         "J1101": "B", "J402": "B", "SW401": "B", "U402": "B", "U403": "B",
         "L301": "B", "L302": "B", "L303": "B", "L304": "B", "L305": "B",
         "U1101": "B", "FB701": "B", "L701": "B",
         "U701": "B", "J701": "B",
         # Front: everything with a cable, an antenna feed or a sight line.
         "U601": "F", "J601": "F", "J401": "F", "J701": "B", "J901": "F", "J1001": "F",
         "U401": "F", "L401": "F", "L402": "F",
         "U801": "F", "U405": "F", "D101": "F",
         "Y101": "F", "U1102": "F", "Y601": "F", "L601": "F",
         "FB601": "F", "FB101": "F", "Y301": "B", "U1101": "B"}

# The DRAMs keep their long axis north-south so the two of them form one
# vertical daisy chain on the address bus.
ROT = {
    "U201": 0,
    "U202": 0,
}

PLACEMENT = PINNED
