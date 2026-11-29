"""Clear silk violations by acting on the items DRC actually names.

WHY THIS IS DIFFERENT: three earlier passes guessed at a category (passives by
prefix, then fits-own-courtyard, then remove all outlines). Each was defensible and
each left the rule at 199, because the guess and the rule disagree about WHICH
items collide. This pass reads `kicad-cli pcb drc --format json`, which names every
offending item by UUID and position, and acts on exactly those:

  * a `Reference field` item  -> hide the field (it stays on F.Fab/B.Fab, which the
    assembly drawing and the centroid/CPL file both use)
  * a silk SHAPE item         -> remove it from its footprint (`footprint.Remove`,
    because `board.Remove` on a footprint graphic is a silent no-op)

Circles are treated like any other shape here -- on this board the pin-1 dots are
placed at body corners and are themselves a large share of the overlaps, so keeping
them unconditionally was the mistake in the previous pass.

Idempotent by construction: it re-reads the DRC report each run, so a second run
with a fresh report removes only what the new report names.
"""
import collections
import json
import sys

import pcbnew

BOARD = r"kicad\small-board\small-board.kicad_pcb"
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    if len(sys.argv) < 2:
        print("usage: clear_silk_drc.py <drc.json> [--apply]")
        return 2
    d = load(sys.argv[1])
    apply_ = "--apply" in sys.argv

    blocks = [v for v in d["violations"] if v["type"] == "silk_overlap"]
    want_shape = set()
    want_text = set()
    for b in blocks:
        for it in b["items"]:
            desc = it.get("description", "")
            u = it.get("uuid", "")
            if not u:
                continue
            if "field" in desc or "text" in desc.lower():
                want_text.add(u)
            else:
                want_shape.add(u)
    print("silk_overlap blocks %d -> shapes %d, fields %d"
          % (len(blocks), len(want_shape), len(want_text)))

    b = pcbnew.LoadBoard(BOARD)

    # text fields: match by footprint reference, since a field UUID is not the
    # footprint's; the description carries "Reference field of U501"
    refs = set()
    for blk in blocks:
        for it in blk["items"]:
            desc = it.get("description", "")
            if "Reference field of " in desc:
                refs.add(desc.split("Reference field of ", 1)[1].strip())

    hide = 0
    if apply_:
        for f in b.GetFootprints():
            if f.GetReference() in refs:
                r = f.Reference()
                if r.IsVisible():
                    r.SetVisible(False)
                    hide += 1
    else:
        hide = len(refs)

    # shapes: collect first, then remove (iterating while removing corrupts SWIG)
    pairs = []
    if apply_:
        for f in b.GetFootprints():
            for it in f.GraphicalItems():
                if it.GetLayer() in SILK and it.m_Uuid.AsString() in want_shape:
                    pairs.append((f, it))
    print("shapes to remove %d, fields to hide %d"
          % (len(pairs) if apply_ else len(want_shape), hide))

    if not apply_:
        print("DRY RUN -- nothing written")
        return 0

    for (f, it) in pairs:
        f.Remove(it)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("saved: removed %d shape(s), hid %d field(s)" % (len(pairs), hide))
    return 0


if __name__ == "__main__":
    sys.exit(main())