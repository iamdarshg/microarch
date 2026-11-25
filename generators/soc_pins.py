"""Wire every pin of the RK3562 symbol on a sheet.

The rule a reviewer applies to a BGA schematic is simple: no pin may be left
dangling. This module does the mechanical part of that -- walk the symbol's
pins for one unit, decide the net from `nets.py`, and either drop a net label
on a stub (signals, rails) or a ground symbol (grounds).

Why a helper instead of inline loops in each sheet: the nine interface units are
drawn on six different sheets, and every one of them needs exactly this. Doing
it per-sheet is how the ground pins end up half-connected.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import nets
from sch_idioms import Sheet, snap, STUB

SOC = "small-board:RK3562"


def load_pin_names(root):
    import json
    p = os.path.join(root, "research", "rk3562", "pin_names.json")
    return json.load(open(p, encoding="utf-8"))["names"]


def field_pos_for(unit):
    """Where to put U1's Reference and Value for ONE unit of the SoC.

    The library puts both at (0, 5.08) and (0, 2.54) -- the middle of the body.
    For a single-unit part that is fine. For a multi-unit BGA symbol every unit
    is a tall box of pin names, so the centre is exactly where the names are:
    on sheet 08 `U1 RK3562` printed on top of `USB30_OTG0_SSRXN`.

    A human puts them just outside the top-left corner, and so does this.
    """
    pins = K.pin_units("small-board", "RK3562")[unit]
    xs = [v[0] for v in pins.values()]
    ys = [v[1] for v in pins.values()]
    left = min(xs) - 2.54          # outer end of the left pin stubs
    # `field_pos` is applied in SCHEMATIC space, where +y points DOWN, so the
    # symbol's upward direction is negative y here.
    #
    # The body top sits MARGIN + TOP_TITLE = 5.08 mm above the topmost pin, and
    # the unit title is drawn 1.27 mm INSIDE that edge. Placing Value at the
    # edge therefore printed it over the title (seen on sheet 08), so both
    # fields go one and two grid pitches ABOVE the body.
    body_top = max(ys) + 5.08
    return {"Reference": (left, -(body_top + 5.08), 0, "left"),
            "Value": (left, -(body_top + 2.54), 0, "left")}


def wire_soc_unit(S, ref, x, y, unit, names, gnd_sym="power:GND",
                  skip=(), stub=STUB, label_rails=True,
                  overrides=None, ncs=()):
    """Label every pin of one RK3562 unit. Returns {pin: net} for the record.

    Pins listed in `skip` are left for the caller to handle (usually because
    they need a series part, not a bare label).

    `overrides` maps pin number -> the net name THIS sheet uses, for pins whose
    datasheet name is not the net name (`I2C0_SCL` -> `PMIC_SCL`). `ncs` lists
    pins that are deliberately unused; they get a no-connect marker instead of a
    label, so the netlist contains no accidental one-node net.
    """
    pins = K.pin_units("small-board", "RK3562")[unit]
    overrides = overrides or {}
    out = {}
    for num, (px, py, ang) in pins.items():
        if num in skip:
            continue
        nm = overrides.get(num, names[num])
        gx, gy = K.xform(px, py, 0, None)
        ax, ay = snap(x + gx), snap(y + gy)
        # KiCad's pin angle points FROM the connection point TOWARD the body, so
        # the wire leaves in the OPPOSITE direction. A left-edge pin sits at
        # x=-22.86 with angle 0 (pointing right, into the body), so its stub must
        # go LEFT. Getting this backwards drew every SoC stub INTO the body: the
        # labels then printed on top of the pin names and every no-connect marker
        # landed inside the rectangle. Connectivity still passed (the label sat on
        # its own 2.54 mm wire), which is why only the render showed it.
        dx = -1 if ang == 0 else 1
        ex, ey = snap(ax + dx * stub), ay
        if num in ncs:
            # The marker goes ON THE PIN, not at the end of a stub that is never
            # drawn. Putting it at `ex, ey` left the pin itself bare, which ERC
            # reports twice: `pin_not_connected` for the pin and
            # `no_connect_dangling` for the marker floating 2.54 mm away. Same
            # rule as `Part.nc()`, which has always used the pin position.
            S.no_connect(ax, ay)
            out[num] = None
            continue
        S.wire(ax, ay, ex, ey)
        # Overrides name a real net, so the rail/ground classification must be
        # skipped for them: calling a logic signal a rail puts a power symbol on
        # it, and that is unrecoverable in a netlist.
        if num not in overrides and nets.is_ground(nm):
            S.pwr(gnd_sym, ex, ey, rot=0)
            out[num] = "GND"
            continue
        rail = None if num in overrides else nets.rail_for(nm)
        if rail:
            out[num] = rail
            if label_rails:
                S.global_label(rail, ex, ey, rot=0 if dx > 0 else 180,
                               shape="input",
                               justify="left" if dx > 0 else "right")
            continue
        out[num] = nm
        S.label(nm, ex, ey, rot=0 if dx > 0 else 180,
                justify="left" if dx > 0 else "right")
    return out
