"""Turn a floorplan expressed as COURTYARD BOXES into the PINNED block.

VALIDATED WITH THE REFINER'S OWN TEST, WHICH IS THE GATE THAT ACTUALLY FIRES.

pack._clear() only compares same-side rectangles with a gap, while
refine.collides() ALSO tests drilled pads against the far side.  Measured with
generators/why_overlap.py, three pins were real conflicts that pack._clear()
waved through:

    U201 <-> U202   front, 0.20 mm apart when the refiner demands 0.25
    U1   <-> U701   U701 is on the BACK but its castellations are drilled, so
                    they are copper on the front under the SoC
    J901 <-> U501   J901's FPC mounting lugs are drilled, under the eMMC

ONE BOARD, NOT ONE PER CANDIDATE.  The previous version built a Board inside a
per-part, per-culprit loop; that exhausted the 1.2 GB process budget and the
process died with a bare exit code 1 and no traceback (which in this project
means KILLED, not raised).  Board construction loads every footprint, so it
happens exactly once here and conflicts are attributed by index surgery on a
single board.

COORDINATE SPACE: COURTYARD CENTRE, NOT FOOTPRINT ORIGIN (pack.py:365).

USAGE
    python generators/solve_floorplan.py
"""
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netlist                                             # noqa: E402
import make_pcb                                            # noqa: E402
import placement as P                                      # noqa: E402
import refine as R                                         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAD = 0.25          # the tolerance refine() itself uses

# (ref, rot, side, (x0, y0, x1, y1))  -- the box the part should occupy
PLAN = [
    # ---- front: compute cluster, DDR straddling the SoC on the top edge ----
    ("U201", 90, "F", (6.78, 1.15, 20.83, 9.20)),
    ("U202", 90, "F", (21.29, 1.15, 35.34, 9.20)),
    ("U1", 0, "F", (14.08, 10.33, 28.03, 24.28)),
    ("J401", 0, "F", (16.55, 33.78, 25.55, 41.18)),
    ("J901", 90, "F", (0.17, 11.30, 6.63, 30.75)),
    ("J1001", 90, "F", (35.03, 13.05, 41.57, 28.50)),
    # ---- back ----
    ("U601", 0, "B", (1.00, 1.00, 13.05, 13.05)),
    ("U701", 180, "B", (21.60, 26.70, 40.65, 41.25)),
    ("U501", 180, "B", (13.80, 20.00, 25.35, 33.05)),
    ("U301", 0, "B", (1.00, 34.60, 8.05, 41.65)),
]


def main():
    c, n = netlist.parse(os.path.join(ROOT, "work", "root.net"))
    fps = make_pcb.footprints_for(c)

    trial = {}
    for ref, rot, side, box in PLAN:
        trial[ref] = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0, rot, side)

    # VALIDATE IN THE SPACE THE REFINER ACTUALLY USES: footprint ORIGINS.
    # pack.build() stores a centre-space position, then subtracts each part's
    # centre-minus-origin offset on the way out (pack.py:365), so by the time
    # refine() sees a part its number is an ORIGIN. Validating the centres
    # directly therefore checked a box shifted by that offset -- 1.415 mm for
    # J401 -- and passed a plan the refiner then rejected.
    import autoplace
    offs = {r: autoplace.fp_offset(*c[r]["footprint"].split(":", 1))
            for r in trial}
    origin = {r: (trial[r][0] - offs[r][0], trial[r][1] - offs[r][1],
                  trial[r][2], trial[r][3]) for r in trial}

    b = R.Board(c, n, fps, origin)
    b.build_index()

    bad = 0
    for ref, (cx, cy, rot, side) in origin.items():
        r = b.rect_at(ref, cx, cy, rot)
        if not b.inside(ref, cx, cy, rot):
            print("!! %s: box %.2f..%.2f %.2f..%.2f does not fit the board"
                  % (ref, r[0], r[2], r[1], r[3]))
            bad += 1
    # Attribute every conflict by hiding all but the pair on the SAME Board.
    for a, z in itertools.combinations(trial, 2):
        full = dict(b.pos)
        b.pos = {a: full[a], z: full[z]}
        b.build_index()
        if b.collides(a, *b.pos[a], pad=PAD):
            ra, rz = b.rect_at(a, *b.pos[a]), b.rect_at(z, *b.pos[z])
            dx = max(0.0, max(ra[0] - rz[2], rz[0] - ra[2]))
            dy = max(0.0, max(ra[1] - rz[3], rz[1] - ra[3]))
            print("!! %s <-> %s collide (%s/%s) boxes %.2f..%.2f %.2f..%.2f "
                  "vs %.2f..%.2f %.2f..%.2f  gap %.3f"
                  % (a, z, trial[a][3], trial[z][3],
                     ra[0], ra[2], ra[1], ra[3],
                     rz[0], rz[2], rz[1], rz[3], (dx * dx + dy * dy) ** 0.5))
            bad += 1
        b.pos = full
        b.build_index()

    if bad:
        print("\n%d conflict(s) at pad=%.2f; fix the PLAN boxes above."
              % (bad, PAD))
        return 1
    print("PINNED = {")
    for ref in trial:
        cx, cy, rot, sd = trial[ref]
        print('    "%s": (%6.2f, %6.2f, %3d, "%s"),' % (ref, cx, cy, rot, sd))
    print("}")
    return 0


if __name__ == "__main__":
    sys.exit(main())