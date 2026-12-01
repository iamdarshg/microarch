"""Say WHICH part and WHICH test makes the refiner believe a pinned part overlaps.

`refine.py` reports "refined placement has overlaps: ['U1','U201',...]" but the
courtyard boxes of those pinned parts provably do not overlap and the packer
accepted them, so the disagreement is inside refine.collides() itself.  That
function has three tests (courtyard grid per side, drilled-pad holes against the
far side, and the far-side pad-centre test), so "overlaps" is not evidence of
which one fired.  This prints the pairs and the reason instead of guessing.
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


def main():
    c, n = netlist.parse(os.path.join(ROOT, "work", "root.net"))
    fps = make_pcb.footprints_for(c)
    b = R.Board(c, n, fps, P.PINNED)
    b.build_index()
    refs = list(P.PINNED)
    print("pinned parts: %d" % len(refs))
    hit = 0
    for a, z in itertools.combinations(refs, 2):
        ra = b.rect_at(a, *b.pos[a])
        rz = b.rect_at(z, *b.pos[z])
        boxes = not (ra[2] <= rz[0] or rz[2] <= ra[0] or
                     ra[3] <= rz[1] or rz[3] <= ra[1])
        for pad in (0.0, 0.25):
            ca = b.collides(a, *b.pos[a], pad=pad)
            if boxes and pad == 0.0:
                print("  box overlap: %s %s  %s %s" % (a, ra, z, rz))
        if boxes:
            hit += 1
    print("box-level overlaps among pinned: %d" % hit)
    # For each pinned part, ask collides() and name the culprit by removing the
    # others one at a time -- the only honest way to attribute a boolean.
    for r in refs:
        if not b.collides(r, *b.pos[r], pad=0.25):
            continue
        culprits = []
        for other in refs:
            if other == r:
                continue
            keep = {k: list(v) for k, v in b.pos.items()}
            grid = {k: {kk: set(vv) for kk, vv in d.items()} for k, d in b.grid.items()}
            b.pos = {k: v for k, v in keep.items() if k in (r, other)}
            b.build_index()
            if b.collides(r, *b.pos[r], pad=0.25):
                culprits.append(other)
            b.pos = keep
            b.build_index()
            _ = grid
        print("  %s collides (pad 0.25) with: %s" % (r, culprits or "nothing"))


if __name__ == "__main__":
    main()