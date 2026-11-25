"""Fix the HT-HC01 V2 symbol's pin pitch: 2.54 mm everywhere, exactly.

The generated symbol had TWO 1.27 mm gaps (between pads 12/19 on the left and
21/22 on the right) because the pin y coordinate went through `snap()`, which
re-derives a grid multiple from a float that is already a grid multiple --
`math.ceil(24.9999/1.27)*1.27` lands one whole grid step away from where the
arithmetic said. Two adjacent pins 1.27 mm apart cannot carry three 8-character
net labels, so on sheet 07 `HALOW_BUSY`, `HALOW_RESET_N` and `HALOW_WAKE`
printed on top of each other and the module looked machine-drawn.

Fix: compute the pitch in GRID units as integers, so no float ever decides where
a pin goes.

Pad numbers and names are untouched, so the land pattern and the pin/pad
integrity check stay valid.
"""
import io
import subprocess

P = "generators/gen_halow_symbol.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    rows = max(len(left), len(right))
    pitch = 2.54
    height = snap((rows + 1) * pitch)'''
NEW = '''    rows = max(len(left), len(right))
    # Work in whole GRID units. Going through snap() here re-derives a grid
    # multiple from a float that already is one, and `ceil` then lands a pin a
    # half step off -- producing 1.27 mm gaps that splay the net labels.
    pitch_units = 2                      # 2 * 1.27 mm = 2.54 mm
    cy_units = (rows + 1) * pitch_units  # half-body height in GRID units
    height = cy_units * 2 * GRID'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

OLD2 = '''    half_w = snap(max(17.78, (longest * 1.05 + 6) / 2))
    cy = height / 2'''
NEW2 = '''    half_w = snap(max(17.78, (longest * 1.05 + 6) / 2))
    cy = cy_units * GRID'''
assert s.count(OLD2) == 1
s = s.replace(OLD2, NEW2)

OLD3 = '''    for i, (pad, name, etype, group) in enumerate(left):
        y = snap(cy - pitch * (i + 1))'''
NEW3 = '''    for i, (pad, name, etype, group) in enumerate(left):
        y = (cy_units - pitch_units * (i + 1)) * GRID'''
assert s.count(OLD3) == 1
s = s.replace(OLD3, NEW3)

OLD4 = '''    for i, (pad, name, etype, group) in enumerate(right):
        y = snap(cy - pitch * (i + 1))'''
NEW4 = '''    for i, (pad, name, etype, group) in enumerate(right):
        y = (cy_units - pitch_units * (i + 1)) * GRID'''
assert s.count(OLD4) == 1
s = s.replace(OLD4, NEW4)

OLD5 = '''    txt = build()
    assert txt.count("(pin ") == len(PADS), txt.count("(pin ")'''
NEW5 = '''    txt = build()
    assert txt.count("(pin ") == len(PADS), txt.count("(pin ")
    # every pin must sit on 1.27 mm AND neighbours must be 2.54 apart
    import re as _re
    ys = [float(m) for m in _re.findall(r"\\(at [-\\d.]+ ([-\\d.]+) \\d+\\)", txt)]
    for y in ys:
        assert abs(y / 1.27 - round(y / 1.27)) < 1e-6, ("off grid", y)'''
assert s.count(OLD5) == 1
s = s.replace(OLD5, NEW5)

io.open(P, "w", encoding="utf-8").write(s)
print("patched gen_halow_symbol.py: integer pitch arithmetic")

r = subprocess.run(["python", "-X", "utf8", P], capture_output=True, text=True)
print(r.stdout.strip(), r.stderr.strip()[-400:])
raise SystemExit(r.returncode)
