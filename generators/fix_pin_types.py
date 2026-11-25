"""Fix pin electrical types in vendor symbols that easyeda2kicad got wrong.

easyeda2kicad does not read electrical types from the EasyEDA library; it has to
guess, and for some parts it writes every pin as `input`. ERC then reports a
`pin_not_driven` error for each such pin, because an input pin with nothing
driving it is a real error on a real part -- it is only a false positive when
the pin is actually passive (an ESD diode array, a connector) or a power output.

Only types are changed. Pin numbers, names and positions are left exactly as the
vendor library has them, because `check_part_integrity.py` proves those against
the land pattern and this script must not be able to break that proof.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(os.path.dirname(HERE), "kicad", "parts")

# lib file -> {pin number: new type}
FIXES = {
    # USBLC6-2SC6 is a two-channel ESD diode array: pins 1/3/4/6 are the two
    # through-lines, 2 is ground, 5 is VBUS. Nothing in it is a logic input;
    # they are all passive, which is what ST's own SPICE model says and what
    # makes D+/D- bidirectional in the netlist.
    "usblc6.kicad_sym": {"1": "passive", "3": "passive",
                         "4": "passive", "6": "passive"},
}


def fix_pin_type(text, number, new_type):
    """Rewrite the electrical type of one pin, matched by its `(number ...)`.

    Done by locating the `(pin <type> <shape>` that owns that number, walking
    backwards from the number to the nearest `(pin ` at the same nesting depth.
    A regex over the whole file cannot be used: several pins share a type and
    the number block comes after the name block, so the association is by
    position, not by proximity in the text.
    """
    i = text.index('(number "%s"' % number)
    # walk back to the owning `(pin `
    depth = 0
    j = i
    while j > 0:
        j -= 1
        c = text[j]
        if c == ")":
            depth += 1
        elif c == "(":
            if depth == 0:
                if text.startswith("(pin ", j):
                    k = j + len("(pin ")
                    m = re.match(r"(\w+)\s+(\w+)", text[k:k + 30])
                    if not m:
                        raise AssertionError("cannot parse pin type near %d" % j)
                    old = m.group(1)
                    new = text[:k] + new_type + text[k + len(old):]
                    return new, old
                # another construct at depth 0: keep walking
            else:
                depth -= 1
    raise AssertionError("no owning (pin ...) for number %s" % number)


def main():
    changed = 0
    for name, pins in FIXES.items():
        path = os.path.join(PARTS, name)
        if not os.path.exists(path):
            print("%-28s MISSING, skipped" % name)
            continue
        text = io.open(path, encoding="utf-8").read()
        for num, new_type in sorted(pins.items()):
            if 'wrote' and ('(number "%s"' % num) not in text:
                print("%-28s pin %s absent" % (name, num))
                continue
            text, old = fix_pin_type(text, num, new_type)
            print("%-28s pin %-3s %s -> %s" % (name, num, old, new_type))
            changed += 1
        io.open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("\npins retyped: %d" % changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())