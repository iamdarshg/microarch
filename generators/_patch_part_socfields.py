"""Give the SoC symbol's Reference/Value a sensible home, automatically.

`Part.__init__` now forwards a `field_pos` and, for the RK3562 symbol, fills it
from `soc_pins.field_pos_for(unit)`. Doing it inside `Part` rather than in each
sheet means every sheet that places a SoC unit -- 01, 02, 05, 08 and the rest --
gets the labels outside the body without remembering to ask.

Symptom this fixes: on sheet 08 `U1` and `RK3562` printed on top of
`USB30_OTG0_SSRXN`, because the library puts both fields at the body centre and
a multi-unit BGA symbol is nothing but pin names inside that centre.
"""
import io

P = "generators/ic_sheet.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    def __init__(self, S, lib_id, ref, value, x, y, rot=0, mirror=None,
                 unit=1, footprint=None, datasheet=None, description=None,
                 fields=None):'''
NEW = '''    def __init__(self, S, lib_id, ref, value, x, y, rot=0, mirror=None,
                 unit=1, footprint=None, datasheet=None, description=None,
                 fields=None, field_pos=None):'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

OLD2 = '''        self.x, self.y = S.comp(lib_id, ref, value, x, y, rot=rot,
                                mirror=mirror, unit=unit,
                                footprint=footprint, datasheet=datasheet,
                                description=description, fields=fields)'''
NEW2 = '''        if field_pos is None and lib_id == SOC_LIB:
            # A multi-unit BGA symbol is pin names all the way to its centre,
            # which is exactly where the library parks Reference and Value.
            import soc_pins
            field_pos = soc_pins.field_pos_for(unit)
        self.x, self.y = S.comp(lib_id, ref, value, x, y, rot=rot,
                                mirror=mirror, unit=unit,
                                footprint=footprint, datasheet=datasheet,
                                description=description, fields=fields,
                                field_pos=field_pos)'''
assert s.count(OLD2) == 1
s = s.replace(OLD2, NEW2)

OLD3 = '''class Part:'''
NEW3 = '''SOC_LIB = "small-board:RK3562"


class Part:'''
assert s.count(OLD3) == 1
s = s.replace(OLD3, NEW3)

io.open(P, "w", encoding="utf-8").write(s)
print("patched ic_sheet.py: Part places SoC fields outside the body")
