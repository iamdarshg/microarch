r"""Dump the exact geometry of every spine on sheet 02 and find coincidences.

The VCC_DDR/GND short is a geometry problem, so stop guessing and measure.
KiCad emits each record across several lines, so every pattern here is
whitespace-tolerant (\s+), not line-anchored.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kicad_sch as K
import libs  # noqa: F401
import sheet_02_ddr


WIRE = re.compile(
    r"\(wire\s+\(pts\s+\(xy ([-\d.]+) ([-\d.]+)\)\s*\(xy ([-\d.]+) ([-\d.]+)\)\s*\)")
LAB = re.compile(r'\((global_label|label) "([^"]*)"\s+(?:\(shape \w+\)\s+)?\(at ([-\d.]+) ([-\d.]+)')
JUNC = re.compile(r"\(junction\s+\(at ([-\d.]+) ([-\d.]+)\)")
AT = re.compile(r'\(lib_id "power:([^"]+)"\)\s*\(at ([-\d.]+) ([-\d.]+)')


def main():
    sch = K.Sch("small-board", sheet_path="/02_ddr.kicad_sch",
                title="dbg", paper="A2", root_uuid=K.uid("dbgroot"))
    sheet_02_ddr.build(sch)
    text = sch.render()

    wires = [tuple(float(v) for v in m.groups()) for m in WIRE.finditer(text)]
    labs = [(m.group(2), float(m.group(3)), float(m.group(4)))
            for m in LAB.finditer(text)]
    juncs = [(float(m.group(1)), float(m.group(2))) for m in JUNC.finditer(text)]
    pwrs = [(m.group(1), float(m.group(2)), float(m.group(3)))
            for m in AT.finditer(text)]
    print("wires %d  labels %d  junctions %d  power syms %d"
          % (len(wires), len(labs), len(juncs), len(pwrs)))

    def on_span(px, py, tol=0.001):
        """Every wire whose SEGMENT contains the point (not just endpoints)."""
        hit = []
        for x1, y1, x2, y2 in wires:
            if abs(x1 - x2) < tol and abs(px - x1) < tol \
                    and min(y1, y2) - tol <= py <= max(y1, y2) + tol:
                hit.append((x1, y1, x2, y2))
            elif abs(y1 - y2) < tol and abs(py - y1) < tol \
                    and min(x1, x2) - tol <= px <= max(x1, x2) + tol:
                hit.append((x1, y1, x2, y2))
        return hit

    anchors = [("lbl", n, x, y) for n, x, y in labs]
    anchors += [("pwr", n, x, y) for n, x, y in pwrs]

    print("\n-- every VCC_DDR / GND / VTT anchor, with the wires it sits on")
    for kind, name, x, y in anchors:
        if name not in ("VCC_DDR", "GND", "VTT", "VTT_REF"):
            continue
        hit = on_span(x, y)
        flag = "" if hit else "   <-- DANGLING"
        print("  %-4s %-8s (%7.2f,%7.2f) wires=%d%s"
              % (kind, name, x, y, len(hit), flag))
        for h in hit[:4]:
            print("        on %s" % (h,))

    print("\n-- anchors sharing a coordinate")
    pts = {}
    for kind, name, x, y in anchors:
        pts.setdefault((round(x, 2), round(y, 2)), []).append((kind, name))
    for p, lst in sorted(pts.items()):
        if len(lst) > 1:
            print("  %s -> %s" % (p, lst))


if __name__ == "__main__":
    main()
