"""Assert every generated symbol's pins sit on KiCad's schematic grid.

A pin whose coordinate is off the 1.27 mm grid cannot be attached to anything:
`snap()` moves the wire end to the nearest grid node, the pin stays where it
is, and the connection silently disappears while both ends still *look*
connected on screen. This is the worst class of schematic bug because ERC and
the PDF both look fine.

The RK3562 symbol had exactly this: `half_w` was derived from the longest pin
name (22.54 mm = 17.75 * 1.27) so all 478 pins were a quarter grid off.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "kicad", "parts")
GRID = 1.27


def on_grid(v):
    return abs(v / GRID - round(v / GRID)) < 1e-6


def main():
    K.LOCAL_LIBS.clear()
    for f in sorted(os.listdir(P)):
        if f.endswith(".kicad_sym"):
            K.LOCAL_LIBS[f[:-10]] = os.path.join(P, f)

    bad_total = 0
    print(f"{'library':16s} {'symbol':26s} {'pins':>5s} {'offgrid':>8s}")
    for lib in sorted(K.LOCAL_LIBS):
        for name in K.lib_blocks(lib):
            g = K.pin_geometry(lib, name)
            off = [(n, xy) for n, xy in g.items()
                   if not (on_grid(xy[0]) and on_grid(xy[1]))]
            bad_total += len(off)
            mark = "" if not off else "   <-- OFF GRID"
            print(f"{lib:16s} {name:26s} {len(g):5d} {len(off):8d}{mark}")
            for n, xy in off[:6]:
                print(f"     pin {n} at {xy}  "
                      f"({xy[0] / GRID:.3f}, {xy[1] / GRID:.3f} grid units)")
    print(f"\n{bad_total} pins off grid")
    return bad_total


if __name__ == "__main__":
    sys.exit(1 if main() else 0)