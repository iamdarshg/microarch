"""Trace exactly which parts resolve and which do not, step by step.

Three theories have now been tested and destroyed by measurement:
  1. "passives have no library nickname" -- true, but `find_fp("", item)` globs
     every local .pretty and resolves them, so it was never the cause.
  2. "the empty nickname is the string 'None' and is truthy" -- false, `str()`
     of the empty UTF8 proxy is `''`, which is falsy.
  3. "GetFPID() returns one shared proxy" -- false, `f.GetFPID() is g.GetFPID()`
     is False and fresh calls return the right item name.

What remains is an implementation detail inside `load()`, so this script runs the
same loop with a line-by-line report instead of guessing a fourth theory.
"""

import glob
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_build

BOARD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "work", "floor8.kicad_pcb")


def main():
    b = pcbnew.LoadBoard(BOARD)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    rows = []
    for r, f in fps.items():
        nick = str(f.GetFPID().GetLibNickname())
        item = str(f.GetFPID().GetLibItemName())
        via_find = pcb_build.find_fp(nick, item) if nick else None
        via_local = glob.glob(os.path.join(pcb_build.PARTS, "*.pretty",
                                           item + ".kicad_mod"))
        via_sys = glob.glob(os.path.join(pcb_build.SYS, "*.pretty",
                                         item + ".kicad_mod"))
        rows.append((r, nick, item, bool(via_find), len(via_local), len(via_sys)))
    ok = sum(1 for x in rows if x[3] or x[4] or x[5])
    print("resolved by any route: %d of %d" % (ok, len(rows)))
    bad = [x for x in rows if not (x[3] or x[4] or x[5])]
    print("unresolved: %d" % len(bad))
    for x in bad[:10]:
        print("   %-6s nick=%r item=%r local=%d sys=%d" % (x[0], x[1], x[2],
                                                           x[4], x[5]))
    for x in rows[:3]:
        print("   SAMPLE %-6s nick=%r item=%r find=%s local=%d sys=%d"
              % (x[0], x[1], x[2], x[3], x[4], x[5]))
    return 0


if __name__ == "__main__":
    sys.exit(main())