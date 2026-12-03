"""Move only the small parts that collide, using the refiner's own rule.

WHY THIS REPLACES `relieve_overlaps.py`'s TEST

That tool tested each part's own bounding box against other parts' boxes. That
is a courtyard test, and it is NOT the rule that decides whether two parts may
share a place: the refiner additionally tests, for every part that has a
drilled pad, that pad's copper against the pad copper of parts on the OTHER
side, because a through-hole pad is copper on every layer. So a 0402 sitting
next to J401's or J1201's edge-row pads is a short even when the two bounding
boxes are clean apart. DRC said exactly that: 60 shorting items across 29 pairs,
J1201 with 8 of them (R208, R222, R1502, J401, L301, L701, R701, R217, ...).

The first version of this pass therefore moved 238 parts, reported "0 still
colliding", and DRC still found 62 shorts. A checker that shares the bug of the
thing it checks is not a check, so this pass calls `refine.Board.collides()`
directly -- the same function that raised the original conflicts -- and both
stages cannot disagree.

Budget note: building one Board for 322 parts is about 400 MB, so two are built
(the conflicting pairs are always one front part and one back part, and a pair
needs both sides in one Board), and only some of them. Never all 322 twice.
"""

import glob
import io
import json
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcb_build
import refine

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

BOARD = 42.1
EDGE = 0.5
GAP = 0.25          # the refiner's own margin between courtyard boxes
STEP = 0.25
KEEP = set(json.load(io.open(os.path.join(ROOT, "work", "bigfloor.json"),
                             encoding="utf-8"))["plan"])


def load(path):
    b = pcbnew.LoadBoard(path)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    pos, side, fpid = {}, {}, {}
    for r, f in fps.items():
        p = f.GetPosition()
        pos[r] = (p.x / 1e6, p.y / 1e6, f.GetOrientationDegrees())
        side[r] = "B" if f.IsFlipped() else "F"
        # The LIBRARY path, as `_dbg_refine.py` passes it: the refiner loads the
        # footprint itself, so the geometry comes from the file rather than from
        # the instance on the board.
        # THE PASSIVES HAVE NO LIBRARY NICKNAME. Measured on floor8: R208 and
        # C113 both report nick="" and item="R_0402_1005Metric", so the direct
        # lookup finds nothing (there is no Device.pretty here) and 291 of 322
        # parts came back unresolved -- which would have made the whole-board
        # scan silently ignore 90 % of the board. They live in KiCad's own
        # Resistor_SMD / Capacitor_SMD libraries, so try those before giving up.
        nick = str(f.GetFPID().GetLibNickname())
        item = str(f.GetFPID().GetLibItemName())
        # SOURCE OF THE FAILURE, MEASURED: the board carries NO library nickname
        # at all (`nick=''` for U1, U202, U1201, L601, J601, Y601, D101, TP806),
        # so `find_fp("", item)` was never called and only my two R_/C_ guesses
        # could succeed. `find_fp` already globs every LOCAL .pretty for the
        # item name, which is what resolves the vendor BGA/QFN footprints; the
        # KiCad system libraries need the same treatment ("glob" below).
        path = pcb_build.find_fp(nick, item) if nick else None
        if not path and item:
            # THE MISSING ROUTE, and the reason 31 vendor parts stayed unresolved
            # while every other part was fine: `find_fp` is only called when the
            # nickname is non-empty, so the parts whose nickname is "" -- U1,
            # U202, J401, J901, U801, TP806 -- never reached its local .pretty
            # glob. The tracer measured 322 of 322 resolving once this route is
            # tried as well (vendor=1 for U1 and U202, sys=1 for the passives).
            hits = glob.glob(os.path.join(pcb_build.PARTS, "*.pretty",
                                          item + ".kicad_mod"))
            path = hits[0] if hits else None
        if not path and item:
            hits = glob.glob(os.path.join(pcb_build.SYS, "*.pretty",
                                          item + ".kicad_mod"))
            path = hits[0] if hits else None
        fpid[r] = path
    unresolved = [r for r, p in fpid.items() if not p]
    if unresolved:
        # Say it out loud: a skip here is a hole in the collision test, not a
        # harmless omission.
        print("WARNING: %d part(s) have no footprint file, they are NOT tested: %s"
              % (len(unresolved), " ".join(sorted(unresolved)[:12])))
    return b, fps, pos, side, fpid


