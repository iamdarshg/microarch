"""Build the board: netlist -> placement -> annealed refinement -> .kicad_pcb.

TWO PLACEMENT STAGES, ON PURPOSE

`pack.build` answers "does this fit and where is each part roughly" using
rectangles and intent. It is fast and deterministic but its objective is only
"legal", not "good": three passes of hand-tuned bias rectangles produced three
different wrong answers, including a 32-bit DDR bus running corner to corner.

`refine.refine` then takes that legal placement and minimises half-perimeter
wire length by simulated annealing. It cannot produce an illegal board -- every
move is rejected if pads would overlap or leave the outline -- so it can only
improve routing while keeping the mechanical intent (a locked set of parts) and
the side assignment of everything that is not a passive.

Pass `--no-refine` to build the packed placement directly, which is what to use
when diagnosing the packer itself.
"""
import io
import os
import sys

sys.path.insert(0, r"D:\CodeProjects\small-board\generators")
import netlist                                                    # noqa: E402
import autoplace                                                  # noqa: E402
import pack                                                       # noqa: E402
import pcb_api                                                    # noqa: E402
import pcb_build                                                  # noqa: E402
from placement import BOARD_SIZE                                  # noqa: E402

NET = os.path.join(os.environ["TEMP"], "proj.net")
OUT = r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"


def footprints_for(comps):
    out = {}
    for ref, cc in comps.items():
        lib, name = cc["footprint"].split(":", 1)
        p = pcb_build.find_fp(lib, name)
        if p:
            out[ref] = p
    return out


def main(argv):
    iters = 0
    seed = 1
    for i, a in enumerate(argv):
        if a == "--iters":
            iters = int(argv[i + 1])
        elif a == "--seed":
            seed = int(argv[i + 1])
        elif a == "--refine" and i + 1 == len(argv):
            iters = iters or 200000
    refine_on = "--no-refine" not in argv
    if refine_on and iters == 0:
        iters = 200000

    c, n = netlist.parse(NET)
    print("netlist: %d comps %d nets" % (len(c), len(n)), flush=True)
    sizes = {ref: autoplace.fp_size(*cc["footprint"].split(":", 1))
             for ref, cc in c.items()}
    offs = {ref: autoplace.fp_offset(*cc["footprint"].split(":", 1))
            for ref, cc in c.items()}
    placed, _pn = pack.build(c, n, sizes, offs)
    print("packed: %d parts" % len(placed), flush=True)

    if refine_on:
        import refine
        placed = refine.refine(c, n, footprints_for(c), placed,
                               iters=iters, seed=seed)
        print("refined: %d parts" % len(placed), flush=True)

    # ---------------------------------------------------------------- tray
    # Park every refused part OUTSIDE the outline, in a single column to the
    # right of the board, so the user can drag it in. 6 mm clear of Edge.Cuts
    # so no part in the tray trips an edge-clearance rule while it waits.
    if getattr(pack, "REFUSED", None):
        import json
        tray_x = BOARD_SIZE[0] + 6.0
        tray_y = 4.0
        for d in pack.REFUSED:
            placed[d["ref"]] = (tray_x + d["w"] / 2.0, tray_y + d["h"] / 2.0,
                                0, d["side"])
            tray_y += max(d["h"], 8.0) + 4.0
        print("tray: %d part(s) parked outside the outline: %s"
              % (len(pack.REFUSED),
                 ", ".join(d["ref"] for d in pack.REFUSED)), flush=True)
        p = os.path.join(os.path.dirname(OUT), "..", "..", "work",
                         "unplaced.json")
        p = os.path.abspath(p)
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        io.open(p, "w", encoding="utf-8").write(
            json.dumps(pack.REFUSED, indent=1))

    got, probs, th = pcb_api.build(c, n, placed, BOARD_SIZE, OUT)
    print("board: placed %d, %.2f mm thick, %d problems" % (got, th, len(probs)),
          flush=True)
    for p in probs[:20]:
        print("  ", p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
