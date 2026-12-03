"""Replace bigfloor.box_of() with a pads-based measurement.

Kept as a file because PowerShell's here-string and inline python both lose
quoting here: every attempt to write this patch through the shell either raised
ParserError or silently matched nothing.
"""

import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "bigfloor.py")

NEW = '''def box_of(ref, rot):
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


'''


def main():
    src = io.open(P, encoding="utf-8").read()
    if "def box_of(ref, rot):" not in src:
        raise SystemExit("anchor 'def box_of(ref, rot):' not found; refusing")
    start = src.index("def box_of(ref, rot):")
    end = src.index("def main():")
    if start >= end:
        raise SystemExit("box_of and main are in the wrong order")
    out = src[:start] + NEW + src[end:]
    if "PAD_RING" in src and "PAD_RING =" not in src:
        raise SystemExit("PAD_RING referenced but never defined")
    if "PAD_RING =" not in out:
        # Define it next to GAP so the constant has one owner.
        anchor = "GAP = 0.30"
        if anchor not in out:
            raise SystemExit("no GAP constant to sit beside; refusing")
        out = out.replace(
            anchor,
            anchor + "\n# Space two parts must leave between their copper. Same\n"
            "# number for every part, so a generously drawn vendor courtyard\n"
            "# cannot buy itself board area. 0.25 mm is about what a 0402\n"
            "# nozzle needs to set a part down without touching its neighbour.\n"
            "PAD_RING = 0.25",
            1)
    io.open(P, "w", encoding="utf-8", newline="\n").write(out)
    print("rewrote box_of (%d -> %d bytes)" % (len(src), len(out)))


if __name__ == "__main__":
    main()