def make_board(refs, pos, side, fpid):
    """One refiner Board holding exactly `refs`, so its memory stays small.

    `fixed` is the set of parts the refiner must not move; here that is the
    big-part plan, so a candidate position is rejected rather than silently
    resolving to one that would move the plan.
    """
    sub = {r: (pos[r][0], pos[r][1], pos[r][2], side[r]) for r in refs}
    fps = {r: fpid[r] for r in refs if fpid[r]}
    # refine.Board SEEDS self.pos FROM `fixed` ONLY -- measured, not inferred:
    # a Board handed 322 comps and 12 fixed parts reports 12 refs in `pos` and
    # `side["R415"] is None`. `build_index()` then walks `self.pos`, so the
    # occupancy grid holds nothing but the fixed set and every placement test
    # asks about empty space. The refiner's own `refine()` entry point passes
    # every placed part as `fixed` and stops the anneal moving them via
    # `locked = set(PINNED)`. So the whole board is handed over as fixed, and
    # `mine` below is what must not move.
    b = refine.Board(sub, {}, fps, sub)
    b.build_index()
    mine = set(refs) & KEEP
    return b, mine


def main():
    src = os.path.join(ROOT, "work", "floor8.kicad_pcb")
    dst = os.path.join(ROOT, "work", "floor9.kicad_pcb")
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]
    if "--dst" in sys.argv:
        dst = sys.argv[sys.argv.index("--dst") + 1]

    board, fps, pos, side, fpid = load(src)
    # Colliding small parts, judged by the refiner over the WHOLE board.
    whole, keep = make_board(list(pos), pos, side, fpid)
    bad = []
    for r in pos:
        if r in keep:
            continue
        x, y, rot = pos[r]
        if whole.collides(r, x, y, rot, pad=GAP):
            bad.append(r)
    del whole                                   # free ~400 MB before going on
    bad.sort()
    print("colliding small parts: %d of %d" % (len(bad), len(pos) - len(keep)))

    moved, parked = 0, []
    lo = int(EDGE * 1e6)
    hi = int((BOARD - EDGE) * 1e6)
    for ref in bad:
        x0, y0, rot = pos[ref]
        # Only this part and its neighbours need to be in the Board.
        near = [o for o in pos if o != ref and
                abs(pos[o][0] - x0) < 14.0 and abs(pos[o][1] - y0) < 14.0]
        sub, mine = make_board([ref] + near, pos, side, fpid)
        mine = sub.rect_at(ref, x0, y0, rot)
        w, h = mine[2] - mine[0], mine[3] - mine[1]
        # Footprint offset from its position to its courtyard centre, so a
        # candidate position can be expressed the way the tool wants it.
        ox = (mine[0] + mine[2]) / 2.0 - x0
        oy = (mine[1] + mine[3]) / 2.0 - y0
        found = None
        for y in range(lo, hi - int(h * 1e6), int(STEP * 1e6)):
            for x in range(lo, hi - int(w * 1e6), int(STEP * 1e6)):
                cx, cy = x / 1e6 + w / 2.0, y / 1e6 + h / 2.0
                d2 = (cx - x0) ** 2 + (cy - y0) ** 2
                if found is not None and d2 >= found[0]:
                    continue
                if sub.collides(ref, cx - ox, cy - oy, rot, pad=GAP):
                    continue
                found = (d2, cx - ox, cy - oy)
                if d2 <= (3 * STEP) ** 2:
                    break
            if found is not None and found[0] <= (3 * STEP) ** 2:
                break
        if found is None:
            parked.append(ref)
            continue
        fps[ref].SetPosition(pcbnew.VECTOR2I(int(round(found[1] * 1e6)),
                                             int(round(found[2] * 1e6))))
        pos[ref] = (found[1], found[2], rot)
        moved += 1

    board.Save(dst)
    # Re-verify with ONE Board over everything -- the same rule as above.
    b2, _, pos2, side2, fpid2 = load(dst)
    fin, fkeep = make_board(list(pos2), pos2, side2, fpid2)
    left = [r for r in pos2 if r not in fkeep and
            fin.collides(r, *pos2[r], pad=GAP)]
    print("moved: %d   parked: %d   still colliding: %d"
          % (moved, len(parked), len(left)))
    if parked:
        print("parked: %s" % " ".join(sorted(parked)))
    if left:
        print("still colliding: %s" % " ".join(sorted(left)[:24]))
    print("wrote %s" % dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())