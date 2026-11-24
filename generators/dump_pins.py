"""Dump pin numbers + names + electrical types for every project symbol.

Needed before writing any IC sheet: the net map has to name real pins, and a
typo in a pin number is silent -- `Part.wire` catches it, but only after the
data has been written. Getting the table up front is cheaper.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs

WANT = sys.argv[1:] or ["RK809-5", "AP6256", "BQ25895", "TPS51200", "CW2015",
                        "KLM8G1GETF", "MAX98357A", "HUSB238", "TS3USB221",
                        "TYPE-C-31-M-12", "MMICT3902", "AFC01-S22FCA",
                        "AFC01-S30FCA", "B2B-PH-SM4-TB", "TS-1187A",
                        "MHF1", "AN1603-868"]

for lib in WANT:
    path = K.LOCAL_LIBS.get(lib)
    if not path:
        print(f"### {lib}: NOT REGISTERED")
        continue
    blocks = K.lib_blocks(lib)
    for sym in blocks:
        blk = K.resolve_extends(lib, sym)
        pins = []
        for m in re.finditer(
            r'\(pin (\w+) \w+\s*\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s*'
            r'\(length ([-\d.]+)\)(.*?)\(number "([^"]+)"',
            blk, re.S):
            etype, _x, _y, ang, _len, mid, num = m.groups()
            nm = re.search(r'\(name "([^"]*)"', mid)
            pins.append((num, nm.group(1) if nm else "~", etype, int(ang)))
        if not pins:
            continue
        print(f"### {lib}:{sym}  ({len(pins)} pins)")
        # one pin per line, grouped by pin type so a reviewer can see the groups
        for order in ("power_in", "input", "output", "bidirectional", "passive",
                      "open_collector", "unspecified", "power_out",
                      "no_connect", "free", "tri_state"):
            group = [p for p in pins if p[2] == order]
            if group:
                print(f"  [{order}]")
                for num, nm, _t, ang in group:
                    print(f"    {num:>4} {nm}   (ang {ang})")
        extra = [p for p in pins
                 if p[2] not in ("power_in", "input", "output",
                                 "bidirectional", "passive", "open_collector",
                                 "unspecified", "power_out", "no_connect",
                                 "free", "tri_state")]
        for num, nm, t, ang in extra:
            print(f"    {num:>4} {nm}   ({t}, ang {ang})")
