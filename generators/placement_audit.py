"""Placement audit: where the large parts actually are, and how far apart.

Written to answer three specific challenges with numbers instead of memory:
  * is the USB-C receptacle at a board edge, or stranded mid-board?
  * are the two DDR3L dies adjacent to the SoC, or across the board?
  * is the Wi-Fi module closer to the SoC than the DRAM is?

Also reports, for every pair that has a length-matched bus between it, the
minimum edge-to-edge distance -- because that distance is the bus length, and
for DDR3-1600 at 42 mm it decides whether the design can work at all.

    python -X utf8 generators/placement_audit.py [board]
"""
import math
import sys

import pcbnew

MM = 1000000.0
BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"

# The parts whose position is a design decision rather than a packing result.
MAJOR = ["U1", "U201", "U202", "U501", "U601", "U701", "J401", "J901",
         "J1001", "U301", "U402", "U403", "U1101", "U1501", "J1201"]

# Pairs joined by a length-matched or impedance-critical bus.
CRITICAL = [
    ("U1", "U201", "DDR3 byte lane 0/1 (DQ0-15, DQS0/1)"),
    ("U1", "U202", "DDR3 byte lane 2/3 (DQ16-31, DQS2/3)"),
    ("U1", "U501", "eMMC HS200/HS400 8-bit"),
    ("U1", "U601", "Wi-Fi SDIO + PCM"),
    ("U1", "J901", "MIPI DSI 4-lane"),
    ("U1", "J1001", "MIPI CSI 2-lane"),
    ("U1", "U701", "HaLow SDIO"),
    ("U1", "U301", "PMIC I2C + all rails"),
    ("U1", "U402", "charger USB2 D+/D-"),
    ("U1", "J401", "USB2 to receptacle"),
]


def box(fp):
    b = fp.GetBoundingBox()
    return (b.GetLeft() / MM, b.GetTop() / MM, b.GetRight() / MM,
            b.GetBottom() / MM)


def gap(a, b):
    """Edge-to-edge distance between two axis-aligned boxes; 0 if overlapping."""
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def main():
    b = pcbnew.LoadBoard(BOARD)
    edge = b.GetBoardEdgesBoundingBox()
    bx0, by0 = edge.GetLeft() / MM, edge.GetTop() / MM
    bx1, by1 = edge.GetRight() / MM, edge.GetBottom() / MM
    print("board %.2f x %.2f mm at (%.2f, %.2f)\n" % (bx1 - bx0, by1 - by0,
                                                     bx0, by0))

    fps = {f.GetReference(): f for f in b.GetFootprints()}
    geo = {}
    print("%-6s %-4s %8s %8s %8s %8s   %-34s %s"
          % ("ref", "side", "x0", "x1", "y0", "y1", "footprint", "edge gaps"))
    print("-" * 118)
    for ref in MAJOR:
        f = fps.get(ref)
        if f is None:
            print("%-6s  -- not on the board --" % ref)
            continue
        x0, y0, x1, y1 = geo[ref] = box(f)
        side = "B" if f.IsFlipped() else "F"
        gaps = "L%5.2f R%5.2f T%5.2f B%5.2f" % (
            x0 - bx0, bx1 - x1, y0 - by0, by1 - y1)
        print("%-6s %-4s %8.2f %8.2f %8.2f %8.2f   %-34s %s"
              % (ref, side, x0, x1, y0, y1,
                 str(f.GetFPID().GetLibItemName())[:34], gaps))

    print("\ncritical bus lengths (edge-to-edge):")
    print("-" * 78)
    for a, c, what in CRITICAL:
        if a not in geo or c not in geo:
            print("%-6s %-6s  one end not placed" % (a, c))
            continue
        fa, fc = fps[a], fps[c]
        sa = "B" if fa.IsFlipped() else "F"
        sc = "B" if fc.IsFlipped() else "F"
        g = gap(geo[a], geo[c])
        flag = ""
        if a == "U1" and c in ("U201", "U202") and g > 2.0:
            flag = "  <-- FAR for a DDR3 fly-by bus"
        elif a == "U1" and c in ("U501", "U601") and g > 5.0:
            flag = "  <-- long for a source-synchronous bus"
        print("%-6s %-6s %s%-s %6.2f mm   %s%s"
              % (a, c, sa, sc, g, what, flag))

    print("\nsides: %d front, %d back, %d total"
          % (sum(1 for f in b.GetFootprints() if not f.IsFlipped()),
             sum(1 for f in b.GetFootprints() if f.IsFlipped()),
             len(b.GetFootprints())))

    # Which large parts share the SoC's side? A DDR3 bus wants them together.
    if "U1" in fps:
        s = "B" if fps["U1"].IsFlipped() else "F"
        same = [r for r in MAJOR if r in fps
                and (("B" if fps[r].IsFlipped() else "F") == s) and r != "U1"]
        other = [r for r in MAJOR if r in fps
                 and (("B" if fps[r].IsFlipped() else "F") != s) and r != "U1"]
        print("same side as U1 (%s): %s" % (s, ", ".join(same)))
        print("opposite side      : %s" % (", ".join(other) or "none"))


if __name__ == "__main__":
    main()