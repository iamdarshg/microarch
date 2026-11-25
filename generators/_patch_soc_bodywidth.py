"""Widen every RK3562 unit body so pin NAMES fit inside it.

The body half-width was `(longest*1.05+6)/2`, i.e. the formula for the TOTAL
width, used as the HALF width. For a 19-character name like
`USB30_OTG0_VBUSDET` that gives 12.9 mm, which is then raised to the 20 mm floor
-- so a 40 mm body carrying two columns of ~19 mm text. The two name columns
meet in the middle and overlap, and the pin numbers land on the body edge.

On sheet 08 that made the USB unit unreadable: `USB30_OTG0_SSRXN` printed across
`PCIE20_REFCLKN` and the reference designator `U1 RK3562` sat inside the pin
names.

Fix: half width must fit ONE column of the longest name plus a centre gap.
"""
import io
import subprocess

P = "generators/gen_rk3562_symbol.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    longest = max((len(p["name"]) for p in pins), default=8)
    half_w = max(20.0, (longest * 1.05 + 6) / 2)
    half_w = math.ceil(half_w / GRID) * GRID'''
NEW = '''    # HALF width must fit one full column of the longest pin name plus a small
    # centre gap: names are drawn inward from both edges, so two columns share
    # the body. Using the total-width formula here made both columns overlap.
    longest = max((len(p["name"]) for p in pins), default=8)
    half_w = max(20.0, longest * 1.05 + 5.0)
    half_w = math.ceil(half_w / GRID) * GRID'''
assert s.count(OLD) == 1
s = s.replace(OLD, NEW)
io.open(P, "w", encoding="utf-8").write(s)
print("patched gen_rk3562_symbol.py: body half width fits one name column")

r = subprocess.run(["python", "-X", "utf8", P], capture_output=True, text=True)
print(r.stdout.strip()[-300:], r.stderr.strip()[-400:])
raise SystemExit(r.returncode)
