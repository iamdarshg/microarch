"""Fix dir_of(): the outward wire direction is the OPPOSITE of the pin angle.

KiCad pin semantics: `(at x y angle)` is the CONNECTION POINT, and `angle` is
the direction the pin body runs from that point toward the symbol body. So the
wire leaves along -angle.

Evidence that the old code was inverted:
  * `Device:Crystal_Small` pin 1 (-2.54,0) ang 0 and pin 2 (2.54,0) ang 180.
    Old dir_of gave (+1,0) and (-1,0): both stubs ended at the symbol centre
    (0,0), so OSC_SOC_XIN and OSC_SOC_XOUT were attached to the same items.
    ERC said exactly that: "Both OSC_SOC_XIN and OSC_SOC_XOUT are attached to
    the same items".
  * Same for R_Small pin1 (0,2.54) ang 270 -> screen (0,+1) = centre, and
    pin2 (0,-2.54) ang 90 -> screen (0,-1) = centre. That is why R101/R102/R103
    each reported their two nets as attached to the same items.
  * RK3562 unit 1: every left-side pin sits at x=-22.86 with angle 0, so the old
    direction pointed right, i.e. INTO the 45.72 mm wide body.
"""
import io
import sys

P = r"generators/sch_idioms.py"
t = io.open(P, encoding="utf-8").read()

old_doc = '''    A KiCad pin's angle is the direction the pin *extends from its body*, i.e.
    the wire attaches at the far end. So a pin at angle 0 has its connection
    point to the RIGHT of the symbol body and the wire leaves to the right.
    """'''

new_doc = '''    A KiCad pin's `(at x y angle)` gives the CONNECTION POINT, and `angle` is
    the direction the pin body runs from that point TOWARD the symbol body. The
    wire therefore leaves along the opposite direction: a pin at angle 0 has its
    connection point on the LEFT of the body and the wire leaves to the LEFT.

    Getting this backwards is silent and dangerous: every stub is drawn inward,
    and a two-pin part whose pins face each other (a crystal, a resistor) gets
    both stubs landing on the symbol centre, shorting the two nets while the
    schematic still plots. See `generators/_patch_dir_of.py` for the evidence.
    """'''

old_fn = '''    # symbol-space vector, y up
    vx, vy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[ang % 360]
    # rotate CCW on screen (screen y is down, so negate the y component)
    dx, dy = K.xform(vx, vy, rot, None)'''

new_fn = '''    # symbol-space vector pointing from the connection point INTO the body,
    # so the outward wire direction is its negation.
    bx, by = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[ang % 360]
    vx, vy = -bx, -by
    # rotate on screen (screen y is down, so `xform` negates the y component)
    dx, dy = K.xform(vx, vy, rot, None)'''

for a, b, label in ((old_doc, new_doc, "docstring"), (old_fn, new_fn, "body")):
    if a not in t:
        sys.exit(f"PATCH TARGET NOT FOUND ({label}) -- inspect sch_idioms.dir_of")
    t = t.replace(a, b)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("patched dir_of in", P)
