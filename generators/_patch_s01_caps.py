"""One-shot: the crystal load caps must call comp() with an explicit ref.

`Sch.comp()` returns `(x, y)` after snapping -- it does NOT return the reference,
and it does not generate one either (`ref` is a required argument). My rewrite
wrote `ref("C")` inside a tuple-index expression, which allocated a designator
per access and then ignored it, leaving the caps placed with whatever the loop
had, plus a stray `ref("C")` inside `pin_label`'s first argument. That would have
emitted two capacitors with no Reference of their own order and a label attached
to a symbol that does not exist.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    for i, net in enumerate(("OSC_SOC_XIN", "OSC_SOC_XOUT")):
        c = S.comp("Device:C_Small", ref("C"), "12pF", cx - 72.0 + i * 15.24,
                   y + 10.16, rot=0)
        S.pin_label("Device:C_Small", c[2] if len(c) > 2 else ref("C"),
                    cx - 72.0 + i * 15.24, y + 10.16, 0, None, "1", net)'''
NEW = '''    for i, net in enumerate(("OSC_SOC_XIN", "OSC_SOC_XOUT")):
        cref = ref("C")
        px = cx - 72.0 + i * 15.24
        py = y + 10.16
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "1", net)
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "2",
                    "power:GND")'''
assert s.count(OLD) == 1, "load-cap block changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: crystal load caps")
