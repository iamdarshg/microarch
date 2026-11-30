"""Move the floating-copper note to the end of the DRC paragraph.

The first attempt spliced after "0.089 mm.**", which left " The 54 through vias
are GND stitching;" starting a line with a stray space and orphaning the sentence
from its subject. The note belongs after "460 holes at 0.100 mm)." so the
paragraph still reads as one argument.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "reports", "final-report.md")

NOTE = (
    b"   **165 floating segments were deleted after the first measurement.** They were\r\n"
    b"   islands -- track/via groups touching no pad on any shared layer -- so removing\r\n"
    b"   them cost no connection and dropped the open ratsnest count from 783 to 729\r\n"
    b"   (54 links recovered). The kicad-cli capture above did not move, because its\r\n"
    b"   `track_dangling`/`via_dangling` figures are capped at 199 per rule; the true\r\n"
    b"   census went from 405 dangling segments to 274, measured by\r\n"
    b"   `generators/dangle_count.py`.\r\n"
)

BROKEN = b"0.089 mm.**\r\n" + NOTE + b" The 54 through vias are GND stitching; every\r\n"
FIXED = b"0.089 mm.** The 54 through vias are GND stitching; every\r\n"

ANCHOR = b"460 holes at 0.100 mm).\r\n"
AFTER = b"460 holes at 0.100 mm).\r\n" + NOTE


def main():
    d = open(P, "rb").read()
    assert d.count(BROKEN) == 1, "broken splice not found once: %d" % d.count(BROKEN)
    d = d.replace(BROKEN, FIXED, 1)
    assert d.count(ANCHOR) == 1, "anchor not found once: %d" % d.count(ANCHOR)
    d = d.replace(ANCHOR, AFTER, 1)
    open(P, "wb").write(d)
    print("fixed %s" % P)


if __name__ == "__main__":
    main()