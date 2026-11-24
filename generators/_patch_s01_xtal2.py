"""One-shot: derive the load-cap wires from the crystal's ACTUAL pin positions.

`cx = 400.0` is not on the 1.27 mm grid (315 x 1.27 = 400.05), so `comp()` snapped
the crystal to 400.05 and the pin stub ends off-grid — a hand-computed
`cx + leg*6.35` therefore trips `AssertionError: wire endpoint off grid`.

The rule: never predict a pin coordinate by arithmetic on an unsnapped x. Ask
the emitter (`S.pin(...)`) where the pin actually landed and build the wire from
that. It is the same reason `comp()` returns its snapped position.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    for i, (net, leg) in enumerate((("OSC_SOC_XIN", -1), ("OSC_SOC_XOUT", 1))):
        cref = ref("C")
        px = snap(cx + leg * 6.35)
        py = snap(y + 12.7)
        # stub end is 3.81 mm out from the pin, then straight down
        sx = snap(cx + leg * 6.35)
        S.wire(sx, y, px, y)
        S.wire(px, y, px, snap(py - 2.54))
        S.junction(px, y) if False else None
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "1", net)
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")'''

NEW = '''    for net, num in (("OSC_SOC_XIN", "1"), ("OSC_SOC_XOUT", "3")):
        # Where the pin ACTUALLY landed after snapping, not where arithmetic
        # says it should be: cx is 400.0 and 400.0/1.27 is not an integer.
        ppx, ppy = S.pin(XTAL, cx, y, 0, None, num)
        ex = snap(ppx + (3.81 if num == "1" else -3.81) * -1)
        ex = snap(ppx + (3.81 if num == "3" else -3.81))
        cref = ref("C")
        px = ex
        py = snap(ppy + 12.7)
        S.wire(ppx, ppy, ex, ppy)
        S.wire(ex, ppy, px, snap(py - 2.54))
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "1", net)
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")'''

assert s.count(OLD) == 1, "load-cap loop changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: load caps from actual pin positions")
