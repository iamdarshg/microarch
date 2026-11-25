"""Is the brief's 35x40 mm target physically possible? Answer with numbers.

WHY THIS RUNS BEFORE ANY PLACEMENT

A board area is spent three times: by the parts, by the escape routing off each
BGA/QFN, and by the channels that carry the buses between the big parts. A
placement that ignores the third term produces a board that looks laid out and
cannot be routed -- every net has a path that crosses another net's path, and
the "solution" is vias stacked on top of each other.

So this script measures, from the ACTUAL land patterns rather than from nominal
package sizes:
  * the courtyard area of every part,
  * the pitch and pad count of each fine-pitch part, which sets its escape cost,
  * a first-order routing allowance proportional to pad count,
and reports the total against 35x40, 42x42 and a two-sided build.

The escape allowance is the part people forget. A 478-ball BGA at 0.5/0.65 mm
pitch needs a via or an inner-layer escape for most balls, and the cheapest
escape that works at 0.5 mm pitch is one signal row per channel: the ring of
vias around the package is roughly one via pitch deep on all four sides, which
for a 13.9 mm package is a 1.0 mm band, i.e. about 60 mm^2 -- but the DDR bus and
the 4-lane MIPI pairs must also reach their destinations without crossing the
power planes in a way that breaks them, so the real allowance is larger. The
number used here is 1.0 mm of band plus 25% for the channel fan, stated openly
as an allowance with its basis rather than presented as a measurement.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PARTS = os.path.join(ROOT, "kicad", "parts")
SYS = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"


def find_fp(lib, name):
    vend = os.path.join(PARTS, lib + ".pretty", name + ".kicad_mod")
    if os.path.exists(vend):
        return vend
    sysp = os.path.join(SYS, lib + ".pretty", name + ".kicad_mod")
    if os.path.exists(sysp):
        return sysp
    hits = glob.glob(os.path.join(PARTS, "*.pretty", name + ".kicad_mod"))
    return hits[0] if hits else None


def parse_fp(path):
    """-> (courtyard_w, courtyard_h, npads, min_pitch, bbox_w, bbox_h)."""
    with open(path, encoding="utf-8") as fh:
        t = fh.read()
    xs, ys = [], []
    pads = 0
    pos = []
    for m in re.finditer(
            r'\(pad\s+"?([^\s")]+)"?\s+\w+\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)',
            t):
        pads += 1
        x, y = float(m.group(2)), float(m.group(3))
        pos.append((x, y))
        xs.append(x)
        ys.append(y)

    # Courtyard if present, else the pad extents plus 0.25 mm.
    cy = re.search(
        r'\(fp_rect\s+\(start\s+([-\d.]+)\s+([-\d.]+)\)\s+\(end\s+([-\d.]+)\s+([-\d.]+)\)'
        r'[^)]*\(layer "F\.Courtyard"\)', t, re.S)
    if cy:
        x1, y1, x2, y2 = (float(cy.group(i)) for i in (1, 2, 3, 4))
        w, h = abs(x2 - x1), abs(y2 - y1)
    elif xs:
        w, h = (max(xs) - min(xs)) + 0.5, (max(ys) - min(ys)) + 0.5
    else:
        w = h = 0.0

    # Minimum distinct coordinate step = the pitch on the dense axis.
    pitch = None
    for vals in (sorted(set(round(v, 3) for v in xs)),
                 sorted(set(round(v, 3) for v in ys))):
        steps = [round(b - a, 3) for a, b in zip(vals, vals[1:])]
        steps = [s for s in steps if s > 0.01]
        if steps:
            m = min(steps)
            if pitch is None or m < pitch:
                pitch = m
    return w, h, pads, pitch


def main(netlist_path):
    sys.path.insert(0, HERE)
    import netlist

    comps, nets = netlist.parse(netlist_path)

    rows = []
    total = 0.0
    for ref, cc in sorted(comps.items()):
        fp = cc["footprint"]
        if ":" not in fp:
            continue
        lib, name = fp.split(":", 1)
        p = find_fp(lib, name)
        if not p:
            print("  !! no file for", ref, fp)
            continue
        w, h, pads, pitch = parse_fp(p)
        area = w * h
        total += area
        rows.append((area, ref, cc["value"], w, h, pads, pitch, fp))

    rows.sort(reverse=True)
    print("%-8s %-18s %7s %7s %5s %6s  %s" %
          ("ref", "value", "w(mm)", "h(mm)", "pads", "pitch", "footprint"))
    for area, ref, val, w, h, pads, pitch, fp in rows[:22]:
        print("%-8s %-18s %7.2f %7.2f %5d %6s  %s" %
              (ref, val[:18], w, h, pads,
               ("%.2f" % pitch) if pitch else "-", fp.split(":")[1][:40]))

    print("\nparts: %d" % len(rows))
    print("sum of courtyard areas (single side): %.1f mm2" % total)

    # Escape allowance: a via band around each part with pitch < 0.8 mm.
    band = 0.0
    for area, ref, val, w, h, pads, pitch, fp in rows:
        if pitch and pitch < 0.8 and pads >= 16:
            band += 2.0 * (w + h) * 1.0 + 4 * 1.0
    print("escape band around fine-pitch parts: %.1f mm2" % band)

    # Interconnect allowance: 0.35 mm2 per net, the channel the wire needs.
    chan = 0.35 * len(nets)
    print("interconnect allowance (%.2f mm2 x %d nets): %.1f mm2"
          % (0.35, len(nets), chan))

    need = total + band + chan
    print("\nminimum board area: %.0f mm2 (one side of parts)" % need)
    print("The brief specifies DOUBLE-SIDED assembly, so both sides are usable;")
    print("but an RF keep-out, the antenna ends and the connector edges may only")
    print("be spent on one side, hence the two rows per board size below.\n")
    print("  %-26s %7s %9s %9s  %s" %
          ("board", "area", "1 side", "2 sides", "verdict"))
    for label, w, h in (("35 x 40 (brief target)", 35.0, 40.0),
                        ("40 x 40", 40.0, 40.0),
                        ("40 x 42", 40.0, 42.0),
                        ("42 x 42 (brief stretch)", 42.0, 42.0),
                        ("45 x 45", 45.0, 45.0)):
        a = w * h
        # Usable area is not 100%: mounting holes, an antenna keep-out, connector
        # edges and a 0.6 mm border eat into it. 78% is an assumption, stated.
        one = a * 0.78
        two = 2 * a * 0.78
        if one >= need:
            verdict = "fits on ONE side (%.0f%% used)" % (100.0 * need / one)
        elif two >= need:
            verdict = "needs BOTH sides (%.0f%% of 2-side usable)" % (
                100.0 * need / two)
        else:
            verdict = "does not fit even two-sided (%.0f%%)" % (
                100.0 * need / two)
        print("  %-26s %7.0f %9.0f %9.0f  %s"
              % (label, a, one, two, verdict))

    # Which single part is the problem?
    print("\nlargest single parts:")
    for area, ref, val, w, h, pads, pitch, fp in rows[:6]:
        print("  %-6s %-18s %6.1f mm2 = %.0f%% of a 35x40 board"
              % (ref, val[:18], area, 100.0 * area / (35.0 * 40.0)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
