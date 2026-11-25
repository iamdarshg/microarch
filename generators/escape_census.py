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
    r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+[-\d.]+)?\)\s*"
    r"\(size\s+([-\d.]+)\s+([-\d.]+)\)")


def measure(path):
    with io.open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    smd = []
    for m in PAD_RE.finditer(text):
        if m.group(2) != "smd":
            continue
        smd.append((float(m.group(4)), float(m.group(5)),
                    float(m.group(6)), float(m.group(7))))
    if not smd:
        return None
    xs = sorted({round(p[0], 3) for p in smd})
    gaps = [round(xs[i + 1] - xs[i], 3) for i in range(len(xs) - 1)]
    gaps = [g for g in gaps if g > 0.001]
    pitch = min(gaps) if gaps else 0.0
    wid = max(round(p[2], 3) for p in smd)
    hei = max(round(p[3], 3) for p in smd)
    return dict(n=len(smd), pitch=pitch, w=wid, h=hei)


def main(argv):
    fams = argv or sorted(
        os.path.basename(d)[:-len(".pretty")]
        for d in glob.glob(os.path.join(PARTS, "*.pretty")))
    print("%-20s %5s %7s %-13s %7s  %s" %
          ("package", "pads", "pitch", "pad wxh", "gap", "escape verdict"))
    print("-" * 96)
    for fam in fams:
        files = glob.glob(os.path.join(PARTS, fam + ".pretty", "*.kicad_mod"))
        if not files:
            continue
        m = measure(files[0])
        if not m:
            print("%-20s  (no smd pads parsed)" % fam[:20])
            continue
        gap = m["pitch"] - m["w"] if m["pitch"] else 0.0
        need = VIA_DIA + 2 * CLEARANCE
        if m["pitch"] == 0:
            verdict = "no regular pitch"
        elif gap <= 0.001:
            verdict = "PADS TOUCH -- pattern defect"
        elif need <= gap:
            verdict = "via between pads OK"
        else:
            verdict = "NO via between pads (need %.2f, have %.2f)" % (need, gap)
        print("%-20s %5d %7.3f %-13s %7.3f  %s" %
              (fam[:20], m["n"], m["pitch"],
               "%.3fx%.3f" % (m["w"], m["h"]), gap, verdict))
    print("\nrule: a via needs diameter + 2 x %.2f = %.2f mm of lateral room"
          % (CLEARANCE, VIA_DIA + 2 * CLEARANCE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))