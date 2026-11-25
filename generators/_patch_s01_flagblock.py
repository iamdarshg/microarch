"""Add an ERC power-flag block to sheet 01.

THE LAST FIVE `power_pin_not_driven` ERRORS ARE ALL LEGITIMATE

After retyping the regulator outputs in `fix_power_outputs.py`, ERC still reports
five nets with no `power_out` pin:

    GND                     nothing drives ground; it is the reference
    VCC_DDR   (U201.A1)     RK809 BUCK3 -> L303 -> VCC_DDR
    VCC_1V8   (U501.C6)     RK809 BUCK5 -> L305 -> VCC_1V8
    VBAT      (U701.25)     battery connector -> 10 mOhm shunt -> VBAT
    VDD_FEM   (U701.32)     VCC_3V3 -> R701 0R -> VDD_FEM

Every one is real: a buck's output pin sits on the SWITCH NODE, and the rail is on
the far side of the inductor, so the net genuinely has no power_out pin on it. The
same is true of a battery behind a shunt and a rail behind a 0R link. This is the
exact case KiCad ships `PWR_FLAG` for -- its pin is `power_out` and it declares
"this net is driven" without inventing a component.

WHY A BLOCK ON SHEET 01 RATHER THAN FIVE SCATTERED FLAGS

Each flag is drawn as a labelled stub in one titled block, so a reviewer can see
at a glance that exactly five nets are asserted and why. A flag dropped at each
origin would be more idiomatic but four of the five origins are in the middle of
a dense buck cluster, where an extra glyph makes the switch-node routing harder to
read. The block states the reasoning on the sheet itself.

Placement detail that matters: `PWR_FLAG`'s pin is at (0,0) with angle 90, so the
wire leaves DOWNWARD (KiCad's pin angle points into the body). The flag glyph
therefore sits above its own connection point and the label goes at the far end of
a 2.54 mm stub below it.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "sheet_01_soc.py")

BLOCK = '''
    # ---- ERC power flags --------------------------------------------------
    # Five nets have no `power_out` pin on them and cannot: a buck's output is on
    # the SWITCH node (the rail is across the inductor), a battery sits behind a
    # 10 mOhm shunt, and VDD_FEM is behind a 0 R link. PWR_FLAG is KiCad's
    # shipped answer for exactly that -- a `power_out` pin with nothing else on
    # it. Only these five are asserted, so a net that loses its real driver still
    # fails ERC instead of staying quiet. Reasons, per net, are on the sheet.
    S.section("ERC power flags", 40.0, 236.0, w=120.0)
    _flags = (
        ("GND", "reference - driven by nothing and by definition"),
        ("VCC_DDR", "RK809 BUCK3, rail is across L303"),
        ("VCC_1V8", "RK809 BUCK5, rail is across L305"),
        ("VBAT", "battery behind the 10m R419 shunt"),
        ("VDD_FEM", "VCC_3V3 through R701 0R"),
    )
    for _i, (_net, _why) in enumerate(_flags):
        _fx = snap(46.0 + _i * 23.0)
        _fy = snap(244.0)
        S.pwr_flag(_net, _fx, _fy, rot=90)
        S.wire(_fx, _fy, _fx, snap(_fy + 2.54))
        S.global_label(_net, _fx, snap(_fy + 2.54), rot=90, shape="input",
                       justify="left")
        S.text(_why, snap(_fx - 2.0), snap(_fy + 20.0), size=0.9, italic=True)
'''

ANCHOR = '    sch.assert_no_foreign("01_soc")'


def main():
    s = io.open(PATH, encoding="utf-8").read()
    if "ERC power flags" in s:
        print("already present")
        return 0
    i = s.index(ANCHOR)
    s = s[:i] + BLOCK.lstrip("\n") + s[i:]
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(s)
    print("inserted flag block")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())