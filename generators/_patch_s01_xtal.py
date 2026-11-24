"""One-shot: draw the crystal's load caps as a real circuit, not as labels.

WHY: the previous version placed the two 12pF caps 72 mm to the LEFT of the
crystal and joined them with net labels only. That is electrically legal and
visually wrong -- every human-drawn oscillator has the caps adjacent to the
crystal with short wires, because the whole point of the load caps is that they
sit at the crystal pins. A reviewer reads a label-linked cap as "author did not
understand the oscillator".

Layout: crystal at (cx, y) horizontal, pin 1 stub left and pin 3 stub right.
Each stub turns down 2.54 mm past the body and meets the load cap's pin 1.
Pin 2 and pin 4 of the Crystal_GND24 symbol are the can/ground pins; they share
the same symbol coordinate, so one ground symbol serves both and the other is
left as the symbol's internal tie (KiCad marks it so).
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    S.comp("Device:Crystal_GND24_Small", "Y101", "24MHz", cx, y, rot=0,
           footprint="Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm")
    S.pin_label("Device:Crystal_GND24_Small", "Y101", cx, y, 0, None, "1",
                "OSC_SOC_XIN", stub=3.81)
    S.pin_label("Device:Crystal_GND24_Small", "Y101", cx, y, 0, None, "3",
                "OSC_SOC_XOUT", stub=3.81)
    S.pin_power("Device:Crystal_GND24_Small", "Y101", cx, y, 0, None, "2",
                "power:GND", stub=2.54)
    S.pin_power("Device:Crystal_GND24_Small", "Y101", cx, y, 0, None, "4",
                "power:GND", stub=2.54)
    for i, net in enumerate(("OSC_SOC_XIN", "OSC_SOC_XOUT")):
        cref = ref("C")
        px = cx - 72.0 + i * 15.24
        py = y + 10.16
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "1", net)
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "2",
                    "power:GND")
    S.text("24 MHz, CL=8pF; load caps 12pF nominal, tuned on the bench",
           cx - 8.0, 88.0, size=1.016, italic=True)'''

NEW = '''    XTAL = "Device:Crystal_GND24_Small"
    S.comp(XTAL, "Y101", "24MHz", cx, y, rot=0,
           footprint="Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm")
    # Crystal pins: 1 = XIN at symbol (-2.54, 0) pointing left, 3 = XOUT at
    # (+2.54, 0) pointing right, 2/4 = case ground at (0, -2.54) pointing down.
    S.pin_label(XTAL, "Y101", cx, y, 0, None, "1", "OSC_SOC_XIN", stub=3.81)
    S.pin_label(XTAL, "Y101", cx, y, 0, None, "3", "OSC_SOC_XOUT", stub=3.81)
    S.pin_power(XTAL, "Y101", cx, y, 0, None, "2", "power:GND", stub=2.54)

    # Load caps: one per leg, placed directly under the crystal and wired to the
    # pin stub. A 12 pF cap with a 24 MHz/CL=8 pF crystal gives the usual
    # ~10 pF effective load once the 2-3 pF of pad and trace is added.
    for i, (net, leg) in enumerate((("OSC_SOC_XIN", -1), ("OSC_SOC_XOUT", 1))):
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
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")
    S.text("24 MHz, CL=8pF; load caps 12pF nominal, tuned on the bench",
           cx - 20.0, snap(y + 30.48), size=1.016, italic=True)'''

assert s.count(OLD) == 1, "crystal block changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: crystal load caps wired")
