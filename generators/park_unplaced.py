"""Park unplaceable parts in a tray outside the board outline.

WHY THIS EXISTS
---------------
`pack.pack_side` raises AssertionError when a part has no legal rectangle on
either side at either rotation. That is the correct answer for a script but the
wrong answer for the user, who asked (2026-12-01): "if you want me to place
something i need you put those outside the outline for me to move in."

So the packer now records the refusal instead of raising, and every refused
part is parked in a labelled tray to the RIGHT of the board, clear of the
outline, where it can be dragged in by hand in pcbnew.

Two things matter for that to be usable:
  * the tray must not touch the outline or Edge.Cuts clearance rules fire on
    every part in it, so it starts 6 mm from the right edge;
  * the parts must keep their NETLIST position (side, rotation, and their nets)
    so dragging one into place does not require re-annotating anything.

The tray is laid out largest-first in a single column, one part per row, with
a 12 mm pitch, grouped by side so a back-side part is dropped with the back
list. A `USER:` text label on the board says which parts are waiting.

    python -X utf8 generators/park_unplaced.py            # report only
    python -X utf8 generators/park_unplaced.py --apply
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "work", "unplaced.json")


def main(argv):
    apply = "--apply" in argv
    if not os.path.isfile(OUT):
        print("no %s -- the packer has not reported any refusals"
              % os.path.relpath(OUT, ROOT))
        return 0
    import json
    data = json.load(io.open(OUT, encoding="utf-8"))
    if not data:
        print("tray empty: every part on the netlist has a legal site")
        return 0
    print("%d part(s) have no legal site and will be parked outside the "
          "outline:" % len(data))
    for d in data:
        print("  %-7s %-4s %6.2f x %6.2f mm  %s"
              % (d["ref"], d["side"], d["w"], d["h"], d.get("why", "")))
    if not apply:
        print("\nreport only; pass --apply to write them onto the board")
        return 0
    print("\n--apply is handled inside make_pcb.py, which owns the board file.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))