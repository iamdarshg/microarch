"""Rename the host VBUS switch from U406 to U1202.

Why a rename and not a BOM-table change: `generators/make_bom.py` keys its
`ICS` identity table on the reference designator, and that table already says
`U1202 -> C140303 TPS2561DRCR`. The `usb-redesign` subagent placed the part as
`U406` because it was working inside sheet 04's local `4xx` block. Two names
for one part is how a BOM silently prices a part that is not on the board --
the exact failure `test_bom_parts.py` exists to catch -- so the sheet moves to
meet the table rather than the other way round.

`U406` does not appear anywhere else (checked), so this is a single-anchor
rename. Asserted before writing, because a silent no-op here would look like
success while leaving the BOM test red.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "sheet_04_power.py")

with io.open(TARGET, encoding="utf-8") as fh:
    src = fh.read()

# U406 appears exactly twice: the Part(...) construction and one comment that
# explains why VBUS_C is the node the dividers see. Both move, because a comment
# naming a reference the BOM does not have sends the next reader looking for a
# part that is not there.
assert src.count("U406") == 2, "U406 appears %d times, expected 2" % src.count("U406")

src = src.replace('Part(S, PWR_SW, "U406", "TPS2561DRCR"',
                  'Part(S, PWR_SW, "U1202", "TPS2561DRCR"')
src = src.replace("# (U406). `VBUS_C`", "# (U1202). `VBUS_C`")

assert "U406" not in src, "U406 still present after replace"
with io.open(TARGET, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(src)
print("renamed U406 -> U1202 in sheet_04_power.py")