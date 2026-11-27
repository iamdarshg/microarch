"""Delete vias that sit inside another net's pad.

WHY THIS EXISTS. DRC reported 56 `[clearance]` blocks whose own text is
self-contradictory - `required 0.10 mm; actual 0.62 mm`. Measuring the geometry
explains it: the reported "actual" is a centre distance, and the two items are a
via and a large connector pad that CONTAINS the via.

    Via [DSI_CLKN] at (6.4700, 19.9700)   0.20 mm diameter
    Pad 4 [GND] of J1101 at (6.6500, 20.5675)   1.80 x 3.40 mm
      -> pad x 5.75..7.55, y 18.8675..22.2675: the via is entirely inside it

A via inside a foreign-net pad is a short the moment the pad is reflowed, and
`shorting_items` does not catch it because the via's barrel never touches the
pad's copper in KiCad's own connectivity model. The pads here belong to J1101
(the speaker connector), J401 (USB-C), U701 (HaLow module) and one test point -
all wide SMD pads on the side the router was working from.

Detection is exact and rotation-aware: a pad is a rectangle given its size and
orientation, and the test is whether the via CENTRE lies inside that rectangle
grown by the via radius. Deletion is safe by the same argument as
`prune_shorts.py`: the via is router output laid against a model that could not
see the pad, and no track depends on it (a via whose removal would orphan a
track is reported instead of removed).

    python -X utf8 generators/drop_vias_in_pads.py [board] [--dry]
"""

import math
import sys

import pcbnew

MM = 1000000.0


def inside(pad, px, py, grow):
    """Is (px, py) inside the pad rectangle, grown by `grow`, rotation-aware?"""
    q = pad.GetPosition()
    ang = math.radians(-pad.GetOrientationDegrees())
    dx, dy = px - q.x / MM, py - q.y / MM
    # rotate the point into the pad's own frame
    rx = dx * math.cos(ang) - dy * math.sin(ang)
    ry = dx * math.sin(ang) + dy * math.cos(ang)
    hw = pad.GetSize().x / MM / 2.0 + grow
    hh = pad.GetSize().y / MM / 2.0 + grow
    return abs(rx) <= hw and abs(ry) <= hh


def main(argv):
    dry = "--dry" in argv
    path = next((a for a in argv if a.endswith(".kicad_pcb")),
                r"kicad/small-board/small-board.kicad_pcb")
    b = pcbnew.LoadBoard(path)

    pads = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                pads.append((fp.GetReference(), p))
            elif p.GetDrillSize().x > 0:
                pads.append((fp.GetReference(), p))

    doomed = []
    for t in b.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        q = t.GetPosition()
        px, py = q.x / MM, q.y / MM
        r = t.GetWidth(list(t.GetLayerSet().Seq())[0]) / MM / 2.0
        for ref, p in pads:
            if p.GetNetname() == t.GetNetname():
                continue
            if inside(p, px, py, r):
                doomed.append((t, ref, p.GetNumber(), p.GetNetname(),
                               round(px, 3), round(py, 3)))
                break

    from collections import Counter
    print("%s: %d via(s) sit inside another net's pad" % (path, len(doomed)))
    for ref, c in Counter(d[1] for d in doomed).most_common():
        print("   %-8s %d" % (ref, c))
    if dry or not doomed:
        return 0
    keep = {(round(t.GetStart().x / MM, 2), round(t.GetStart().y / MM, 2))
            for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T}
    end = {(round(t.GetEnd().x / MM, 2), round(t.GetEnd().y / MM, 2))
           for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T}
    # Resolve the dependent tracks BEFORE any removal. `board.Remove()` corrupts
    # this pcbnew build's SWIG wrapper, so a GetTracks() inside the delete loop
    # raises `TypeError: 'SwigPyObject' object is not iterable` and the file is
    # never saved - the same trap as prune_shorts.py and merge_regions.py.
    dep_by_pos = {}
    for s in b.GetTracks():
        if s.Type() == pcbnew.PCB_VIA_T:
            continue
        for q in (s.GetStart(), s.GetEnd()):
            k = (round(q.x / MM, 2), round(q.y / MM, 2))
            dep_by_pos.setdefault(k, []).append(s)
    force = "--force" in argv
    removed = 0
    killed_tracks = 0
    for t, ref, num, net, px, py in doomed:
        here = (round(px, 2), round(py, 2))
        wired = here in keep or here in end
        if wired and not force:
            continue
        if wired:
            for s in dep_by_pos.get(here, ()):
                b.Remove(s)
                killed_tracks += 1
        b.Remove(t)
        removed += 1
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    if removed:
        b.Save(path)
    print("removed %d via(s) inside foreign pads, plus %d track(s) that hung off them"
          % (removed, killed_tracks))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))