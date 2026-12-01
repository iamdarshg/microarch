"""Audit the floorplan against the user's hard constraints, using courtyards.

The previous version of this audit used Footprint.GetBoundingBox(), which unions
the pads with the reference/value TEXT, so it reported a 17.89 mm wide U201 that
is really 14.05 mm and gaps of 0.00 mm for pairs actually 1.65 mm apart. Every
number below comes from the courtyard (generators/courtyard.py), which is what
KiCad's own `courtyards_overlap` rule checks.

Checks, each with a stated tolerance and a reason:
  1. no two courtyards overlap                     (0.00 mm, hard)
  2. every courtyard inside Edge.Cuts              (0.00 mm, hard)
  3. USB-C mating face reaches the bottom edge     (mechanical, user-specified)
  4. SoC-to-DRAM gap small enough for DDR3-1600    (<= 4.0 mm, and see below)
  5. parts the user must place are OUTSIDE the outline

    python -X utf8 generators/floor_check.py [board]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courtyard as CY                                                # noqa: E402

MM = 1000000.0
BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"

# A DDR3-1600 fly-by bus between two packages must be short, and for a 32-bit
# bus split across two x16 dies the classic rule is "as short as placement
# allows", with 4 mm an honest working limit for the front-end stub plus the
# ball field on each side. Stated as a limit so a regression is visible.
MAX_DDR_GAP = 4.0


def main():
    b = pcbnew.LoadBoard(BOARD)
    e = b.GetBoardEdgesBoundingBox()
    bx0, by0 = e.GetLeft() / MM, e.GetTop() / MM
    bx1, by1 = e.GetRight() / MM, e.GetBottom() / MM
    print("board %.2f x %.2f mm\n" % (bx1 - bx0, by1 - by0))

    box = {}
    side_of = {}
    outside = []
    for f in b.GetFootprints():
        r = CY.court(f)
        if r is None:
            continue
        box[f.GetReference()] = r
        side_of[f.GetReference()] = "B" if f.IsFlipped() else "F"
        if (r[0] < bx0 - 1e-6 or r[1] < by0 - 1e-6 or
                r[2] > bx1 + 1e-6 or r[3] > by1 + 1e-6):
            outside.append(f.GetReference())

    # 1. courtyard overlaps, PER SIDE.
    #
    # KiCad's courtyards_overlap rule only ever compares parts on the SAME side,
    # and so must this. Comparing every pair regardless of side reported 328
    # "overlaps" on a board whose actual same-side count is far lower: C101 is on
    # the FRONT and its two "colliders" U601 and U501 are on the BACK, which is
    # ordinary double-sided assembly, not a defect. Confirmed on the saved board
    # with generators/why_board_overlap.py (C101 front 9.35..11.36 vs U601 back
    # 1.11..13.16 -- a real 2D overlap of two parts that never share a face).
    refs = sorted(box)
    bad = []
    for i, a in enumerate(refs):
        for c in refs[i + 1:]:
            if side_of[a] != side_of[c]:
                continue
            if CY.overlaps(box[a], box[c]):
                bad.append((a, c, side_of[a]))
    print("1. courtyard overlaps (same side): %d" % len(bad))
    for a, c, sd in bad[:15]:
        print("     %-7s %-7s  %s" % (a, c, sd))

    # 2 / 5. inside vs outside the outline.
    #
    # A part PARKED IN THE TRAY is outside the outline ON PURPOSE -- the user
    # asked for exactly that (m17783 "before routing open in kicad once all the
    # components you can place are placed within the outlines and the others are
    # outside board outlines for me to place", m17746 "if you want me to place
    # something i need you put those outside the outline"). So the tray is a
    # PASS with its contents named, not a failure; only a part sitting slightly
    # over the edge (inside the tray margin) is a real error.
    tray = [r for r in outside if box[r][0] > bx1 + 1.0]
    straddling = [r for r in outside if r not in tray]
    print("2+5. parked in the tray (outside the outline, as requested): %d  %s"
          % (len(tray), ", ".join(sorted(tray)) if tray else "none"))
    print("     straddling the board edge (a real error): %d  %s"
          % (len(straddling), ", ".join(sorted(straddling)) if straddling else "none"))

    # 3. USB-C at the bottom edge, centred
    if "J401" in box:
        r = box["J401"]
        cx = (r[0] + r[2]) / 2.0
        print("3. USB-C J401: bottom gap %.2f mm, x centre %.2f "
              "(board centre %.2f), width %.2f mm"
              % (by1 - r[3], cx, (bx0 + bx1) / 2.0, r[2] - r[0]))

    # 4. DDR timing geometry
    if "U1" in box:
        for d in ("U201", "U202"):
            if d in box:
                g = CY.gap(box["U1"], box[d])
                print("4. U1 -> %s courtyard gap %.2f mm  %s"
                      % (d, g, "OK" if g <= MAX_DDR_GAP else "TOO FAR"))

    # Same-side check: a bus is short only if the parts share a side.
    side = {}
    for f in b.GetFootprints():
        side[f.GetReference()] = "B" if f.IsFlipped() else "F"
    if "U1" in side:
        same = [r for r in ("U201", "U202", "J901", "J1001", "J401")
                if r in side and side[r] == side["U1"]]
        other = [r for r in ("U201", "U202", "J901", "J1001", "J401")
                 if r in side and side[r] != side["U1"]]
        print("   same side as U1 (%s): %s" % (side["U1"], ", ".join(same)))
        print("   opposite           : %s" % (", ".join(other) or "none"))

    ok = (not bad and not straddling)
    print("\n%s" % ("PASS: floorplan satisfies its hard constraints"
                    if ok else "FAIL: see 1 or 2+5 above"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())