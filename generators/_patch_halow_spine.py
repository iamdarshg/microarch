"""Put the module's eight GND pads in ONE CONTIGUOUS RUN and tie them with a spine.

The bottom-edge experiment failed: KiCad 9 ignores `(hide yes)` inside a pin's
NAME effects, so eight vertical "GND" captions and eight pad numbers still print
on the bus, and the symbol looked worse than before.

What actually works is the idiom already proven on the DDR (b19/b21): a
contiguous run of same-net pins on one edge, a perpendicular bus at a fixed
offset, CHAINED segments between taps, a junction at each tap, one symbol at the
end. `Part.spine()` does exactly this and refuses to run when two pins share a
row.

So the left column is reordered: the three real supply pins first, then the
eight grounds together at the bottom. The GND spine then sits at x-6.35 while
the supply stubs are only 2.54 mm long, so nothing crosses the bus.
"""
import io
import subprocess

P = "generators/gen_halow_symbol.py"
s = io.open(P, encoding="utf-8").read()

# 1. GND pads back into the left column
for pad in (1, 2, 3, 12, 20, 26, 31, 37):
    old = f'    ({pad}, "GND", "power_in", "gnd"),'
    new = f'    ({pad}, "GND", "power_in", "pwr"),'
    assert s.count(old) == 1, (pad, s.count(old))
    s = s.replace(old, new)

# 2. explicit left-column ORDER: supplies first, grounds last (contiguous)
OLD = '''    left = [p for p in PADS if p[3] == "pwr"]'''
NEW = '''    # Supplies first, then the eight grounds as one contiguous run, so a single
    # spine can collect them. `spine()` needs the run to be contiguous and to
    # have no two pins on the same row.
    LEFT_ORDER = [19, 25, 32, 1, 2, 3, 12, 20, 26, 31, 37]
    left = [p for p in PADS if p[3] == "pwr"]
    left.sort(key=lambda p: LEFT_ORDER.index(p[0]))'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)

assert s.count('p[3] == "gnd"') == 0
s = s.replace('''    bot = [p for p in PADS if p[3] == "gnd"]
''', "")
s = s.replace(",(len(bot) + 1) * 2 * 1.27", "")

# 3. drop the bottom-edge emitter entirely
i = s.index("    # Ground pads along the bottom edge")
j = s.index("    a('\\t\\t)', i)")
s = s[:i] + s[j:]

s = s.replace('    assert len([p for p in PADS if p[3] == "gnd"]) == 8\n',
              '    assert len([p for p in PADS if p[1] == "GND"]) == 8\n')

io.open(P, "w", encoding="utf-8").write(s)
print("patched gen_halow_symbol.py: supplies first, 8 grounds contiguous")

r = subprocess.run(["python", "-X", "utf8", P], capture_output=True, text=True)
print(r.stdout.strip(), r.stderr.strip()[-400:])
raise SystemExit(r.returncode)
