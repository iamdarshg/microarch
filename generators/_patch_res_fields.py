"""One-shot: a vertical passive gets its fields beside the body, not across it.

`Device:R_Small` and `Device:C_Small` are defined for horizontal placement: the
Reference sits at the centre rotated 90 and the Value just to its right. Place
one vertically -- pins up and down, which is how every pull-up, series resistor
and decoupling cap is drawn -- and both fields land inside the body as vertical
text struck through the part. That is what all eleven resistors on sheet 07
looked like.

So `Res` now passes an explicit `field_pos` whenever it is vertical: Reference
to the left of the body, Value to the right, both horizontal and justified away
from the part. Horizontal placements keep the library's own geometry.
"""
import io

P = "generators/ic_sheet.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''        self.x, self.y = S.comp(self.libid, ref, value, x, y, rot=rot,
                                mirror=mirror, footprint=footprint)'''
NEW = '''        # A vertical two-pin part needs its fields BESIDE the body: the
        # library defines them for horizontal placement, where a vertical
        # instance prints Ref and Value straight through the part.
        fpos = None
        if rot % 180 == 0:
            fpos = {"Reference": (-3.302, 0.0, 0, "right"),
                    "Value": (3.302, 0.0, 0, "left")}
        self.x, self.y = S.comp(self.libid, ref, value, x, y, rot=rot,
                                mirror=mirror, footprint=footprint,
                                field_pos=fpos)'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: vertical Res places fields beside the body")
