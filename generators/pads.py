"""Print a footprint's pad numbers/types, and why a symbol/footprint pair fails.

Used to settle two questions at once:
  * TPS63070RNMR shows 13 pins / 13 pads -- is this really a 13-pad land
    pattern, or did easyeda2kicad drop two pads off a VQFN-15?
  * HT-HC01-V2 (my hand-generated footprint) shows pads=0, which is either an
    unresolvable Footprint property or a pad-naming mismatch.
"""
import glob
import io
import os
import re
import sys

PAD = re.compile(r'\(pad "?([^"\s()]+)"?\s+(\w+)\s+(\w+)')


def pads(path):
    s = io.open(path, encoding="utf-8").read()
    return [m.groups() for m in PAD.finditer(s)]


for pat in sys.argv[1:]:
    print("==", pat)
    for f in glob.glob(pat):
        ps = pads(f)
        nums = [p[0] for p in ps]
        print("  ", os.path.basename(f), "pads=%d" % len(ps))
        print("     nums:", " ".join(nums))
        th = sorted({p[1] for p in ps})
        print("     types:", th)
