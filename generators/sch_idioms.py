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

try:
    import nets
except ImportError:  # called from another cwd
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import nets

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

GRID = 1.27
STUB = 2.54


# --------------------------------------------------------------------------
# Pin direction
# --------------------------------------------------------------------------

def pin_angle(libname: str, name: str) -> dict[str, int]:
    """Pin number -> the pin's `at` angle (0 right, 90 up, 180 left, 270 down).

    A KiCad pin's `(at x y angle)` gives the CONNECTION POINT, and `angle` is
    the direction the pin body runs from that point TOWARD the symbol body. The
    wire therefore leaves along the opposite direction: a pin at angle 0 has its
    connection point on the LEFT of the body and the wire leaves to the LEFT.

    Getting this backwards is silent and dangerous: every stub is drawn inward,
    and a two-pin part whose pins face each other (a crystal, a resistor) gets
    both stubs landing on the symbol centre, shorting the two nets while the
    schematic still plots. See `generators/_patch_dir_of.py` for the evidence.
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
    # symbol-space vector pointing from the connection point INTO the body,
    # so the outward wire direction is its negation.
    bx, by = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[ang % 360]
    vx, vy = -bx, -by
    # rotate on screen (screen y is down, so `xform` negates the y component)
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
        x, y = snap(x), snap(y)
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
            # Dispatch on the same classifier `Res.label` and `Part.label` use.
            # This method used to call `self.s.label(...)` unconditionally, so a
            # rail reaching a resistor got a LOCAL label while the decoupling
            # bank on the same net got a GLOBAL one -- ERC reported each as
            # `same_local_global_label` (52 of them) and, worse, the local one
            # would not have joined the rail on any other sheet. Grounds get the
            # power symbol, not a label, so they are not named twice either.
            kind = nets.net_kind(net)
            if kind == "gnd":
                self.s.pwr("power:GND", ex, ey, rot=0)
            elif kind == "rail":
                self.s.global_label(net, ex, ey, rot=rot_lbl, shape="input",
                                    size=size, justify=just)
            else:
                self.s.label(net, ex, ey, rot=rot_lbl, size=size, justify=just)
        return ex, ey

    def pin_nc(self, lib_id, ref, x, y, rot, mirror, number):
        x, y = snap(x), snap(y)
        px, py = self.s.pin(lib_id, x, y, rot, mirror, number)
        self.s.no_connect(px, py)

    def pin_power(self, lib_id, ref, x, y, rot, mirror, number, sym,
                  stub=STUB, rot_sym=None):
        """Stub then a power symbol (GND / +3V3 / VBUS ...)."""
        x, y = snap(x), snap(y)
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
                 pitch=11.43, bus_stub=6.35):
        """A row of decoupling caps hanging off a shared rail bus.

        The idiom, because getting it wrong is what makes a schematic look
        auto-drawn: a horizontal bus at the top labelled ONCE at its left end,
        each cap dropping vertically off it with a junction dot where it taps,
        and its own ground symbol underneath. Placing a rail label on every cap
        and letting the label and ground text collide with the symbol body
        instead reads as machine output.

        The rail is carried by a GLOBAL label, not a local one: rails leave this
        sheet for the PMIC sheet, and a local label would silently not connect
        (verified in `generators/test_hier.py`).

        `y` is the bus height; the caps hang below it. Returns the row's refs.
        """
        x0 = snap(x)
        out = []
        cy = snap(y + bus_stub + 2.54)
        for i, (val, ref) in enumerate(zip(values, refs)):
            cx = snap(x0 + i * pitch)
            import fp_defaults
            self.s.comp("Device:C_Small", ref, val, cx, cy, rot=0,
                        footprint=fp_defaults.for_passive(
                            "Device:C_Small", val, ref))
            top = snap(cy - 2.54)          # pin 1, symbol +y is screen up
            bot = snap(cy + 2.54)          # pin 2
            self.s.wire(cx, top, cx, snap(y))
            self.s.junction(cx, snap(y))
            self.s.pwr(gnd_sym, cx, bot, rot=0)   # glyph hangs below
            out.append(ref)
        # The bus must be a CHAIN of segments, not one long wire with taps in
        # its middle: KiCad does not connect a junction that sits inside a wire.
        # Evidence: across the 87 demo schematics shipped with KiCad 9 there are
        # 12287 wires and ZERO mid-wire junctions -- junctions always land on
        # wire endpoints. A single long wire silently drops every tap except
        # those at its two ends, which is exactly the ERC failure this fixes.
        yb = snap(y)
        taps = [snap(x0 + i * pitch) for i in range(len(values))]
        x1 = snap(x0 - 5.08)
        pts = [x1] + taps
        for a, b in zip(pts, pts[1:]):
            self.s.wire(a, yb, b, yb)
        self.s.global_label(rail, x1, yb, rot=180, shape="input",
                            justify="right")
        return out

    def pwr_flag(self, net, x, y, rot=90):
        """A PWR_FLAG on `net`, which is how KiCad is told power originates here.

        WHY THIS IS NEEDED AND WHY IT IS NOT A HACK

        `power:GND`, `power:+3V3` and friends are symbols whose single pin is
        typed `power_in`. ERC's `power_pin_not_driven` rule asks "is some
        `power_out` pin driving this net", and on a board whose rails come from a
        connector, a battery or a module -- rather than from a regulator symbol
        that declares `power_out` -- nothing ever is. KiCad ships `PWR_FLAG`
        precisely for that case: its pin is `power_out`, connected to nothing but
        the net, so it declares "this net is driven" without inventing a part.

        This is not suppressing a real error: an undriven net would be a genuine
        fault on a net that no external source reaches, and those still show up
        because they have no flag. Only the nets named in the caller get one.

        Placed at the net's label anchor with the flag body pointing away from
        the wire, so the mark does not cover the net name.
        """
        x, y = snap(x), snap(y)
        self.s.record(x, y, x, y, net)
        self.s.comp("power:PWR_FLAG", f"#FLG{self.s._next_pwr():03d}",
                    "PWR_FLAG", x, y, rot, hide_ref=True)

    def series_res(self, net_in, net_out, value, ref, x, y, rot=0):
        """Vertical resistor with a label on each end."""
        import fp_defaults
        x, y = self.s.comp("Device:R_Small", ref, value, x, y, rot=rot,
                           footprint=fp_defaults.for_passive(
                               "Device:R_Small", value, ref))
        self.pin_label("Device:R_Small", ref, x, y, rot, None, "1", net_in)
        self.pin_label("Device:R_Small", ref, x, y, rot, None, "2", net_out)
        return ref

    def pullup(self, net, rail, value, ref, x, y, rot=0):
        return self.series_res(net, rail, value, ref, x, y, rot=rot)

    def section(self, title, x, y, w=48.0, size=2.032):
        """A titled frame around a functional block.

        Human schematics are divided into named blocks. Without them, ten
        clusters on one page read as a soup of parts.
        """
        x, y = snap(x), snap(y)
        self.s.rect(x, y, snap(x + w), snap(y + 2.54), width=0.1524)
        self.s.text(title, snap(x + 1.27), snap(y - 1.905), size=size,
                    bold=True)

    def reserved(self, ref):
        self._refs.add(ref)
        return ref


def snap(v):
    return round(round(v / GRID) * GRID, 4)