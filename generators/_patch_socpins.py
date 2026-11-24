"""One-shot: give wire_soc_unit() per-pin net overrides and no-connects.

WHY: the RK3562 symbol partitions its 478 balls into 12 units by function, and
a unit does not map 1:1 onto a sheet. Unit 11 (SYS) holds all six I2C buses, all
eight UART balls, the clock pins, the ADC inputs and the boot straps -- the
system sheet needs most of it, but some pins are genuinely unused and a few must
carry a real net name (`I2C0_SCL` has to become `PMIC_SCL`, because that is the
name sheet 03 already uses for the RK809 bus).

Without an override the helper derives the net from the DATASHEET pin name,
which is right for interfaces drawn on their own sheet but leaves a SYS pin
labelled `I2C0_SCL` while the PMIC sheet says `PMIC_SCL` -- two nets that look
related and are not connected. That is the same class of silent defect as the
VCC_DDR/GND short.

`ncs` is needed because a pin that is neither labelled nor no-connected is an
open circuit nobody decided about.
"""
import io

P = "generators/soc_pins.py"
s = io.open(P, encoding="utf-8").read()

OLD_SIG = '''def wire_soc_unit(S, ref, x, y, unit, names, gnd_sym="power:GND",
                  skip=(), stub=STUB, label_rails=True):
    """Label every pin of one RK3562 unit. Returns {pin: net} for the record.

    Pins listed in `skip` are left for the caller to handle (usually because
    they need a series part, not a bare label).
    """'''
NEW_SIG = '''def wire_soc_unit(S, ref, x, y, unit, names, gnd_sym="power:GND",
                  skip=(), stub=STUB, label_rails=True,
                  overrides=None, ncs=()):
    """Label every pin of one RK3562 unit. Returns {pin: net} for the record.

    Pins listed in `skip` are left for the caller to handle (usually because
    they need a series part, not a bare label).

    `overrides` maps pin number -> the net name THIS sheet uses, for pins whose
    datasheet name is not the net name (`I2C0_SCL` -> `PMIC_SCL`). `ncs` lists
    pins that are deliberately unused; they get a no-connect marker instead of a
    label, so the netlist contains no accidental one-node net.
    """'''
assert s.count(OLD_SIG) == 1, "wire_soc_unit signature changed"
s = s.replace(OLD_SIG, NEW_SIG)

OLD_LOOP = '''    pins = K.pin_units("small-board", "RK3562")[unit]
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
        if nets.is_ground(nm):'''
NEW_LOOP = '''    pins = K.pin_units("small-board", "RK3562")[unit]
    overrides = overrides or {}
    out = {}
    for num, (px, py, ang) in pins.items():
        if num in skip:
            continue
        nm = overrides.get(num, names[num])
        gx, gy = K.xform(px, py, 0, None)
        ax, ay = snap(x + gx), snap(y + gy)
        # angle 0 = pin extends to the right of the body, 180 = to the left
        dx = 1 if ang == 0 else -1
        ex, ey = snap(ax + dx * stub), ay
        if num in ncs:
            S.no_connect(ex, ey)
            out[num] = None
            continue
        S.wire(ax, ay, ex, ey)
        # Overrides name a real net, so the rail/ground classification must be
        # skipped for them: calling a logic signal a rail puts a power symbol on
        # it, and that is unrecoverable in a netlist.
        if num not in overrides and nets.is_ground(nm):'''
assert s.count(OLD_LOOP) == 1, "wire_soc_unit loop changed"
s = s.replace(OLD_LOOP, NEW_LOOP)

OLD_RAIL = '''        rail = nets.rail_for(nm)
        if rail:'''
NEW_RAIL = '''        rail = None if num in overrides else nets.rail_for(nm)
        if rail:'''
assert s.count(OLD_RAIL) == 1, "rail branch changed"
s = s.replace(OLD_RAIL, NEW_RAIL)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: soc_pins overrides + ncs")
