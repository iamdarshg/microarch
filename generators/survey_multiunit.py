"""Survey multi-unit symbols in the stock libraries.

The RK3562 symbol must be one part split into functional units (DDR, power,
eMMC/SDIO, ...) the way Rockchip's own EVB schematics draw it. That means
copying KiCad's multi-unit encoding exactly, so find real examples first.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

LIBS = ["Amplifier_Operational", "74xx", "Interface_USB", "Memory_Flash",
        "MCU_ST_STM32F4", "Regulator_Linear", "Analog_ADC"]

found = []
for lib in LIBS:
    if not os.path.exists(os.path.join(K.KICAD_SYM, lib + ".kicad_sym")):
        continue
    for name, blk in K.lib_blocks(lib).items():
        units = re.findall(r'\(symbol "([^"]+)_(\d+)_(\d+)"', blk)
        us = sorted({int(u) for _, u, _ in units})
        if len(us) >= 3:
            found.append((lib, name, len(us), us))

found.sort(key=lambda t: -t[2])
for f in found[:15]:
    print(f)
print("total:", len(found))

if found:
    lib, name, n, us = found[0]
    print(f"\n=== raw block of {lib}:{name} (first 4500 chars) ===")
    print(K.lib_blocks(lib)[name][:4500])
