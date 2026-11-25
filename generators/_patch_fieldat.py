"""One-shot: let a caller place a symbol's fields where a human would drag them.

WHY. `Device:R_Small` defines its Reference at (0, 0) rotated 90 and its Value
at (1.778, 0) rotated 90 -- geometry designed for a HORIZONTAL resistor. The
moment the part is placed vertically (rot=0, pins up/down, which is how a
pull-up or a series resistor is always drawn) both fields land on top of the
body and read as vertical text struck through the component. That is the
loudest machine-generated tell on a page full of passives, and sheet 07 showed
it on all eleven resistors.

KiCad itself solves this by dragging the fields; a generator has to say where
they go. So `comp()` gains `field_at` -- a dict mapping a property name to an
absolute (dx, dy, rot, justify) offset from the placement point, taking
precedence over the library's own geometry.
"""
import io

P = "generators/kicad_sch.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    def comp(self, lib_id, ref, value, x, y, rot=0, mirror=None, unit=1,
             footprint="", datasheet="~", description="", extra_props=None,
             fields=None, dnp=False, hide_ref=False, hide_value=False):'''
NEW = '''    def comp(self, lib_id, ref, value, x, y, rot=0, mirror=None, unit=1,
             footprint="", datasheet="~", description="", extra_props=None,
             fields=None, dnp=False, hide_ref=False, hide_value=False,
             field_at=None):'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''        def field_at(name, dflt):
            if name in lprops:'''
NEW2 = '''        field_at = field_at or {}

        def field_at(name, dflt):
            if name in field_at:
                px, py, prot, justify = field_at[name]
                return x + px, y + py, prot, justify
            if name in lprops:'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

# field_at now returns a 4-tuple for all paths; unpack accordingly.
OLD3 = '''        ax, ay, arot, ahide = field_at("Reference", (2.54, -1.27, hide_ref))
        bx, by, brot, bhide = field_at("Value", (2.54, 1.27, hide_value))

        def justify_for(name, cx, cy):
            if name not in lprops:
                return "left"
            rel = lprops[name][0]
            if abs(rel) < 0.01:
                return None
            return "left" if rel > 0 else "right"'''
NEW3 = '''        ax, ay, arot, ajust = field_at("Reference", (2.54, -1.27, 0, None))
        bx, by, brot, bjust = field_at("Value", (2.54, 1.27, 0, None))

        def justify_for(name, cx, cy):
            if name in field_at:
                return field_at[name][3]
            if name not in lprops:
                return "left"
            rel = lprops[name][0]
            if abs(rel) < 0.01:
                return None
            return "left" if rel > 0 else "right"'''
assert s.count(OLD3) == 1, s.count(OLD3)
s = s.replace(OLD3, NEW3)

# hide flags: an explicit override does not mean "hide"
OLD4 = '''            prop("Reference", ref, ax, ay, hide_ref or ahide,
                 justify_for("Reference", ax, ay), arot),
            prop("Value", value, bx, by, hide_value or bhide,
                 justify_for("Value", bx, by), brot),'''
NEW4 = '''            prop("Reference", ref, ax, ay, hide_ref,
                 justify_for("Reference", ax, ay), arot),
            prop("Value", value, bx, by, hide_value,
                 justify_for("Value", bx, by), brot),'''
assert s.count(OLD4) == 1, s.count(OLD4)
s = s.replace(OLD4, NEW4)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: comp(field_at=...) places Reference/Value explicitly")
