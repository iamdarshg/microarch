"""Triage the pins the project verifier reports as 'never in any net'.

A pin carrying a `no_connect` marker is legally unwired, and KiCad leaves it out
of the netlist entirely -- so the netlist ALONE cannot distinguish
"deliberately unused" from "forgot to wire it". Both look like a missing node.
The schematic is the only place that distinction exists, because that is where
the marker is drawn.

The marker is NOT necessarily on the pin: `Part.nc()` and `wire_soc_unit(ncs=)`
put it at the end of the 2.54 mm stub, which is the tidy way to draw it. So a
pin counts as no-connected when a marker sits on the pin OR on its stub end.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from sch_idioms import pin_angle                      # noqa: E402


def nc_points(text):
    out = set()
    for m in re.finditer(r"\(no_connect\s*\n?\s*\(at ([-\d.]+) ([-\d.]+)\)",
                         text):
        out.add((round(float(m.group(1)), 2), round(float(m.group(2)), 2)))
    return out


SYM_RE = re.compile(
    r'\(symbol\s*\n?\s*\(lib_id "([^"]+)"\)\s*\n?\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)'
    r'(.*?)\n\t\)', re.S)


def symbols(text):
    """(lib_id, ref, x, y, rot, mirror, unit) for every placed symbol."""
    out = []
    for m in SYM_RE.finditer(text):
        lib, x, y, rot, body = (m.group(1), float(m.group(2)), float(m.group(3)),
                               float(m.group(4)), m.group(5))
        r = re.search(r'\(property "Reference" "([^"]+)"', body)
        u = re.search(r"\(unit (\d+)\)", body)
        mir = re.search(r"\(mirror ([xy])\)", body)
        out.append((lib, r.group(1) if r else "?", x, y, int(rot),
                    mir.group(1) if mir else None,
                    int(u.group(1)) if u else 1))
    return out


def locate(libname, name, num, x, y, rot, mir):
    """Schematic-space position of one pin -- the same maths as `Sch.pin`.

    `Sch.pin` is a METHOD, so `K.pin(...)` raised AttributeError, and the
    `except Exception: continue` around the first version swallowed it. The
    result was a confident "0 no-connected pins" over a design with 206 markers:
    a silent failure that would have read as "everything is wired".
    """
    g = K.pin_geometry(libname, name)
    if num not in g:
        raise KeyError(f"{libname}:{name} has no pin {num}")
    x, y = K.snap(x), K.snap(y)
    dx, dy = K.xform(g[num][0], g[num][1], rot, mir)
    return round(x + dx, 4), round(y + dy, 4)


def nc_pin_set(sch_dir=None):
    """{(ref, pin_number)} whose pin sits on, or 2.54 mm from, a no_connect."""
    sch_dir = sch_dir or os.path.join(ROOT, "kicad", "small-board")
    cache = {}

    def units(lib, name):
        if (lib, name) not in cache:
            try:
                cache[(lib, name)] = K.pin_units(lib, name)
            except Exception:
                cache[(lib, name)] = {}
        return cache[(lib, name)]

    found = {}
    detail = {}
    for f in sorted(glob.glob(os.path.join(sch_dir, "*.kicad_sch"))):
        base = os.path.basename(f)
        if base.startswith("small-board"):
            continue
        text = open(f, encoding="utf-8").read()
        pts = nc_points(text)
        if not pts:
            continue
        for lib, ref, x, y, rot, mir, unit in symbols(text):
            if ":" not in lib:
                continue
            libname, name = lib.split(":", 1)
            pins = units(libname, name).get(unit) \
                or units(libname, name).get(0) or {}
            for num in pins:
                px, py = locate(libname, name, num, x, y, rot, mir)
                # The marker is drawn on the PIN or on the end of its
                # 2.54 mm stub (that is what Part.nc / wire_soc_unit(ncs=) do,
                # because a marker on the pin would sit under the pin number).
                # `pin_geometry` returns (x, y) only -- the angle lives in
                # `pin_angle`. A pin's wire leaves in the direction OPPOSITE its
                # `at` angle (KiCad's angle points from the connection point
                # toward the body), which is the same rule `dir_of` encodes.
                ang = pin_angle(libname, name)[num]
                bx, by = {0: (1, 0), 90: (0, 1), 180: (-1, 0),
                          270: (0, -1)}[ang % 360]
                vx, vy = K.xform(-bx, -by, rot, mir)
                ex, ey = round(px + vx * 2.54, 2), round(py + vy * 2.54, 2)
                cands = ((round(px, 2), round(py, 2)), (ex, ey))
                hit = any(c in pts for c in cands)
                if hit:
                    found[(ref, num)] = True
                    detail.setdefault(base, []).append((ref, num))
    return found, detail


def main():
    found, detail = nc_pin_set()
    print(f"no-connected pins found in the schematics: {len(found)}")
    for base in sorted(detail):
        print(f"   {base:<24} {len(detail[base])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
