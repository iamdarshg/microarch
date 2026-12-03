"""Put SoC GPIO0_A3 (ball AF22) on the charger's CE pin.

This is the shipping half of the release hold. Marking R405 DNP (commit 715dcc1)
makes the dangerous 2048 mA reset state unreachable, but it also means nothing can
ever start a charge. The product needs charging, so CE has to be driven by
software rather than tied to GND.

Why AF22 / GPIO0_A3:
  - it is drawn in symbol unit 11, the system unit sheet 01 already places, so
    the pad is on the board today and no land pattern changes;
  - it is in GPIO0 = PMUIO0 = 3.3 V, the same domain as the charger's logic;
  - its suffix is _u (reset pulled UP), so at power-up CE is high = charging off,
    and firmware drives it low only after writing ICHG and ITERM. That ordering
    is what the datasheet requires, because CE low is what starts the charge.

The board-level consequence is one added net: CHG_CE reaches U1.AF22 as well as
U402.9 and R405.1. Nothing moves; one track has to be routed.
"""
import re
import sys

PATH = "generators/sheet_01_soc.py"
src = open(PATH, encoding="utf-8").read()

OLD_NC = '''    SYS_NC = (
        "AF15", "AF23", "AF22", "1R13", "AE24",'''
NEW_NC = '''    SYS_NC = (
        # AF22 is NOT here: it drives the charger's CE pin so that charging
        # cannot start before firmware has written ICHG/ITERM. See SYS_OVR.
        "AF15", "AF23", "1R13", "AE24",'''

OLD_OVR = '''        "AE17": "I2C1_SCL", "AF18": "I2C1_SDA",
    }'''
NEW_OVR = '''        "AE17": "I2C1_SCL", "AF18": "I2C1_SDA",
        # Charger enable. The BQ25895 resets with CHG_CONFIG = 1 and
        # ICHG = 2048 mA (2.56 C on the 800 mAh pack), and ICHG is register-only,
        # so nothing in hardware can stop that current once CE is low. This ball
        # is _u (reset pulled up), so CE starts high = charging off, and firmware
        # drives it low after setting ICHG/ITERM. Do not change to a _d ball.
        "AF22": "CHG_CE",
    }'''

for old, new, label in ((OLD_NC, NEW_NC, "SYS_NC"), (OLD_OVR, NEW_OVR, "SYS_OVR")):
    if src.count(old) != 1:
        raise SystemExit("%s anchor found %d times, expected 1"
                         % (label, src.count(old)))
    src = src.replace(old, new)

# The assertion list must include the new net or a silent None would pass.
OLD_ASSERT = '''              "AE17", "AF18"):'''
NEW_ASSERT = '''              "AE17", "AF18", "AF22"):'''
if src.count(OLD_ASSERT) != 1:
    raise SystemExit("assert anchor found %d times" % src.count(OLD_ASSERT))
src = src.replace(OLD_ASSERT, NEW_ASSERT)

open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("patched", PATH)