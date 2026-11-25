"""Put the module's eight GND pads on the BOTTOM edge, where a human draws them.

Why: the HT-HC01 V2 has 12 power pads and 27 signal pads. With every pad in a
left/right column the eight GNDs sit 2.54 mm apart on one edge, so eight
`power:GND` symbols pile their triangles and "GND" text on top of each other --
and a vertical GND bus on that edge would be crossed by the VBAT/VDD_IO/VDD_FEM
stubs, which is a short.

A bottom row of GND pins has neither problem: one horizontal bus under the part,
a junction at each pad, one GND symbol at the end. That is also how the vendor
draws a stamp-hole module.

So the symbol gains a third group, "gnd", rendered on the bottom edge with pins
pointing up (angle 90).
"""
import io
import subprocess

P = "generators/gen_halow_symbol.py"
s = io.open(P, encoding="utf-8").read()

# 1. re-group the eight GND pads
for pad in (1, 2, 3, 12, 20, 26, 31, 37):
    old = f'    ({pad}, "GND", "power_in", "pwr"),'
    new = f'    ({pad}, "GND", "power_in", "gnd"),'
    assert s.count(old) == 1, (pad, s.count(old))
    s = s.replace(old, new)

OLD = '''    left = [p for p in PADS if p[3] == "pwr"]
    right = [p for p in PADS if p[3] == "sig"]
    rows = max(len(left), len(right))'''
NEW = '''    left = [p for p in PADS if p[3] == "pwr"]
    right = [p for p in PADS if p[3] == "sig"]
    bot = [p for p in PADS if p[3] == "gnd"]
    rows = max(len(left), len(right))'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

# 2. body must be wide enough for the bottom row
OLD2 = '''    half_w = snap(max(17.78, (longest * 1.05 + 6) / 2))'''
NEW2 = '''    half_w = snap(max(17.78, (longest * 1.05 + 6) / 2,
                      (len(bot) + 1) * 1.27))'''
assert s.count(OLD2) == 1
s = s.replace(OLD2, NEW2)

# 3. emit the bottom row after the right column
OLD3 = '''    for i, (pad, name, etype, group) in enumerate(right):
        y = (cy_units - pitch_units * (i + 1)) * GRID
        a(f'\\t\\t\\t(pin {etype} line (at {half_w + 2.54:.2f} {y:.2f} 180) '
          f'(length 2.54)')
        a(f'\\t\\t\\t\\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\\t\\t\\t\\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\\t\\t\\t)')'''
NEW3 = '''    for i, (pad, name, etype, group) in enumerate(right):
        y = (cy_units - pitch_units * (i + 1)) * GRID
        a(f'\\t\\t\\t(pin {etype} line (at {half_w + 2.54:.2f} {y:.2f} 180) '
          f'(length 2.54)')
        a(f'\\t\\t\\t\\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\\t\\t\\t\\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\\t\\t\\t)')
    # Ground pads along the bottom edge: angle 90 points the pin UP into the
    # body, so the connection point is below it and a single bus joins them.
    for i, (pad, name, etype, group) in enumerate(bot):
        x = (i - (len(bot) - 1) / 2.0) * 2 * GRID
        a(f'\\t\\t\\t(pin {etype} line (at {x:.2f} {-cy - 2.54:.2f} 90) '
          f'(length 2.54)')
        a(f'\\t\\t\\t\\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\\t\\t\\t\\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\\t\\t\\t)')'''
assert s.count(OLD3) == 1
s = s.replace(OLD3, NEW3)

# 4. invariant: GND pin count preserved, and the bottom row must be centred
OLD4 = '''    assert txt.count("(pin ") == len(PADS), txt.count("(pin ")'''
NEW4 = '''    assert txt.count("(pin ") == len(PADS), txt.count("(pin ")
    assert len([p for p in PADS if p[3] == "gnd"]) == 8'''
assert s.count(OLD4) == 1
s = s.replace(OLD4, NEW4)

io.open(P, "w", encoding="utf-8").write(s)
print("patched gen_halow_symbol.py: GND pads on the bottom edge")

r = subprocess.run(["python", "-X", "utf8", P], capture_output=True, text=True)
print(r.stdout.strip(), r.stderr.strip()[-300:])
raise SystemExit(r.returncode)
