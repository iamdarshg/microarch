"""Print the ACTUAL boxes of a few overlapping pairs, plus what the packer thought.

floor_check.py reads the saved board and reports 328 courtyard overlaps. The
packer's own occupancy map says it reserved every module before placing a
passive, so exactly one of those two is measuring something different. This
prints both numbers for the same part so the disagreement is visible instead of
argued about.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew                                             # noqa: E402
import courtyard as CY                                    # noqa: E402
import netlist                                            # noqa: E402
import autoplace as A                                     # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0
BOARD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "work",
                                                           "floor4.kicad_pcb")

c, n = netlist.parse(os.path.join(ROOT, "work", "root.net"))
b = pcbnew.LoadBoard(BOARD)

want = {"C101", "C104", "C108", "U601", "U501", "J401", "J402", "U1"}
print("%-7s %-34s %-14s %s" % ("ref", "actual courtyard (board mm)",
                               "fp_size", "origin / rot / side"))
for f in b.GetFootprints():
    ref = f.GetReference()
    if ref not in want:
        continue
    r = CY.court(f)
    lib, name = c[ref]["footprint"].split(":", 1)
    sz = A.fp_size(lib, name)
    off = A.fp_offset(lib, name)
    p = f.GetPosition()
    print("%-7s %7.2f..%7.2f %6.2f..%6.2f  %5.2f x %5.2f  origin %6.2f,%6.2f "
          "rot %3d %s off %5.2f,%5.2f"
          % (ref, r[0], r[2], r[1], r[3], sz[0], sz[1],
             p.x / MM, p.y / MM, f.GetOrientation().AsDegrees(),
             "B" if f.IsFlipped() else "F", off[0], off[1]))

print("\nC101 vs U601 on the real board:")
bb = {f.GetReference(): CY.court(f) for f in b.GetFootprints()
      if f.GetReference() in want}
for a, z in (("C101", "U601"), ("C104", "U501"), ("C108", "J402")):
    if a in bb and z in bb:
        print("  %s gap %.3f mm   overlap %s"
              % (a, CY.gap(bb[a], bb[z]), CY.overlaps(bb[a], bb[z])))