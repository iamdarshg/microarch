"""Stage-05 isolation: place only the DDR part and see which pins merge."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
import nets
import ddr_ballmap
from ic_sheet import Part
from sch_idioms import Sheet

import _dbg_ddr_short as D

D.mk_project()
root_uuid = K.uid("x|root")
sch = K.Sch("small-board", sheet_path="/t.kicad_sch",
            title_block={"title": "t", "rev": "A"}, paper="A2",
            root_uuid=root_uuid)
S = Sheet(sch, "small-board")

p = Part(S, D.DDR, "U201", "MT41K512M16VRP", 260.0, 110.0,
         footprint=D.DDR_FP, description="d")
m = nets.ddr_device_nets(0)
wire = {}
for num in p.pins:
    sig = ddr_ballmap.BALLS[num[0]][int(num[1:])]
    if sig != "NC":
        wire[num] = m[sig]

gnd = [k for k, v in wire.items() if v == "GND"]
vdd = [k for k, v in wire.items() if v == "VCC_DDR"]
rest = {k: v for k, v in wire.items() if v not in ("GND", "VCC_DDR")}
for k, v in rest.items():
    p.label(k, v)

print("vdd pins:", sorted(vdd))
print("gnd pins:", sorted(gnd))
for n in vdd + gnd:
    print(n, "at", p.at(n), "out", p.outward(n))

try:
    print("vdd spine:", p.spine(vdd, "VCC_DDR", dist=6.35))
except AssertionError as exc:
    print("vdd spine FAILED:", exc)
try:
    print("gnd spine:", p.spine(gnd, None, dist=8.89, gnd_at_end="power:GND"))
except AssertionError as exc:
    print("gnd spine FAILED:", exc)
