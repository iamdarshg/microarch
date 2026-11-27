"""Delete copper that is attached to nothing at either end.

WHY THIS EXISTS. After the region merge and eleven prune passes the board still
reports 199 `track_dangling` violations. Measuring them shows they are not one
class of defect: 137 tracks are free at BOTH ends (isolated copper left behind
when `prune_shorts.py` removed whatever they were joined to), and the rest hang
off a single connection. The both-ends-free ones carry no current anywhere, so
deleting them cannot reduce connectivity - and it removes copper that would
otherwise show up on the fab as floating metal.

This is the safe half of the cleanup. A track with ONE free end is part of a
chain that reaches a pad, so it is left alone; that class is documented in
`reports/routing-status.md` instead.

    python -X utf8 generators/drop_orphan_tracks.py [board] [--dry]
"""

import sys

import pcbnew

MM = 1000000.0


def free_ends(board):
    """Return the tracks whose BOTH endpoints are unattached, plus the tally."""
    ends = {}
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        for q in (t.GetStart(), t.GetEnd()):
            k = (round(q.x / MM, 2), round(q.y / MM, 2), t.GetLayer())
            ends[k] = ends.get(k, 0) + 1
    # A pad counts as an attachment even if no track shares the point, and a via
    # counts for every layer in its span - a via at a track end joins it.
    padpts = set()
    for fp in board.GetFootprints():
        for p in fp.Pads():
            q = p.GetPosition()
            for lid in p.GetLayerSet().Seq():
                padpts.add((round(q.x / MM, 2), round(q.y / MM, 2), lid))
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        q = t.GetPosition()
        for lid in t.GetLayerSet().Seq():
            padpts.add((round(q.x / MM, 2), round(q.y / MM, 2), lid))

    out = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        free = 0
        for q in (t.GetStart(), t.GetEnd()):
            k = (round(q.x / MM, 2), round(q.y / MM, 2), t.GetLayer())
            if ends.get(k, 0) <= 1 and k not in padpts:
                free += 1
        if free == 2:
            out.append(t)
    return out


def main(argv):
    dry = "--dry" in argv
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")
    b = pcbnew.LoadBoard(path)
    doomed = free_ends(b)
    before = sum(1 for _ in b.GetTracks())
    from collections import Counter
    tally = Counter(t.GetNetname() for t in doomed)
    print("%s: %d of %d tracks are free at both ends" % (path, len(doomed), before))
    for n, c in tally.most_common(8):
        print("   %-32s %d" % (n[:32], c))
    if dry or not doomed:
        return 0
    for t in doomed:
        b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(path)
    print("removed %d orphan tracks; %d copper objects remain"
          % (len(doomed), before - len(doomed)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))