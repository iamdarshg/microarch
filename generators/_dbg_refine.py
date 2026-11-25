"""Bisect why refine() dies with no traceback.

A segfault inside pcbnew gives exit 1 and no message, so every stage prints and
flushes before the next one starts: whatever line is missing from the log is the
one that killed the interpreter.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist                                                     # noqa: E402
import autoplace                                                   # noqa: E402
import pack                                                        # noqa: E402
import pcb_build                                                   # noqa: E402
import refine                                                      # noqa: E402

NET = os.path.join(os.environ["TEMP"], "proj.net")


def log(msg):
    print(msg, flush=True)


def main():
    log("1 parse")
    c, n = netlist.parse(NET)
    log("2 footprints %d comps" % len(c))
    fps = {}
    for ref, cc in c.items():
        lib, name = cc["footprint"].split(":", 1)
        p = pcb_build.find_fp(lib, name)
        if p:
            fps[ref] = p
    log("3 fps %d" % len(fps))
    sizes = {r: autoplace.fp_size(*cc["footprint"].split(":", 1))
             for r, cc in c.items()}
    log("4 sizes")
    offs = {r: autoplace.fp_offset(*cc["footprint"].split(":", 1))
            for r, cc in c.items()}
    log("5 offsets")
    placed, _ = pack.build(c, n, sizes, offs)
    log("6 packed %d" % len(placed))
    b = refine.Board(c, n, fps, placed)
    log("7 board %d" % len(b.pos))
    b.build_index()
    log("8 index")
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    out = refine.refine(c, n, fps, placed, iters=iters, seed=1, verbose=True)
    log("9 refined %d" % len(out))


if __name__ == "__main__":
    main()
