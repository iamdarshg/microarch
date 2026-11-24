"""One-shot: move sheet 03's sequencing log and VDD_NPU note into the free
middle column, because stacking them under the I2C block pushed text past the
A2 bottom edge (y > 420).

Free space measured from the render: LDO bank occupies x 44..200, the control
block x 40..230, the PMIC's left pin-label band starts at x ~360. So x 250..350
is clear from y 230 down, which is where these two text blocks now live.
"""
import io

P = "generators/sheet_03_pmic.py"
src = io.open(P, encoding="utf-8").read()

MOVES = [
    ('S.section("Power sequencing  (OTP-fixed, not a board choice)", 40.0, 392.0)',
     'S.section("Power sequencing  (OTP-fixed, not a board choice)", 250.0, 232.0)'),
    ("S.text(line, 40.0, 400.0 + i * 4.318, size=1.016)",
     "S.text(line, 250.0, 240.0 + i * 4.318, size=1.016)"),
    ('" tunable on the board.", 40.0, 430.0, size=1.016, italic=True)',
     '" tunable on the board.", 250.0, 270.0, size=1.016, italic=True)'),
    ('S.section("VDD_NPU  (not a PMIC rail)", 240.0, 392.0)',
     'S.section("VDD_NPU  (not a PMIC rail)", 250.0, 286.0)'),
    ("S.text(line, 240.0, 400.0 + i * 4.318, size=1.016)",
     "S.text(line, 250.0, 294.0 + i * 4.318, size=1.016)"),
    ('r = Res(S, "R", "R308", "0R", 310.0, 418.0, rot=90)',
     'r = Res(S, "R", "R308", "0R", 340.0, 300.0, rot=90)'),
]

for a, b in MOVES:
    assert a in src, "NOT FOUND: " + a[:70]
    src = src.replace(a, b)

io.open(P, "w", encoding="utf-8").write(src)
print("patched OK")