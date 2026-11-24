"""List unit 11 / 12 pin names so the SYS+GPIO placement can classify them."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import libs  # noqa: F401
import kicad_sch as K
import nets
import soc_pins

ROOT = os.path.dirname(HERE)
names = soc_pins.load_pin_names(ROOT)
units = K.pin_units("small-board", "RK3562")
for u in (11, 12):
    print("=== unit", u)
    for num in units[u]:
        nm = names[num]
        kind = ("GND" if nets.is_ground(nm)
                else ("RAIL:" + nets.rail_for(nm) if nets.rail_for(nm) else "sig"))
        print("%-6s %-42s %s" % (num, nm, kind))
