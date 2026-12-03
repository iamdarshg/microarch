"""Flag R405 do-not-populate without changing copper.

This BOM flag does not guarantee CE high. The charger release hold remains.
See reports/charger-release-hold.md before any battery connection.
"""
import re
import sys

PATH = "generators/sheet_04_power.py"
src = open(PATH, encoding="utf-8").read()

OLD = """    # CE pulled low = charging enabled; QON beyond 6 s = full reset.
    r = Res(S, "R", "R405", "10k", 214.0, 246.0)
    r.both("CHG_CE", "GND")"""

NEW = """    # R405 stays DNP on this unreleased BOM. This does not guarantee CE high.
    # TI BQ25895 Table 6-1 requires a defined CE level; the internal pull-up is
    # on QON, not CE. Do not connect a cell or bridge R405. See release hold.
    r = Res(S, "R", "R405", "10k", 214.0, 246.0)
    r.S.set_dnp("R405")
    r.both("CHG_CE", "GND")"""

if src.count(OLD) != 1:
    raise SystemExit("anchor not found exactly once (%d)" % src.count(OLD))
src = src.replace(OLD, NEW)
open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("patched", PATH)