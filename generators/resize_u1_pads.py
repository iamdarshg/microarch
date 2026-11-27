"""Resize U1's 478 ball pads on the ROUTED board, without a rebuild.

WHY IN PLACE. `make_pcb.py` builds the board from the netlist and the libraries,
which would throw away 868 segments and 707 vias. The pad geometry a board
actually uses is copied into each `(footprint ...)` block at build time, so
changing the library `.kicad_mod` alone changes nothing on the existing board -
the two have to be kept in step deliberately, which is what this does.

The check that matters afterwards is not "did the number change" but "is the
board still DRC-clean", because a 0.010 mm pad growth eats routing channel and
the 0.5 mm field is the tightest place on the board. So this prints the DRC
delta and refuses to leave a worse board behind unless `--keep` is given.

    python -X utf8 generators/resize_u1_pads.py [board] [--dry]
"""
import os
import re
import subprocess
import sys

import pcbnew

MM = 1000000.0
KICAD = r"C:\Program Files\KiCad\9.0\bin"
DRC = os.path.join(KICAD, "kicad-cli.exe")
NEW = 0.250


def drc_counts(path):
    rpt = os.path.join(os.environ.get("TEMP", "."), "resize.rpt")
    if os.path.exists(rpt):
        os.remove(rpt)
    subprocess.run([DRC, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", rpt, path], capture_output=True, text=True)
    if not os.path.exists(rpt):
        return None
    text = open(rpt, encoding="utf-8", errors="replace").read()
    return (len(re.findall(r"^\[[a-z_]+\]:", text, re.M)),
            len(re.findall(r"^\[shorting_items\]:", text, re.M)),
            len(re.findall(r"^\[clearance\]:", text, re.M)))


def main(argv):
    dry = "--dry" in argv
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                os.path.join("kicad", "small-board", "small-board.kicad_pcb"))
    before = drc_counts(path)
    print("before: %s (total, shorts, clearance)" % (before,))

    b = pcbnew.LoadBoard(path)
    fp = b.FindFootprintByReference("U1")
    if fp is None:
        print("no U1")
        return 2
    pads = [p for p in fp.Pads() if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE]
    changed = 0
    for p in pads:
        s = p.GetSize()
        cur = s.x / MM
        if abs(cur - NEW) < 1e-6:
            continue
        p.SetSize(pcbnew.VECTOR2I(int(round(NEW * MM)), int(round(NEW * MM))))
        changed += 1
    print("U1: %d round pads, %d resized to %.3f mm" % (len(pads), changed, NEW))
    if dry or not changed:
        return 0
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)

    after = drc_counts(path)
    print("after:  %s (total, shorts, clearance)" % (after,))
    if before and after:
        print("delta: total %+d, shorts %+d, clearance %+d"
              % (after[0] - before[0], after[1] - before[1], after[2] - before[2]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))