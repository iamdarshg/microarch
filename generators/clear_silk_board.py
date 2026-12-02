"""Remove exactly the silkscreen items a DRC report names, on any board file.

`clear_silk_drc.py` hard-codes the production board and refills zones. Both are
wrong for iterating on a saved placement:
  * the owner's board is a different file;
  * refilling from a script that did not load the project re-pours with the
    wrong clearance (measured earlier: 1194 violations, 206 hole_clearance),
    so this pass never touches zones -- it only deletes silk shapes and hides
    reference fields.

Input: <board> <drc.json> <out>. Idempotent: re-running against a fresh report
removes only what that report names.
"""
import json
import sys

import pcbnew

SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
KEEP_TEXT = False    # designators are hidden, not deleted; fab layers keep them


def main(argv):
    if len(argv) != 4:
        print("usage: clear_silk_board.py <board> <drc.json> <out>")
        return 2
    board_path, report, out = argv[1], argv[2], argv[3]
    with open(report, encoding="utf-8") as fh:
        d = json.load(fh)

    blocks = [v for v in d["violations"]
              if v["type"] in ("silk_overlap", "silk_over_copper",
                               "silk_edge_clearance")]
    want_shape, refs = set(), set()
    for b in blocks:
        for it in b["items"]:
            desc, uid = it.get("description", ""), it.get("uuid", "")
            if "Reference field of " in desc:
                refs.add(desc.split("Reference field of ", 1)[1].strip())
            elif "field" in desc or "text" in desc.lower():
                pass                      # value/footprint fields are already hidden
            elif uid:
                want_shape.add(uid)
    print("blocks %d -> %d shape(s), %d reference field(s)"
          % (len(blocks), len(want_shape), len(refs)))

    b = pcbnew.LoadBoard(board_path)
    pairs, hid = [], 0
    for f in b.GetFootprints():
        if f.GetReference() in refs:
            r = f.Reference()
            if r.IsVisible():
                r.SetVisible(False)
                hid += 1
        for it in f.GraphicalItems():
            if it.GetLayer() in SILK and it.m_Uuid.AsString() in want_shape:
                pairs.append((f, it))
    # a silk item can also be board-level, not owned by a footprint
    loose = [it for it in b.GetDrawings()
             if it.GetLayer() in SILK and it.m_Uuid.AsString() in want_shape]

    for (f, it) in pairs:
        f.Remove(it)                      # board.Remove on a footprint graphic is a no-op
    for it in loose:
        b.Remove(it)
    pcbnew.SaveBoard(out, b)
    print("saved %s: removed %d footprint shape(s) + %d board shape(s), hid %d field(s)"
          % (out, len(pairs), len(loose), hid))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))