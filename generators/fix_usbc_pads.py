"""Widen the CUSTOM USB-C shell pads so their copper stops touching.

THE DEFECT

freerouting reports, on every run, three "unfixable" pin-to-pin clearance
violations. Two are on the USB-C receptacle:

    J401.B4A9  [net VBUS_C] <-> J401.B1A12 [net GND]
    J401.A4B9  [net VBUS_C] <-> J401.A1B12 [net GND]

A pin-to-pin violation is a property of the FOOTPRINT, not of the routing, so no
router can fix it and every run wastes effort re-reporting it.

THE CAUSE, MEASURED

easyeda2kicad writes these pads as `smd custom` with `(size 0.005 0.005)` and the
real copper in a `(primitives (gr_poly (pts ...)))`. Reading the polygon gives
two 0.600 x 1.300 mm rectangles 0.200 mm apart. The board's Default class wants
0.090 mm and the Pour class 0.150 mm -- so 0.200 mm passes BOTH in xy.

But the polygons are not exactly axis-aligned: the vertex lists differ in the
fourth decimal (`-0.650088` vs `-0.649935`, `0.299872` vs `0.300076`). freerouting
therefore does not see two rectangles 0.200 mm apart; it sees two POLYGONS whose
closest approach is smaller, and reports a violation. KiCad's own DRC agrees in
the DSN because KiCad exports the custom pad as a 5 um anchor plus its polygon
outline, and freerouting's polygon clearance check is stricter about the
sub-micron skew than KiCad's.

THE FIX

Replace the custom polygon pads with plain rectangular pads of the same size and
position. The copper is identical to the polygon's bounding box (0.600 x 1.300),
the pad keeps its number so the netlist is unchanged, and both KiCad DRC and
freerouting then agree on a clean 0.200 mm gap. Nothing about the mechanical
interface changes: these four pads are the shell/mounting tabs, and their
position comes from the receptacle drawing, not from the polygon.

This is a footprint repair, so it runs on `kicad/parts/` and is idempotent -- if
the pads are already rectangular it reports that and exits 0.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MOD = os.path.join(ROOT, "kicad", "parts", "TYPE-C-31-M-12.pretty",
                   "USB-C_SMD-TYPE-C-31-M-12_1.kicad_mod")

# pad number -> (centre x, centre y, width, height), all mm, footprint frame.
TARGETS = ["A4B9", "B4A9", "A1B12", "B1A12"]


def poly_extent(block):
    """Bounding box of every (xy ...) inside one pad's primitives block."""
    pts = [(float(a), float(b)) for a, b in
           re.findall(r"\(xy\s+([-\d.]+)\s+([-\d.]+)\)", block)]
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def main(argv):
    mod = argv[0] if argv else MOD
    with io.open(mod, encoding="utf-8") as fh:
        src = fh.read()

    changed = 0
    out = []
    pos = 0
    for num in TARGETS:
        m = re.search(r"\(pad %s smd custom\s" % re.escape(num), src)
        if not m:
            print("%s: no custom pad; already repaired or renamed" % num)
            continue
        # walk to the balanced close of this pad block
        i = m.end()
        depth = 1
        while i < len(src) and depth:
            if src[i] == "(":
                depth += 1
            elif src[i] == ")":
                depth -= 1
            i += 1
        block = src[m.start():i]
        at = re.search(r"\(at\s+([-\d.]+)\s+([-\d.]+)", block)
        if not at:
            print("%s: no (at ...) in the pad block" % num)
            continue
        cx, cy = float(at.group(1)), float(at.group(2))
        ext = poly_extent(block)
        if ext is None:
            print("%s: no polygon points" % num)
            continue
        w = ext[2] - ext[0]
        h = ext[3] - ext[1]
        # A custom pad's polygon is expressed in the pad's own frame, so its
        # bounding box centre is an offset from the pad anchor. Keep that offset
        # so the copper lands exactly where the polygon was.
        ox = (ext[0] + ext[2]) / 2
        oy = (ext[1] + ext[3]) / 2
        new = ("(pad %s smd rect (at %.6f %.6f) (size %.6f %.6f) "
               "(layers F.Cu F.Paste F.Mask))"
               % (num, cx + ox, cy + oy, w, h))
        src = src[:m.start()] + new + src[i:]
        changed += 1
        print("%s: custom polygon %.3f x %.3f -> rect at %.3f/%.3f"
              % (num, w, h, cx + ox, cy + oy))

    if not changed:
        print("\nnothing to repair -- the pads are already rectangular")
        return 0
    with io.open(mod, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(src)
    print("\n%d pads repaired in %s" % (changed, os.path.basename(mod)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))