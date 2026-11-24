"""Human-style schematic idioms built on the low-level emitter.

A human drawing a dense BGA board does not run a wire across the sheet for
every net. They put a short stub on the pin, write the net name on it, and let
the name do the connecting. That is what this module provides:

    S.pin_label(lib_id, ref, x, y, rot, mirror, "12", "DDR_DQ0")

It computes where the pin lands (`Sch.pin`), decides which way the pin points
(`pin_dir`), draws a 2.54 mm stub outward, and puts the label at the end with
the text justified away from the body.

Also provided: banks of decoupling caps, series resistors, pull-ups, and
net-tie/flag conventions, because those are the repeated motifs that make a
schematic read as machine-drawn when they are done sloppily.
"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

GRID = 1.27
STUB = 2.54


# --------------------------------------------------------------------------
# Pin direction
# --------------------------------------------------------------------------

def pin_angle(libname: str, name: str) -> dict[str, int]:
    """Pin number -> the pin's `at` angle (0 right, 90 up, 180 left, 270 down).

    A KiCad pin's angle is the direction the pin *extends from its body*, i.e.
    the wire attaches at the far end. So a pin at angle 0 has its connection
    point to the RIGHT of the symbol body and the wire leaves to the right.
    """
    blk = K.resolve_extends(libname, name)
    out = {}
    for m in re.finditer(
        r"\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*\(length ([-\d.]+)\)"
        r'.*?\(number "([^"]+)"',
        blk,
        re.S,
    ):
        _x, _y, ang, _len, num = m.groups()
        out[num] = int(ang)
    return out


def dir_of(ang: int, rot: int, mirror: str | None) -> tuple[int, int]:
    """Screen-space unit direction a pin's wire leaves in.

    The symbol-space pin angle is rotated by the instance rotation, then the
    mirror is applied in screen space -- the same order KiCad uses for
    positions (see `K.xform`), which is not the order one expects.
    """
    # symbol-space vector, y up
    vx, vy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[ang % 360]
    # rotate CCW on screen (screen y is down, so negate the y component)
    dx, dy = K.xform(vx, vy, rot, None)
    if mirror == "x":
        dy = -dy
    elif mirror == "y":
        dx = -dx
    return int(round(dx)), int(round(dy))


# --------------------------------------------------------------------------
# Sheet helpers
# --------------------------------------------------------------------------

class Sheet:
    """Wrap a `K.Sch` and add the idioms."""

    def __init__(self, sch, project):
        self.s = sch
        self.project = project
        self._refs = set()

    # -- pass-throughs --------------------------------------------------
    def __getattr__(self, item):
        return getattr(self.s, item)

    # -- net-label stubs -------------------------------------------------
    def pin_label(self, lib_id, ref, x, y, rot, mirror, number, net,
                  stub=STUB, size=K.FONT, hide=False):
        """Stub + label on one pin. Returns the label's coordinate."""
        px, py = self.s.pin(lib_id, x, y, rot, mirror, number)
        libname, name = lib_id.split(":", 1)
        ang = pin_angle(libname, name)[number]
        dx, dy = dir_of(ang, rot, mirror)
        ex, ey = round(px + dx * stub, 4), round(py + dy * stub, 4)
        if (ex, ey) != (px, py):
            self.s.wire(px, py, ex, ey)
        # text runs away from the body
        if dx > 0:
            rot_lbl, just = 0, "left"
        elif dx < 0:
            lbl_dir = 180
            rot_lbl, just = 180, "right"
        elif dy < 0:
            rot_lbl, just = 90, "left"
        else:
            rot_lbl, just = 270, "left"
        if not hide:
            self.s.label(net, ex, ey, rot=rot_lbl, size=size, justify=just)
        return ex, ey

    def pin_nc(self, lib_id, ref, x, y, rot, mirror, number):
        px, py = self.s.pin(lib_id, x, y, rot, mirror, number)
        self.s.no_connect(px, py)

    def pin_power(self, lib_id, ref, x, y, rot, mirror, number, sym,
                  stub=STUB, rot_sym=None):
        """Stub then a power symbol (GND / +3V3 / VBUS ...)."""
        px, py = self.s.pin(lib_id, x, y, rot, mirror, number)
        libname, name = lib_id.split(":", 1)
        ang = pin_angle(libname, name)[number]
        dx, dy = dir_of(ang, rot, mirror)
        ex, ey = round(px + dx * stub, 4), round(py + dy * stub, 4)
        if (ex, ey) != (px, py):
            self.s.wire(px, py, ex, ey)
        if rot_sym is None:
            # GND points down, rails point up
            rot_sym = 0 if sym == "power:GND" else 0
        # the power symbol's own pin is at (0,0) so placing it at (ex,ey) connects
        pdir = 90 if dx > 0 else 270 if dx < 0 else (180 if dy < 0 else 0)
        self.s.pwr(sym, ex, ey, rot=pdir)
        return ex, ey

    # -- repeated motifs --------------------------------------------------
    def decouple(self, rail, x, y, values, refs, gnd_sym="power:GND",
                 pitch=7.62, vertical=True):
        """A row of decoupling caps from `rail` to ground.

        Human schematics draw these as a tidy row with the rail label repeated
        on each cap rather than a long rail wire, because a long wire crossing
        half the sheet is what makes a schematic look auto-generated.
        """
        out = []
        for i, (val, ref) in enumerate(zip(values, refs)):
            cx = x + i * pitch
            self.s.comp("Device:C_Small", ref, val, cx, y, rot=0)
            # pin1 at (0,+2.54), pin2 at (0,-2.54) in symbol space -> on screen
            # pin1 is above, pin2 below
            self.pin_label("Device:C_Small", ref, cx, y, 0, None, "1", rail,
                           stub=STUB)
            self.pin_power("Device:C_Small", ref, cx, y, 0, None, "2", gnd_sym,
                           stub=STUB)
            out.append(ref)
        return out

    def series_res(self, net_in, net_out, value, ref, x, y, rot=0):
        """Vertical resistor with a label on each end."""
        self.s.comp("Device:R_Small", ref, value, x, y, rot=rot)
        self.pin_label("Device:R_Small", ref, x, y, rot, None, "1", net_in)
        self.pin_label("Device:R_Small", ref, x, y, rot, None, "2", net_out)
        return ref

    def pullup(self, net, rail, value, ref, x, y, rot=0):
        return self.series_res(net, rail, value, ref, x, y, rot=rot)

    def reserved(self, ref):
        self._refs.add(ref)
        return ref


def snap(v):
    return round(round(v / GRID) * GRID, 4)