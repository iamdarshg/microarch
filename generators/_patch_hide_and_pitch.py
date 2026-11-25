"""Restore the library hide flag for properties that were NOT overridden.

`_patch_fieldat.py` changed `hide_ref or ahide` to plain `hide_ref` so an
explicit override could un-hide a field. That was too broad: it also un-hid
every property the LIBRARY hides, so `power:GND`'s Reference (`#PWR001`,
`#PWR002`, ...) started printing across the sheet and landed on top of pin
names -- visible on every GND symbol on sheet 07.

The rule that was actually wanted: an override decides BOTH position and
visibility for that one property; every other property keeps the library's
answer.

Also centres a short column of pins inside a tall body (the HaLow module has 12
power pads on the left and 27 signal pads on the right, so top-aligning the
left column left a mostly-empty rectangle).
"""
import io
import subprocess

K = "generators/kicad_sch.py"
s = io.open(K, encoding="utf-8").read()

OLD = '''            prop("Reference", ref, ax, ay, hide_ref,
                 justify_for("Reference", ax, ay), arot),
            prop("Value", value, bx, by, hide_value,
                 justify_for("Value", bx, by), brot),'''
NEW = '''            prop("Reference", ref, ax, ay,
                 hide_ref or ("Reference" not in field_pos and ahide),
                 justify_for("Reference", ax, ay), arot),
            prop("Value", value, bx, by,
                 hide_value or ("Value" not in field_pos and bhide),
                 justify_for("Value", bx, by), brot),'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)
io.open(K, "w", encoding="utf-8").write(s)
print("patched kicad_sch.py: library hide flag survives unless that field is overridden")

H = "generators/gen_halow_symbol.py"
h = io.open(H, encoding="utf-8").read()

OLD2 = '''    for i, (pad, name, etype, group) in enumerate(left):
        y = (cy_units - pitch_units * (i + 1)) * GRID'''
NEW2 = '''    # Centre the short column: 12 power pads against 27 signal pads would
    # otherwise crowd the top of a tall body and leave the rest empty.
    left_off = (len(right) - len(left)) // 2
    for i, (pad, name, etype, group) in enumerate(left):
        y = (cy_units - pitch_units * (i + left_off + 1)) * GRID'''
assert h.count(OLD2) == 1
h = h.replace(OLD2, NEW2)
io.open(H, "w", encoding="utf-8").write(h)
print("patched gen_halow_symbol.py: left pin column centred")

r = subprocess.run(["python", "-X", "utf8", H], capture_output=True, text=True)
print(r.stdout.strip(), r.stderr.strip()[-300:])
raise SystemExit(r.returncode)
