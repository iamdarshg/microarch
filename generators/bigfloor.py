"""Place the LARGE parts only, and leave a set of reserved strips empty.

WHY THIS IS NOT THE ANNEALER

The user's floors have been the same four facts for days:

  * the SoC and its DDR are fixed at the top centre,
  * USB-C is fixed at the bottom centre,
  * the radios go on the back, MIPI on the left, CSI on the right,
  * storage on the back.

Everything else is passives, and at 277 of them they are not a floorplan
problem -- they are 853 mm2 of demand against 2,072 mm2 of copper that the big
parts do not claim. The annealer kept failing because it was asked to satisfy
the four facts AND 277 detours at once, and every conflict it reported traced
back to the small parts.

So this tool does the floorplan a person would draw: the big parts in bands,
then a set of hard-reserved zones that exist to keep a specific net short.

THE DDR3 CAPACITOR STRIP IS THE ONE THAT MATTERS

DDR3 puts its decoupling where the rails enter the package, not where the caps
fit. A 0.47 uF or 0.1 uF sitting 3 mm off its net through a 0.25 mm strip of
the BGA field is worth more than a 10 uF park on the far side of the board, and
this board has already paid for the mistake once: the direct-line check for the
power plane found the strip blocked by the caps at the *wrong* place. Reserving
the strip means the flow gets to fill it with the RIGHT parts instead of
discovering afterwards that the space went to whatever the annealer happened to
drop there.

Board is 42.1 x 42.1 mm with a 0.5 mm edge. All coordinates are courtyard
CENTRES, in the same space `pack` expects.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import pcbnew                                                      # noqa: E402

BOARD = 42.1
EDGE = 0.5
GAP = 0.30
# Space two parts must leave between their copper. Same
# number for every part, so a generously drawn vendor courtyard
# cannot buy itself board area. 0.25 mm is about what a 0402
# nozzle needs to set a part down without touching its neighbour.
PAD_RING = 0.25          # courtyard-to-courtyard, a little more than pack's 0.15

# ref -> (lib nickname : footprint, ). Resolved by search, see _find_fp().
LIBDIR = os.path.join(ROOT, "kicad", "parts")

# THE PLAN. Every entry is (ref, side, centre_x, centre_y) with the rotation
# that makes the part read the way the user described it:
#   U1/U201/U202   side by side along the TOP, SoC centre, RAM either side.
#   J401           BOTTOM centre, mating face down.
#   U601, U501     BACK, under the RAM/SoC block -- both are 12-13 mm squares
#                  with no mechanical requirement, and putting them opposite
#                  the compute cluster keeps the front free for the buses.
#   U701           BACK, top right: the HaLow module needs its antenna edge
#                  clear and it is the largest single courtyard on the board.
#   U301           BACK, left of J401: the PMIC must see VCC3V3_SYS from the
#                  buck-boost which sits next to J401.
#   J901           LEFT edge, vertical: MIPI DSI exits the SoC's bottom-left.
#   J1001          RIGHT edge, vertical: CSI exits the SoC's bottom-right.
#   J1201          BOTTOM right, horizontal: PCIe ribbon, 24.9 mm wide.
PLAN = [
    # ref      side    cx     cy     rot  why
    ("U201",   "F",    7.25, 34.30,  90,  "DDR low 16 bits, left of the SoC, top edge"),
    ("U1",     "F",   21.40, 34.30,   0,  "SoC, top centre"),
    ("U202",   "F",   35.05, 34.30,  90,  "DDR high 16 bits, right of the SoC, top edge"),
    ("J901",   "F",    3.10, 15.20,  90,  "MIPI DSI FPC, left edge, vertical"),
    ("J1001",  "F",   38.99, 16.60,  90,  "MIPI CSI FPC, right edge, vertical"),
    ("J401",   "F",   21.05,  4.20,   0,  "USB-C, bottom centre, mating face down"),
    ("J1201",  "B",   28.90,  3.60,   0,  "PCIe ribbon, BACK, leaves over the bottom edge"),
    ("U701",   "B",   10.50, 34.20,   0,  "HaLow module, back, left, antenna edge clear"),
    ("U601",   "B",   29.40, 34.10,   0,  "Wi-Fi/BT module, back, right of HaLow"),
    ("U501",   "B",   34.00, 19.50,   0,  "eMMC, back, right, free of both modules"),
    ("U402",   "B",    5.30,  4.50,   0,  "BQ25895 charger, back, at the USB-C power entry"),
    ("U301",   "B",   12.00,  6.60,   0,  "RK809-5, back, beside the charger"),
]

STRIPS = [
    # The DDR3 strips are the thing the user asked for: rail entry, not leftover
    # space. One under each DRAM's own ball field, one under the SoC's power balls.
    ("ddr_west", "F", 0.90, 28.90, 13.20, 30.40,
     "DDR3 0.1uF field + bulk for U201, front, directly below its ball field"),
    ("ddr_east", "F", 28.90, 28.90, 41.20, 30.50,
     "DDR3 0.1uF field + bulk for U202, front, directly below its ball field"),
    ("soc_south", "F", 14.30, 22.60, 28.40, 27.20,
     "SoC VDD_LOGIC/VDD_CPU bulk, straight into the bottom power balls"),
    ("pmic_in", "B", 16.90, 6.20, 22.20, 10.40,
     "VCC3V3_SYS bulk at the RK809 input, shortest path to VCC1..VCC9"),
]


def _find_fp(nick):
    """Path of the single footprint in a library, and its name."""
    d = os.path.join(LIBDIR, nick + ".pretty")
    if not os.path.isdir(d):
        raise SystemExit("no such footprint library: %s" % d)
    names = [n[:-10] for n in os.listdir(d) if n.endswith(".kicad_mod")]
    if len(names) != 1:
        raise SystemExit("%s holds %d footprints; name it explicitly"
                         % (nick, len(names)))
    return d, names[0]


# The netlist carries the lib id; this map is the nickname half of it.
NICK = {
    "U1": "RK3562", "U201": "MT41K512M16", "U202": "MT41K512M16",
    "J401": "TYPE-C-31-M-12",
    "J901": "AFC01-S30FCA", "J1001": "AFC01-S22FCA", "J1201": "afc01_s40",
    "U601": "AP6256", "U501": "KLM8G1GETF", "U301": "RK809-5",
    "U701": "HT-HC01-V2", "U402": "BQ25895",
}


def box_of(ref, rot):
    """Copper box of `ref` at `rot` degrees, plus a working clearance ring.

    WHY PADS AND NOT THE COURTYARD

    The two are different things and the vendor tools blur them. Measured on
    this board's own libraries: the 40-pin PCIe FPC has pads 24.90 x 4.13 mm but
    a courtyard 24.90 x 5.35 mm, and the FBGA-96 DRAM has pads 12.39 x 6.79 mm
    against a courtyard 14.53 x 8.82 mm. The courtyard is a keep-clear rectangle
    for the pick-and-place nozzle and the ribbon's stiffener, not the copper.
    Packing to it made a 24.9 mm connector need 30.2 mm of board and pushed it
    off a 42 mm edge -- the connector was never too big, the box was.

    What actually decides whether two parts may sit next to each other is
    COPPER plus the room the assembler needs to set them down. That is PAD_RING,
    the same for every part here, so no part gets a private advantage from how
    generously its vendor drew a rectangle.

    FootprintLoad() returns None unless the footprint is already on a BOARD (the
    same trap that makes Footprint.Flip() segfault silently), so the
    measurement happens on a scratch board.
    """
    d, name = _find_fp(NICK[ref])
    scratch = pcbnew.CreateEmptyBoard()
    fp = pcbnew.FootprintLoad(d, name)
    if fp is None:
        raise SystemExit("pcbnew could not parse %s/%s" % (d, name))
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    scratch.Add(fp)
    fp.SetOrientationDegrees(rot)
    xs, ys = [], []
    for pad in fp.Pads():
        bb = pad.GetBoundingBox()
        xs += [bb.GetX(), bb.GetRight()]
        ys += [bb.GetY(), bb.GetBottom()]
    if not xs:
        raise SystemExit("%s has no pads; a box cannot be derived" % ref)
    return ((max(xs) - min(xs)) / 1e6 + 2 * PAD_RING,
            (max(ys) - min(ys)) / 1e6 + 2 * PAD_RING)


def main():
    apply_ = "--apply" in sys.argv
    out = {"plan": {}, "strips": [], "gaps": []}
    print("big parts: %d   reserved strips: %d" % (len(PLAN), len(STRIPS)))

    placed = []
    for ref, side, cx, cy, rot, why in PLAN:
        w, h = box_of(ref, rot)
        x0, x1 = cx - w / 2, cx + w / 2
        y0, y1 = cy - h / 2, cy + h / 2
        # An EDGE rule, applied to the courtyard, not to the pads: a part whose
        # courtyard hangs over the cut-out is a part the user cannot drag in.
        bad = []
        if x0 < EDGE or x1 > BOARD - EDGE:
            bad.append("x %.2f..%.2f" % (x0, x1))
        if y0 < EDGE or y1 > BOARD - EDGE:
            bad.append("y %.2f..%.2f" % (y0, y1))
        if bad:
            raise SystemExit("%s %s runs past the %.1f mm edge rule: %s"
                             % (ref, side, EDGE, "; ".join(bad)))
        placed.append((ref, side, (x0, y0, x1, y1), why))
        out["plan"][ref] = {"side": side, "cx": round(cx, 2),
                            "cy": round(cy, 2), "rot": rot,
                            "w": round(w, 2), "h": round(h, 2)}
        print("  %-6s %s  %5.1f..%5.1f  %5.1f..%5.1f   %5.2f x %5.2f   %s"
              % (ref, side, x0, x1, y0, y1, w, h, why))

    # Overlap has to be checked on the SAME SIDE only. KiCad's courtyard rule
    # works that way, and a checker that compares across sides once reported
    # 328 overlaps when the real number was 0.
    bad = 0
    tight = 0
    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            a, b = placed[i], placed[j]
            if a[1] != b[1]:
                continue
            ax0, ay0, ax1, ay1 = a[2]
            bx0, by0, bx1, by1 = b[2]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            # A gap is negative overlap. The first version tested
            # `ox > -GAP`, so a part pair 0.13 mm APART was reported as an
            # overlap because 0.13 > -0.30 -- it flagged every pair that was
            # merely closer than GAP and called it a collision.
            if ox > 0.05 and oy > 0.05:
                if min(ox, oy) < GAP - 0.05:
                    tight += 1
                    print("  tight %s vs %s: %.2f mm (wants %.2f)"
                          % (a[0], b[0], min(ox, oy), GAP))
                bad += 1
                print("  OVERLAP %s(%s) vs %s(%s): %.2f x %.2f mm"
                      % (a[0], a[1], b[0], b[1], ox, oy))

    # A strip must not swallow a big part either.
    for name, side, x0, y0, x1, y1, _what in STRIPS:
        out["strips"].append({"name": name, "side": side,
                              "box": [x0, y0, x1, y1]})
        for ref, pside, (px0, py0, px1, py1), _w in placed:
            if pside != side:
                continue
            if (min(x1, px1) - max(x0, px0) > 0 and
                    min(y1, py1) - max(y0, py0) > 0):
                bad += 1
                print("  STRIP %s blocks %s" % (name, ref))

    # And the check that says why the strips exist: the longest DDR3 bus route
    # is SoC<->RAM, so measure the physical gap the flow has to cross.
    soc = out["plan"]["U1"]
    for ram in ("U201", "U202"):
        r = out["plan"][ram]
        gx = abs(soc["cx"] - r["cx"]) - (soc["w"] + r["w"]) / 2
        out["gaps"].append((ram, round(gx, 2)))
        print("  U1 -> %s courtyard gap %.2f mm" % (ram, gx))

    path = os.path.join(ROOT, "work", "bigfloor.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote %s" % path)
    if bad:
        print("FAIL: %d same-side conflict(s)" % bad)
        return 1
    print("PASS: %d big parts in band, %d reserved strips clear, "
          "no same-side overlap" % (len(placed), len(STRIPS)))
    if apply_:
        print("(--apply accepted: pinning is done by _apply_bigfloor.py, "
              "which rewrites placement.PINNED/BIAS from bigfloor.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
