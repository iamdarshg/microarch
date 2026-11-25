"""Tie the module's eight bottom GND pads to ONE bus and ONE ground symbol.

Eight power symbols at 2.54 mm spacing stack their triangles and their "GND"
text on top of each other. A human draws the bus: a stub down from each pad, one
horizontal wire, a junction at every tap, and a single ground symbol at the end.

Rule that makes this safe (b15): KiCad does not connect a junction that lies
inside a wire, so the bus is drawn as CHAINED SEGMENTS between the tap
coordinates, never as one long wire with taps in its middle.
"""
import io

P = "generators/sheet_07_halow.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    hw.global_nets.update(GLOBAL)
    hw.wire(dict(NET), nc=NC)'''
NEW = '''    hw.global_nets.update(GLOBAL)

    # Eight GND pads on the bottom edge: one bus, one symbol. Eight individual
    # power symbols at 2.54 mm pitch print eight overlapping triangles.
    gnd_pads = [n for n, nm in K.pin_names(HALOW, "HT-HC01-V2").items()
                if nm == "GND"]
    gnd_pads.sort(key=lambda n: hw.at(n)[0])
    netmap = {k: v for k, v in NET.items() if k not in gnd_pads}
    hw.wire(netmap, nc=NC)
    ybus = None
    taps = []
    for n in gnd_pads:
        px, py = hw.at(n)
        ex, ey = snap(px), snap(py - 5.08)   # bottom pins point up: go DOWN
        S.wire(px, py, ex, ey, net="GND")
        taps.append(ex)
        ybus = ey
    for x1, x2 in zip(taps, taps[1:]):
        S.wire(x1, ybus, x2, ybus, net="GND")
    for x in taps[1:-1]:
        S.junction(x, ybus, net="GND")
    S.pwr("power:GND", taps[0], ybus, rot=0)'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched sheet_07: bottom GND pads on one bus")
