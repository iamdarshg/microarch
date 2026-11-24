"""Dump RK3562 balls grouped by the interface I need to wire.

The datasheet names every ball with its full mux list, so the useful view is
"which balls can carry a PDM clock", not "what is ball X called". This prints
one line per candidate so pin assignment can be done against evidence.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bm = json.load(open(os.path.join(ROOT, "research", "rk3562", "ball_map.json"),
                   encoding="utf-8"))

WANT = sys.argv[1:] or ["PDM", "I2S0", "I2S1", "UART0", "UART2", "I2C1",
                        "I2C2", "SDMMC1", "SDMMC0", "PWM3", "ADC", "GPIO3",
                        "SPI0", "REF_CLK", "TSADC", "PWR_CTRL", "VBUSDET"]

for w in WANT:
    hits = [b for b in bm if any(w in t for t in b["mux"])]
    print(f"\n=== {w}  ({len(hits)} balls)")
    for b in hits:
        mux = [t for t in b["mux"] if w in t]
        print(f"  {b['ball']:6s} {b['zone']:5s} {b['cls']:10s} "
              f"{', '.join(mux[:4])}")