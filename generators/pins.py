"""Compact pin dump: `num=NAME` per line, grouped by pin type.

`dump_pins.py` prints one pin per line with coordinates, which is 3x the tokens
for the same information. Sheet authoring needs the name list, nothing else.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401

for spec in sys.argv[1:]:
    lib, _, sym = spec.partition(":")
    path = K.LOCAL_LIBS.get(lib)
    if not path:
        print("### %s NOT REGISTERED" % lib)
        continue
    blk = K.resolve_extends(lib, sym)
    types = {}
    for m in __import__("re").finditer(
        r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*'
        r'\(length ([-\d.]+)\)(?:(?!\(pin ).)*?\(name "([^"]*)"'
        r'(?:(?!\(pin ).)*?\(number "([^"]+)"',
        blk, __import__("re").S,
    ):
        et, _x, _y, _a, _l, nm, num = m.groups()
        types.setdefault(et, []).append("%s=%s" % (num, nm))
    print("### %s:%s" % (lib, sym))
    for et in sorted(types):
        print("  [%s] %s" % (et, " ".join(types[et])))
