"""Replace the stale measured block in reports/final-report.md section 5 item 1.

Written as a file because PowerShell here-strings treat a backtick-u inside a
double-quoted here-string as a unicode escape, so every attempt to patch this
text inline died with "The Unicode escape sequence is not valid".
"""
import io

P = r"D:\CodeProjects\small-board\reports\final-report.md"

HEAD = "1. **The board is partially routed"
TAIL = "   All ten routing regions are merged"

NEW = """1. **The board is partially routed, and the copper that exists is short-free and
   clearance-clean.** Measured on `kicad/small-board/small-board.kicad_pcb`
   (2026-11-30 07:00): **1140 segments, 440 vias (386 laser microvia + 54
   through), 24 zones, `shorting_items = 0`, `unconnected_items = 499`,
   DRC 427 violations with 0 errors, 783 open ratsnest links, 71 nets complete of
   278 that have two or more pads, 0 segments on any plane layer, and zero pieces
   of copper closer than 0.089 mm.** The 54 through vias are GND stitching; every
   other via is a laser microvia pair, which is the drill census shows (386 of
   460 holes at 0.100 mm).
   **A defect worth naming: the board had ZERO GND vias of any kind** while 22 of
   U1's 167 GND balls sit outside the F.Cu pour. A ball with no pour and no via
   has no ground return, and no counter in this project reports that --
   `shorting_items` is blind to it and KiCad files the ball as one group.
   `generators/gnd_via_in_pad.py` plus `generators/gnd_stitch.py` restored them.
   **A second defect found on 2026-11-30: 7 of the 15 In1 zones were filling to
   ZERO outlines** (`VCCIO1/2/3/4`, `VBUS_C`, `WIFI_VBAT`, and `VDD_CPU` partly),
   because all 15 shared priority 2 and overlapping equal-priority zones hand the
   whole area to whichever is drawn first. Ordering them by area fixes all seven
   (measured: every one goes from 0 to 1-5 outlines), but it does not improve
   connectivity on its own -- a pour only joins a pad where a via pierces it, and
   those rails have none -- so it is documented in `reports/routing-status.md`
   rather than shipped.
"""


def main():
    s = io.open(P, encoding="utf-8").read()
    assert s.count(HEAD) == 1, "head anchor not unique: %d" % s.count(HEAD)
    a = s.index(HEAD)
    b = s.index(TAIL)
    assert a < b, "anchors out of order"
    s2 = s[:a] + NEW + s[b:]
    io.open(P, "w", encoding="utf-8", newline="\n").write(s2)
    print("updated section 5 item 1 (%d -> %d chars)" % (b - a, len(NEW)))


if __name__ == "__main__":
    main()