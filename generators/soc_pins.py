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


def wire_soc_unit(S, ref, x, y, unit, names, gnd_sym="power:GND",
                  skip=(), stub=STUB, label_rails=True):
    """Label every pin of one RK3562 unit. Returns {pin: net} for the record.

    Pins listed in `skip` are left for the caller to handle (usually because
    they need a series part, not a bare label).
    """
    pins = K.pin_units("small-board", "RK3562")[unit]
    out = {}
    for num, (px, py, ang) in pins.items():
        if num in skip:
            continue
        nm = names[num]
        gx, gy = K.xform(px, py, 0, None)
        ax, ay = snap(x + gx), snap(y + gy)
        # angle 0 = pin extends to the right of the body, 180 = to the left
        dx = 1 if ang == 0 else -1
        ex, ey = snap(ax + dx * stub), ay
        S.wire(ax, ay, ex, ey)
        if nets.is_ground(nm):
            S.pwr(gnd_sym, ex, ey, rot=0)
            out[num] = "GND"
            continue
        rail = nets.rail_for(nm)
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
