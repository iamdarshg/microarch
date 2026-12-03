"""Find the BQ25895 charge-current and termination settings in the datasheet text.

Purpose: the release hold on this board is a charger defect, not a layout defect.
Before deciding whether the board can be made safe by BOM change alone (no layout
change), the exact register semantics have to be read from the source rather than
recalled.
"""
import re

path = r"research/power/TI_BQ25895_datasheet.txt"
lines = open(path, encoding="utf-8", errors="ignore").read().split("\n")

needles = ("ICHG", "ITERM", "REG04", "REG05", "Fast Charge", "Termination",
           "CE ", "charge enable", "BATFET_DIS", "REG03")
for i, l in enumerate(lines):
    s = l.strip()
    if not s:
        continue
    if any(n in s for n in needles):
        print("%5d  %s" % (i + 1, s[:170]))