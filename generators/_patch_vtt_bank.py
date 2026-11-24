"""Add the DDR3L VTT termination bank to sheet 02.

Why this exists at all: `verify_02.py` showed the VTT net with ONE node (only
TPS51200's VO pin), i.e. a regulator driving nothing. Two honest resolutions:

  * delete TPS51200 -- but the brief lists it, and DDR3L CA does ring without
    termination when the fly-by is long;
  * give it the textbook load.

We take the second, as DNP pads: 28 x 40.2 R 1% from each address/command/
control net to VTT, unpopulated by default. Rationale recorded on the sheet and
in docs/decisions.md D4: the RK3562 EVB has no VTT rail at all, so populating
this bank is a bring-up option for an eye-scan run, not a copied reference
block. DNP parts cost nothing in the BOM and take 0402 pads only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import nets  # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "generators", "sheet_02_ddr.py")

# The regex-replaceable anchor: end of the VTT section, before layout targets.
ANCHOR = '''    S.text("board-specific SI decision, see docs/decisions.md D4.",
           40.0, 410.0, size=1.016, italic=True)
'''

BANK = '''    # ------------------------------------------------- VTT termination bank
    # Populated only for SI bring-up: 40.2 R 1% from every CA/CTL net to VTT
    # pulls the fly-by to 0.675 V, killing the undershoot that a bare DDR3L
    # point-to-point bus shows at 1600 MT/s. DNP by default (the EVB has no
    # VTT rail at all) -- see docs/decisions.md D4 for the trade.
    S.section("VTT termination bank  (DNP - fit for eye-scan bring-up)",
              300.0, 330.0)
    _ca = sorted({v for v in nets.ddr_device_nets(0).values()
                  if v.startswith(("DDR3_A", "DDR3_BA", "DDR3_RAS", "DDR3_CAS",
                                   "DDR3_WEN", "DDR3_CLK", "DDR3_CKE",
                                   "DDR3_CS0", "DDR3_ODT0", "DDR3_RESET"))})
    assert len(_ca) == 28, len(_ca)
    for _i, _net in enumerate(_ca):
        _col, _row = divmod(_i, 14)
        _x = 300.0 + _col * 62.0
        _y = 344.0 + _row * 7.62
        _r = Res(S, "R", "R2%02d" % (10 + _i), "40.2R 1pct DNP", _x, _y, rot=90)
        _r.both(_net, "VTT")
    S.text("28 x 40.2 R 1pct to VTT on A0-15, BA0-2, RASN, CASN, WEN, CLK,"
           " CKE, CS0N, ODT0, RESETN.", 300.0, 452.0, size=1.016, italic=True)
    S.text("DNP: fit only if the 1600 MT/s eye-scan shows undershoot. Without"
           " them VTT is loaded by its",
           300.0, 456.0, size=1.016, italic=True)
    S.text("own 30uF bulk and nothing else, which the TPS51200 handles."
           " See docs/decisions.md D4.",
           300.0, 460.0, size=1.016, italic=True)
'''


def main():
    with open(SRC, encoding="utf-8") as fh:
        src = fh.read()
    assert src.count(ANCHOR) == 1, "VTT text anchor not unique"
    if "VTT termination bank" in src:
        print("bank already present, nothing to do")
        return
    src = src.replace(ANCHOR, ANCHOR + "\n" + BANK)
    with open(SRC, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("sheet_02_ddr.py: VTT termination bank added")


if __name__ == "__main__":
    main()