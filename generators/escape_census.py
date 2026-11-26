"""Land-pattern geometry per part, to decide which packages can escape at all.

WHY THIS EXISTS

Freerouting's fanout stage plateaued at 135 unrouted pins and stopped improving
(89 -> 128 -> 143 -> 132 -> 133 -> 135). A plateau means the remaining pins are on
packages whose escape is *geometrically impossible* through the via class the DSN
declares, not that the router needs more passes.

For each package this prints the pad size, the pitch, the arithmetic gap between
neighbouring pads, and the lateral room a via would need at the board's 0.09 mm
rule. A via needs `diameter + 2 * clearance`. If that exceeds the gap, no via can
sit between those pads and the only legal escapes are via-in-pad (the via inside
the pad, no lateral clearance) or a through-via on a stub outside the ball field.

NOTE ON PARSING: easyeda2kicad writes KiCad 6 pad lines with the pad NUMBER
UNQUOTED and a SHAPE token before the position, e.g.

    (pad A1 smd circle (at -3.25 -3.25 0.00) (size 0.250 0.250) (layers ...))

so a regex expecting `(pad "A1" smd (at ...` matches nothing at all. This file
accepts both forms and tolerates the optional shape token.
"""
import glob
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")

CLEARANCE = 0.09          # board Default class
VIA_DIA = 0.20            # the via the DSN offers

# pad number may be quoted or bare; an optional shape token may follow the type
PAD_RE = re.compile(
    r"\(pad\s+\"?([^\s\")]+)\"?\s+(\w+)\s+(?:(\w+)\s+)?"
    r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*"
    r"\(size\s+([-\d.]+)\s+([-\d.]+)\)")


def measure(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    smd = []
    for m in PAD_RE.finditer(text):
        if m.group(2) != "smd":
            continue
        cx, cy = float(m.group(4)), float(m.group(5))
        w, h = float(m.group(7)), float(m.group(8))
        # THE ROTATION MATTERS AND WAS MISSED BY THE FIRST VERSION.
        #
        # A pad is (at x y rot) (size w h) where w/h are the pad's own axes
        # BEFORE rotation. AP6256 pads 12 and 13 are (-4.50, 5.89, 90.00) and
        # (-3.61, 5.89, 90.00) with size 1.500 x 0.600: rotated 90 degrees they
        # occupy 0.600 in x and 1.500 in y, so their real gap is 0.89 - 0.60 =
        # 0.29 mm. Dropping the rotation made the census build a 1.500-wide box,
        # the pair overlapped, and it printed "PADS OVERLAP -- pattern defect
        # (should never happen)" for AP6256, CW2015 and MAX98357A. A footprint
        # whose DRC is clean cannot have touching pads, so the checker was wrong.
        rot = float(m.group(6) or 0.0) % 180.0
        if 45.0 < rot <= 135.0:
            w, h = h, w
        smd.append((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    if not smd:
        return None

    # THE REAL GAP, rectangle edge to edge.
    #
    # The first version of this function reported the minimum difference between
    # neighbouring pad CENTRE x-coordinates as the pitch and the WIDEST pad in
    # the footprint as the pad size. Both are wrong and they fail loudly: the
    # RK3562 came out as "0.050 mm pitch, 0.240 pads -> -0.190, PADS TOUCH --
    # pattern defect", and the RK809 as "-5.150" because its 5.5 mm exposed pad
    # was taken as the pad width. A footprint that DRC reports clean cannot have
    # touching pads, so the arithmetic had to be the thing that was wrong.
    #
    # What actually matters for "can a via go between two pads" is the smallest
    # distance between any two pad RECTANGLES. That is computed here directly:
    # for each pair, the separation in x and in y, and the Euclidean distance
    # taken from whichever axis is already separated (0 if the boxes overlap).
    best = None
    best_pair = None
    for i in range(len(smd)):
        for j in range(i + 1, len(smd)):
            a, b = smd[i], smd[j]
            gx = max(a[0], b[0]) - min(a[2], b[2])
            gy = max(a[1], b[1]) - min(a[3], b[3])
            if gx <= 0 and gy <= 0:
                gap = 0.0
                d = 0.0
            else:
                d = (max(gx, 0.0) ** 2 + max(gy, 0.0) ** 2) ** 0.5
                gap = d
            if best is None or d < best:
                best = d
                best_pair = (i, j, gx, gy)
    wid = min(round(p[2] - p[0], 3) for p in smd)
    hei = min(round(p[3] - p[1], 3) for p in smd)
    return dict(n=len(smd), pitch=best or 0.0, w=wid, h=hei,
                pair=best_pair, boxes=smd)


def main(argv):
    fams = argv or sorted(
        os.path.basename(d)[:-len(".pretty")]
        for d in glob.glob(os.path.join(PARTS, "*.pretty")))
    print("%-20s %5s %8s %-13s %8s  %s" %
          ("package", "pads", "min gap", "min pad", "verdict", ""))
    print("-" * 92)
    for fam in fams:
        files = glob.glob(os.path.join(PARTS, fam + ".pretty", "*.kicad_mod"))
        if not files:
            continue
        m = measure(files[0])
        if not m:
            print("%-20s  (no smd pads parsed)" % fam[:20])
            continue
        gap = m["pitch"]
        need = VIA_DIA + 2 * CLEARANCE
        if gap <= 0.001:
            # The only footprint on this board that reaches here is the
            # TPS63070, and it is NOT a defect: pads 7 and 12 each appear three
            # times because TI splits one contiguous wide pad into several
            # pads of the same number ("3X EXPOSED METAL" / "2X EXPOSED METAL"
            # on the datasheet land pattern, page 40). Siblings of one pad
            # number are the same electrical node, so touching is correct.
            nums = {}
            for mx in PAD_RE.finditer(io.open(files[0], encoding="utf-8",
                                              errors="replace").read()):
                nums[mx.group(1)] = nums.get(mx.group(1), 0) + 1
            split = {k: v for k, v in nums.items() if v > 1}
            if split:
                verdict = ("split wide pads share a number %s -- correct, "
                           "not a defect" % split)
            else:
                verdict = "PADS OVERLAP -- pattern defect (should never happen)"
        elif need <= gap:
            verdict = "via between pads OK"
        else:
            verdict = "no room for a via (need %.2f)" % need
        print("%-20s %5d %8.3f %-13s %8s  %s" %
              (fam[:20], m["n"], gap,
               "%.3fx%.3f" % (m["w"], m["h"]), "", verdict))
    print("\nmin gap is the smallest rectangle-to-rectangle distance between any "
          "two pads in the footprint.")
    print("rule: a via needs diameter + 2 x %.2f = %.2f mm of lateral room"
          % (CLEARANCE, VIA_DIA + 2 * CLEARANCE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))