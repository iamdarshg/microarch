"""One-shot fix: the field-override dict and the inner helper must not share a name.

`_patch_fieldat.py` added `field_at` both as a `comp()` keyword argument and as
an inner function, so the dict was shadowed by the function and
`name in field_at` raised `TypeError: argument of type 'function' is not
iterable`. Rename the parameter to `field_pos`; the helper keeps its name.
"""
import io

P = "generators/kicad_sch.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''             fields=None, dnp=False, hide_ref=False, hide_value=False,
             field_at=None):'''
NEW = '''             fields=None, dnp=False, hide_ref=False, hide_value=False,
             field_pos=None):'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''        field_at = field_at or {}

        def field_at(name, dflt):
            if name in field_at:
                px, py, prot, justify = field_at[name]
                return x + px, y + py, prot, justify'''
NEW2 = '''        field_pos = field_pos or {}

        def field_at(name, dflt):
            if name in field_pos:
                px, py, prot, justify = field_pos[name]
                return x + px, y + py, prot, justify'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

OLD3 = '''        def justify_for(name, cx, cy):
            if name in field_at:
                return field_at[name][3]'''
NEW3 = '''        def justify_for(name, cx, cy):
            if name in field_pos:
                return field_pos[name][3]'''
assert s.count(OLD3) == 1, s.count(OLD3)
s = s.replace(OLD3, NEW3)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: comp(field_pos=...) (name collision removed)")
