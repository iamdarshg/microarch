"""One-shot: the load caps' net labels are redundant and the stub is doubled.

The wire from the crystal's pin stub already reaches each cap's pin 1, so the cap
does not need its own net label -- and because C_Small's pin 1 points UP, that
label prints vertically along the wire, which reads as clutter and hides the
cap value. Worse, `pin_label(stub=3.81)` already draws the horizontal stub, so
the extra `S.wire(ppx, ppy, ex, ppy)` was a duplicate segment on top of it.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        S.wire(ppx, ppy, ex, ppy)
        S.wire(ex, ppy, px, snap(py - 2.54))
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_label("Device:C_Small", cref, px, py, 0, None, "1", net)
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")'''
NEW = '''        # The crystal's labelled stub already runs to ex, so the cap just needs
        # a wire down onto it -- a second label here would print vertically over
        # the capacitor body and say nothing new.
        S.wire(ex, ppy, px, snap(py - 2.54))
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")'''
assert s.count(OLD) == 1, "load-cap body changed"
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched: cap labels removed, stub deduped")
