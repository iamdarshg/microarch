"""Retype the power OUTPUTS of the regulator symbols, which easyeda2kicad types
as `unspecified`.

WHY THIS IS THE ROOT FIX AND NOT A SUPPRESSION

ERC's `power_pin_not_driven` asks "is there a `power_out` pin on this net". On
this board every rail comes out of the RK809's bucks and LDOs, the BQ25895's BAT/
SYS/PMID, or the TPS63070/TPS51200 -- and easyeda2kicad does not read electrical
types at all, so it writes `unspecified` for every pin. The result is that ERC
cannot see a single power source on the whole board and reports six rails as
undriven:

    GND, VCC_DDR (U201.A1), VCC_1V8 (U501.C6), VCC_3V3 (U501.E6),
    VBAT (U701.25), VDD_FEM (U701.32)

Declaring those pins `power_out` is a statement of what the part does. It is
strictly better than putting `PWR_FLAG` on each net, because a flag says "trust
me, something drives this" while a typed pin keeps the check live: if the PMIC
symbol ever loses that pin, ERC fails again instead of staying quiet.

Only the OUTPUTS are retyped. Inputs stay as they are, so a genuinely undriven
input still raises. GND is not a part output at all, so it gets a PWR_FLAG in
sheet 01 -- that is the one case where the shipped idiom is the correct answer.

Pin numbers are taken from the fetched symbols (`generators/pins.py`), not from
memory: RK809-5 SW1=12 SW2=9 SW3=25 SW4=65 SW5=53, LDO1=23 LDO2=21 LDO3=20
LDO4=28 LDO5=29 LDO6=31 LDO7=3 LDO8=5 LDO9=6, SWOUT1=55 SWOUT2=58.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(os.path.dirname(HERE), "kicad", "parts")

OUTPUTS = {
    "RK809-5.kicad_sym": {
        # five bucks
        "12": "power_out", "9": "power_out", "25": "power_out",
        "65": "power_out", "53": "power_out",
        # nine LDOs
        "23": "power_out", "21": "power_out", "20": "power_out",
        "28": "power_out", "29": "power_out", "31": "power_out",
        "3": "power_out", "5": "power_out", "6": "power_out",
        # two load switches
        "55": "power_out", "58": "power_out",
    },
    "BQ25895.kicad_sym": {
        # BAT and SYS are each carried on TWO pads that are internally the same
        # copper. Typing all four `power_out` makes ERC report
        # "Pins of type Power output and Power output are connected" for each
        # pair, which is a real warning about two sources on one net even though
        # here they are one pad split in two. Exactly one pad per pair is typed
        # `power_out` and its twin stays `passive`, which is how TI's own symbol
        # does it and keeps the net visibly driven.
        "13": "power_out", "14": "passive",
        "15": "power_out", "16": "passive",
        # PMID has a boost converter behind it for OTG.
        "23": "power_out",
        # REGN is the internal LDO that feeds the TS divider and the pull-ups.
        "22": "power_out",
    },
    "TPS51200.kicad_sym": {"3": "power_out", "6": "power_out"},
    "tps63070.kicad_sym": {"7": "power_out", "3": "power_out"},
}


def fix_pin_type(text, number, new_type):
    """Rewrite the electrical type of the pin that owns `(number "...")`.

    Matched by position, not by regex over the whole file: several pins share a
    type and the `(number ...)` block comes after the `(name ...)` block, so the
    association has to be found by walking back to the enclosing `(pin `.
    """
    needle = '(number "%s"' % number
    if needle not in text:
        return None, None
    i = text.index(needle)
    depth = 0
    j = i
    while j > 0:
        j -= 1
        c = text[j]
        if c == ")":
            depth += 1
        elif c == "(":
            if depth == 0 and text.startswith("(pin ", j):
                k = j + len("(pin ")
                m = re.match(r"(\w+)\s+(\w+)", text[k:k + 30])
                if not m:
                    raise AssertionError("cannot parse pin type near %d" % j)
                old = m.group(1)
                if old == new_type:
                    return text, old
                return text[:k] + new_type + text[k + len(old):], old
            if depth:
                depth -= 1
    return None, None


def main():
    total = 0
    for name, pins in sorted(OUTPUTS.items()):
        path = os.path.join(PARTS, name)
        if not os.path.exists(path):
            print("%-24s MISSING" % name)
            continue
        text = io.open(path, encoding="utf-8").read()
        n = 0
        for num, t in sorted(pins.items(), key=lambda kv: int(kv[0])):
            new, old = fix_pin_type(text, num, t)
            if new is None:
                print("  %-22s pin %-3s NOT FOUND" % (name, num))
                continue
            if new != text:
                text = new
                n += 1
                print("  %-22s pin %-3s %-12s -> %s" % (name, num, old, t))
        io.open(path, "w", encoding="utf-8", newline="\n").write(text)
        print("%-24s %d pin(s) retyped" % (name, n))
        total += n
    print("\ntotal pins retyped: %d" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())