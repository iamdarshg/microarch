"""Insert a PWR_FLAG on VCCA_0V9_USB into sheet 01.

WHY

`power:GND`, `power:+3V3` and friends have a single `power_in` pin. ERC's
`power_pin_not_driven` rule asks whether some `power_out` pin drives the net, and
on this board the rails arrive from a connector, a PMIC pin or a module -- so for
the nets whose only "source" is a 0R link, nothing does. KiCad ships `PWR_FLAG`
for exactly that: its pin is `power_out`, connected to nothing but the net.

Only VCCA_0V9_USB needs it. Every other analog tap also lands on an RK809 output
pin that is typed `power_out`, so those nets are already driven; adding a flag
there would hide a real fault if that pin ever stopped driving.

WHY THIS IS A PATCH FILE AND NOT A HEREDOC

The previous attempt used `s.replace(old, new)` where `old` matched but `new`
was appended to a *second* anchor string that had the wrong number of dashes.
`str.replace` returns the input unchanged when the pattern is absent and raises
nothing, so the net effect was that my block was deleted and never inserted, and
the script printed "done". Every anchor here is asserted, and the insertion point
is found by index so a miss is an exception.
"""
import io
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "sheet_01_soc.py")

BLOCK = '''    # PWR_FLAG on the one rail sheet 01 originates itself. Every other analog tap
    # also lands on an RK809 output pin typed power_out, so those nets already
    # have a driver; this one is reached only through a 0R link, which ERC does
    # not count. See Sheet.pwr_flag for why this is the shipped idiom and not a
    # way of hiding an undriven net.
    S.pwr_flag("VCCA_0V9_USB", snap(40.0 + 4 * 30.48), snap(50.8))
'''

ANCHOR = "def build(sch):"


def main():
    s = io.open(PATH, encoding="utf-8").read()
    if "pwr_flag(" in s:
        print("already present")
        return 0
    i = s.index(ANCHOR)
    # Insert after the two lines that set up the sheet object, so `S` exists.
    j = s.index("names = soc_pins.load_pin_names(ROOT)", i)
    k = s.index("\n", j) + 1
    s = s[:k] + "\n" + BLOCK + s[k:]
    io.open(PATH, "w", encoding="utf-8", newline="\n").write(s)
    print("inserted pwr_flag at line %d" % (s[:k].count("\n") + 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())