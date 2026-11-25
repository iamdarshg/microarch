"""One-shot: sheet 05's docstring claimed the eMMC sits in VCCIO2. It does not.

WRONG (was): "RK3562's eMMC pins sit in VCCIO2 (ball 1F14) ... sheet 01 ties
VCCIO2 to VCC_1V8."

CORRECT, from TRM pin-level spellings mined in `_patch_s01_vccio4.py`:
eMMC data/CLK/STRB are GPIO1_A0..A7 and B0..B2, and the TRM names the domain on
those pins as `VCCIO3GPIO1b5/VCCIO3GPIO1b6` (TRM §17.6.9, SDMMC IOMUX With JTAG)
plus `VCCIO4GPIO1c1..d6` for SDMMC1. VCCIO2 has NO GPIO pin mapped to it at all
in the TRM -- it is the GMAC/GbE bank, which this board does not fit. So the
eMMC's IO rail is **VCCIO3 (ball 1G15)**, and sheet 01 ties VCCIO3 to VCC_1V8.

The consequence of the stale claim would have been a build where the eMMC has
3.3 V IO and the SoC reads `poc_vccio3_vd = 1` -- HS400 dead, quiet fallback to
HS200 at best. Fixing the comment, not just the wiring, because the comment is
what a reviewer reads first.
"""
import io

P = "generators/sheet_05_emmc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''RK3562's eMMC pins sit in VCCIO2 (ball 1F14). HS400 is only legal with VCCQ at
1.8 V, so VCCQ must be VCC_1V8 and the SoC's VCCIO2 must also be 1.8 V. Both are
true here: sheet 01 ties VCCIO2 to VCC_1V8. If VCCQ were 3.3 V the interface
would top out at HS200 and the DS strobe would not be usable at all.'''
NEW = '''RK3562's eMMC pins are GPIO1_A0..A7 / B0..B2, which the TRM attributes to the
**VCCIO3** domain (ball 1G15) -- TRM sec.17.6.9 spells the SDMMC0 data balls
"VCCIO3GPIO1b5/VCCIO3GPIO1b6", and the same bank carries eMMC. VCCIO2 has no
GPIO pin mapped to it at all; it is the GMAC/GbE bank this board does not fit.
HS400 is only legal with VCCQ at 1.8 V, so VCCQ must be VCC_1V8 and the SoC's
VCCIO3 must also be 1.8 V. Both are true here: sheet 01 ties VCCIO3 to VCC_1V8.
If VCCQ were 3.3 V the interface would top out at HS200 and the DS strobe would
not be usable at all.'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

OLD2 = '''    S.text("VCCQ = VCC_1V8 is mandatory for HS400; VCCIO2 on the SoC is the",
           40.0, 282.0, size=1.016, italic=True)
    S.text("same 1.8 V rail, so the interface can train at HS400 rather than "
           "HS200.", 40.0, 286.0, size=1.016, italic=True)'''
NEW2 = '''    S.text("VCCQ = VCC_1V8 is mandatory for HS400; the SoC's IO rail for these",
           40.0, 282.0, size=1.016, italic=True)
    S.text("balls is VCCIO3 (GPIO1_A/B), tied to the same 1.8 V rail, so the",
           40.0, 286.0, size=1.016, italic=True)
    S.text("interface can train at HS400 rather than HS200.",
           40.0, 290.0, size=1.016, italic=True)'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: sheet 05 VCCIO2 -> VCCIO3 (TRM-correct)")