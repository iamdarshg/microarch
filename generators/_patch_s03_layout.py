"""One-shot: shift sheet 03's left column down so nothing overlaps.

Kept as a file because this repo's PowerShell rejects heredocs and mangles
inline python containing quotes (see b14). Every replacement is asserted, so a
silent no-op cannot pass and a stale coordinate fails loudly.

Rewritten once: the first version guessed at how the S.text() calls wrap, and
half the anchors did not exist. Coordinates are matched together with the
string that precedes them, so the pattern is unique AND the line break is
whatever the file actually has.
"""
import io
import re

P = "generators/sheet_03_pmic.py"
src = io.open(P, encoding="utf-8").read()

# (anchor_text_that_must_appear, old_coord_pair, new_coord_pair)
MOVES = [
    ("or 22uF (BUCK3/4).", "40.0, 144.0", "40.0, 186.0"),
    ("off the analog side.", "40.0, 148.0", "40.0, 190.0"),
    ('"100k 1%", ', "44.0, 158.0", "44.0, 200.0"),
    ("never the rail.", "40.0, 178.0", "40.0, 220.0"),
    ("LDO rails  (1uF output cap at each pin)", "40.0, 190.0", "40.0, 232.0"),
    ("LDO9 1.8V DVP.", "40.0, 248.0", "40.0, 290.0"),
    ("depend on them at boot.", "40.0, 252.0", "40.0, 294.0"),
    ("Load switches  (no inductor, 2.1A each)", "40.0, 262.0",
     "40.0, 304.0"),
    ("100 mOhm).", "40.0, 292.0", "40.0, 334.0"),
    ("Control, I2C and 32k  (I2C0 address 0x20)", "40.0, 302.0",
     "40.0, 344.0"),
    ("the key shorts it to GND.", "40.0, 338.0", "40.0, 380.0"),
    ("CLK32K to the SoC", "40.0, 342.0", "40.0, 384.0"),
    ("Power sequencing  (OTP-fixed, not a board choice)", "40.0, 352.0",
     "40.0, 392.0"),
    ("tunable on the board.", "40.0, 392.0", "40.0, 430.0"),
    ("VDD_NPU  (not a PMIC rail)", "200.0, 352.0", "240.0, 392.0"),
]

SIMPLE = [
    # LDO cap row origin
    ("        y = 204.0 + (i // 3) * 22.0",
     "        y = 246.0 + (i // 3) * 22.0"),
    # load-switch caps
    ('c = Res(S, "C", cref, "10uF", 50.0 + i * 60.0, 276.0)',
     'c = Res(S, "C", cref, "10uF", 50.0 + i * 60.0, 318.0)'),
    # I2C pull-ups
    ('r = Res(S, "R", "R303", "100k", 44.0, 322.0)',
     'r = Res(S, "R", "R303", "100k", 44.0, 364.0)'),
    ('r = Res(S, "R", "R304", "10k", 60.0, 322.0)',
     'r = Res(S, "R", "R304", "10k", 60.0, 364.0)'),
    ('r = Res(S, "R", "R305", "10k", 76.0, 322.0)',
     'r = Res(S, "R", "R305", "10k", 76.0, 364.0)'),
    ('xt = Res(S, "C", "Y301", "32.768kHz", 210.0, 322.0)',
     'xt = Res(S, "C", "Y301", "32.768kHz", 210.0, 364.0)'),
    # sequencing body lines
    ("S.text(line, 40.0, 360.0 + i * 4.318, size=1.016)",
     "S.text(line, 40.0, 400.0 + i * 4.318, size=1.016)"),
    # NPU note body lines + series 0R
    ("S.text(line, 200.0, 360.0 + i * 4.318, size=1.016)",
     "S.text(line, 240.0, 400.0 + i * 4.318, size=1.016)"),
    ('r = Res(S, "R", "R308", "0R", 262.0, 380.0, rot=90)',
     'r = Res(S, "R", "R308", "0R", 310.0, 418.0, rot=90)'),
]

for anchor, old, new in MOVES:
    i = src.find(anchor)
    assert i >= 0, "anchor missing: " + anchor
    # search FORWARD from the anchor for the coordinate pair; the coordinate
    # may be on the same line or the next one.
    window_end = i + 260
    j = src.find(old, i, window_end)
    assert j >= 0, ("coord %r not within 260 chars after %r" % (old, anchor))
    src = src[:j] + new + src[j + len(old):]

for old, new in SIMPLE:
    assert old in src, "NOT FOUND: " + old[:70]
    src = src.replace(old, new)

io.open(P, "w", encoding="utf-8").write(src)
print("patched OK")