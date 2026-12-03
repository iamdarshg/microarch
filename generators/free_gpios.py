"""List SoC GPIO balls that the assembled netlist leaves unused.

The charger's CE pin currently only reaches R405 to GND, so charging is enabled
by a resistor at power-up — before any software can lower ICHG. The datasheet
(line 403) says CE has an internal pull-up, so the fix is to let a GPIO hold CE
low only when software asks for charging. That needs a ball that is genuinely
free, which is what this prints.
"""
import re
import sys

NET = r"work/root.net"
if len(sys.argv) > 1:
    NET = sys.argv[1]

text = open(NET, encoding="utf-8", errors="ignore").read()

# GPIO alias table: ball -> GPIOx_Yn, taken from generators/gpios.py's source of
# truth (research/rk3562/ball_map.json) via the symbol pin names in the netlist.
used = set()
for m in re.finditer(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', text):
    if m.group(1) == "U1":
        used.add(m.group(2))

import json
import os

bm_path = os.path.join("research", "rk3562", "ball_map.json")
bm = json.load(open(bm_path, encoding="utf-8"))

rows = []
for rec in bm:
    ball = rec.get("ball")
    alts = rec.get("mux") or []
    gpio = [a for a in alts if a.startswith("GPIO")]
    if not gpio:
        continue
    free = ball not in used
    rows.append((ball, gpio[0], free, ",".join(alts[:5])))

free_rows = [r for r in rows if r[2]]
print("gpio balls total %d, free %d" % (len(rows), len(free_rows)))
for ball, gpio, free, alts in sorted(free_rows, key=lambda r: r[1]):
    print("  %-5s %-12s %s" % (ball, gpio, alts))