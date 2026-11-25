"""Print absolute pad rectangles for named pads, to settle a DRC argument.

freerouting named three "pin-to-pin clearance" violations it says it cannot fix:

    U203.@2 [net GND]        <-> C110.1 [net VDD_LOGIC]
    J401.B4A9 [net VBUS_C]   <-> J401.B1A12 [net GND]
    J401.A4B9 [net VBUS_C]   <-> J401.A1B12 [net GND]

A pin-to-pin violation is a defect in the FOOTPRINT or the PLACEMENT, not
something a router can route around, so it has to be settled here. This prints
each pad's absolute rectangle and the gap between the two, in mm, so the number
is arithmetic instead of opinion.

Usage:  python -X utf8 generators/pad_boxes.py "U203:2" "C110:1"
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PCB = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

HEAD = re.compile(r'\(footprint\s+"([^"]+)"\s+\(layer\s+"([^"]+)"\)'
                  r'(?:(?!\(footprint).)*?\(at\s+([-\d.]+)\s+([-\d.]+)'
                  r'(?:\s+([-\d.]+))?\)', re.S)
PAD = re.compile(r"\(pad\s+\"?([^\s\")]+)\"?\s+(\w+)\s+(?:(\w+)\s+)?"
                 r"\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)\s*"
                 r"\(size\s+([-\d.]+)\s+([-\d.]+)\)(?:(?!\(pad).)*?"
                 r"(?:\(layers([^)]*)\))?", re.S)


def rot(px, py, deg):
    if abs(deg) < 0.5:
        return px, py
    if abs(deg - 90) < 0.5:
        return py, -px
    if abs(deg - 180) < 0.5:
        return -px, -py
    if abs(deg - 270) < 0.5:
        return -py, px
    return px, py


def main(argv):
    want = []
    for a in argv:
        ref, _, num = a.partition(":")
        want.append((ref, num))
    with io.open(PCB, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    heads = [(m.start(), m) for m in HEAD.finditer(text)]
    out = {}
    for idx, (pos, m) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(text)
        block = text[pos:end]
        r = re.search(r'\(fp_text reference "([^"]+)"', block) or \
            re.search(r'\(property "Reference" "([^"]+)"', block)
        ref = r.group(1) if r else "?"
        if not any(ref == w[0] for w in want):
            continue
        fx, fy, frot = float(m.group(3)), float(m.group(4)), \
            float(m.group(5) or 0)
        for pm in PAD.finditer(block):
            num, ptype, shape = pm.group(1), pm.group(2), pm.group(3) or ""
            px, py, prot = float(pm.group(4)), float(pm.group(5)), \
                float(pm.group(6) or 0)
            w, h = float(pm.group(7)), float(pm.group(8))
            # A CUSTOM pad carries `(size 0.005 0.005)` and puts its real copper
            # in `(primitives (gr_poly (pts ...)))`. Reading the size field gives
            # a 5 um dot and therefore a bogus "no violation" answer -- which is
            # exactly what happened on J401's VBUS/GND pads, where freerouting
            # reported a real clearance violation and the first version of this
            # tool measured 0.795 mm of clearance that does not exist.
            if shape == "custom" or (w < 0.02 and h < 0.02):
                poly = re.search(
                    r"\(primitives(?:(?!\(pad ).)*?\(pts((?:\s*\(xy[^)]*\))+)",
                    block[pm.end():], re.S)
                if poly:
                    pts = [(float(a), float(b)) for a, b in
                           re.findall(r"\(xy\s+([-\d.]+)\s+([-\d.]+)\)",
                                      poly.group(1))]
                    if pts:
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        w = max(xs) - min(xs)
                        h = max(ys) - min(ys)
                        px += (max(xs) + min(xs)) / 2
                        py += (max(ys) + min(ys)) / 2
            ax, ay = rot(px, py, frot)
            cx, cy = fx + ax, fy + ay
            rw, rh = (h, w) if abs(frot % 180 - 90) < 0.5 else (w, h)
            out.setdefault((ref, num), []).append(
                (cx - rw / 2, cy - rh / 2, cx + rw / 2, cy + rh / 2,
                 ptype, shape, m.group(2), fx, fy, frot))
    for key in want:
        rows = out.get(key)
        if not rows:
            print("%s: NOT FOUND" % (key,))
            continue
        for b in rows:
            print("%-6s pad %-7s %-9s %-6s box %.3f..%.3f x %.3f..%.3f  "
                  "on %s at %.2f/%.2f rot %.0f"
                  % (key[0], key[1], b[4], b[5] or "", b[0], b[2], b[1], b[3],
                     b[6], b[7], b[8], b[9]))
    if len(want) == 2:
        a, b = (out.get(k, [None])[0] for k in want)
        if a and b:
            gx = max(a[0], b[0]) - min(a[2], b[2])
            gy = max(a[1], b[1]) - min(a[3], b[3])
            gap = max(gx, gy)
            print("\ngap between the two boxes: x %.3f  y %.3f  -> %.3f mm"
                  % (gx, gy, gap))
            print("needs >= 0.09 mm (Default class); %s"
                  % ("OK" if gap >= 0.09 else "VIOLATION"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))