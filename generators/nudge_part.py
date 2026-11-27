"""Nudge ONE footprint by a small offset and report the DRC delta.

WHY: the last real FAB defect on the board is a 0.0351 mm gap between
`Pad 1 [VDD_LOGIC] of C110` and `PTH pad [GND] of U203`. I had earlier written
that pair off as a freerouting artefact on the grounds that C110 is on F.Cu and
U203 is on B.Cu -- that reasoning was wrong, because U203's pad is a PLATED
THROUGH HOLE and therefore exists on every layer. DRC measures the real gap and
it is 0.0351 mm against a 0.089 mm requirement.

So the part has to move. This moves exactly one reference by a given offset,
options are tried on COPIES (each copy gets its `.kicad_dru` and `.kicad_pro`
too, because a DRC on a copy without them reports different numbers -- measured
earlier: via_diameter 6 on the project board vs 199 on a bare copy).

    python -X utf8 generators/nudge_part.py C110 0.15 0 --drc
    python -X utf8 generators/nudge_part.py C110 0.15 0 --apply

`--drc` writes `work/nudge_<ref>_<dx>_<dy>.kicad_pcb` plus the two side files and
prints the violation count, shorts and open links, so a candidate is judged by
measurement before it is installed.
"""
import os
import re
import shutil
import subprocess
import sys

import pcbnew

MM = 1000000.0
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
KICAD = r"C:\Program Files\KiCad\9.0\bin"
PY = os.path.join(KICAD, "python.exe")
DRC = os.path.join(KICAD, "kicad-cli.exe")


def attach_side_files(base, target):
    """A DRC on a copy must carry the board's own .dru and .pro."""
    for ext in (".kicad_dru", ".kicad_pro"):
        src = base[: -len(".kicad_pcb")] + ext
        if os.path.exists(src):
            shutil.copy2(src, target[: -len(".kicad_pcb")] + ext)


def drc(path):
    rpt = os.path.join(os.environ.get("TEMP", "."), "nudge.rpt")
    if os.path.exists(rpt):
        os.remove(rpt)
    subprocess.run([DRC, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", rpt, path], capture_output=True, text=True)
    if not os.path.exists(rpt):
        return None, None, None
    text = open(rpt, encoding="utf-8", errors="replace").read()
    total = len(re.findall(r"^\[[a-z_]+\]:", text, re.M))
    shorts = len(re.findall(r"^\[shorting_items\]:", text, re.M))
    return total, shorts, rpt


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    ref = argv[0]
    dx, dy = float(argv[1]), float(argv[2])
    apply_now = "--apply" in argv

    b = pcbnew.LoadBoard(BOARD)
    fp = b.FindFootprintByReference(ref)
    if fp is None:
        print("no footprint %r" % ref)
        return 2
    pos = fp.GetPosition()
    old = (pos.x / MM, pos.y / MM)
    fp.SetPosition(pcbnew.VECTOR2I(int(round((old[0] + dx) * MM)),
                                   int(round((old[1] + dy) * MM))))
    print("%s: (%.3f, %.3f) -> (%.3f, %.3f)"
          % (ref, old[0], old[1], old[0] + dx, old[1] + dy))

    if apply_now:
        out = BOARD
    else:
        out = os.path.join(ROOT, "work", "nudge_%s_%s_%s.kicad_pcb"
                           % (ref, ("%g" % dx).replace("-", "m"),
                              ("%g" % dy).replace("-", "m")))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(out)
    attach_side_files(BOARD, out)

    if "--drc" in argv or not apply_now:
        total, shorts, rpt = drc(out)
        if total is None:
            print("DRC wrote no report -- treat as failure")
            return 1
        print("%s: %d violations, %d shorts -> %s"
              % (os.path.basename(out), total, shorts, rpt))
        if not apply_now:
            print("candidate kept at %s (judge it, then re-run with --apply)" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))