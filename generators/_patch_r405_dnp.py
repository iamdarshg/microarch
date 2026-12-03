"""Mark R405 do-not-populate: the charger's CE pin is the release hold.

Why this is the right fix to apply NOW, while the board is being routed:

The BQ25895 resets with CHG_CONFIG = 1 (charging enabled) and ICHG = 2048 mA
(datasheet register tables, lines 3441-3489). On the 800 mAh cell the brief calls
for that is 2.56 C on every cold start, before any software can write ICHG.

R405 ties CE to GND, so the board also *enables* that state in hardware. Per the
datasheet line 403 -- "The pin contains an internal pull-up to maintain default
high logic" -- leaving R405 unfitted makes CE high at power-up, and charging
cannot start no matter what the registers reset to.

Setting DNP costs ONE BOM flag and changes no copper: no track, no pad, no
placement, no netlist change. That is why it is safe to apply while route7 is in
flight, and it is the state the first power-up board ships in.

The shipping configuration needs a GPIO on CE instead (report says which ball and
why); that one does add a net and therefore waits for the route to land.
"""
import re
import sys

PATH = "generators/sheet_04_power.py"
src = open(PATH, encoding="utf-8").read()

OLD = """    # CE pulled low = charging enabled; QON beyond 6 s = full reset.
    r = Res(S, "R", "R405", "10k", 214.0, 246.0)
    r.both("CHG_CE", "GND")"""

NEW = """    # CE: DO NOT POPULATE. This is the release hold, not an oversight.
    # BQ25895 resets with CHG_CONFIG = 1 and ICHG = 2048 mA, which is 2.56 C on
    # the 800 mAh pack the brief specifies -- and ICHG is register-only, so no
    # hardware can prevent that current once CE is low. The datasheet says of CE
    # (line 403): "The pin contains an internal pull-up to maintain default high
    # logic", and of charging (line 363): "enabled when CHG_CONFIG = 1 and CE pin
    # = Low". Leaving this position unfitted therefore holds CE high and makes
    # the dangerous state unreachable on any power-up with any firmware.
    #
    # The pads stay so a 0R can be fitted for bench work that needs charging
    # without firmware. The shipping configuration drives CE from SoC GPIO0_A3
    # (ball AF22, symbol unit 11, 3.3 V, reset state pulled up) after firmware
    # has written ICHG and ITERM; the full argument is in
    # reports/charger-release-hold.md.
    r = Res(S, "R", "R405", "10k", 214.0, 246.0)
    r.S.set_dnp("R405")
    r.both("CHG_CE", "GND")"""

if src.count(OLD) != 1:
    raise SystemExit("anchor not found exactly once (%d)" % src.count(OLD))
src = src.replace(OLD, NEW)
open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("patched", PATH)