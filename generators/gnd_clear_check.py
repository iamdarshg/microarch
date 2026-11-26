"""Measure how much of a routed region's copper actually collides with GND
copper on the real board, BEFORE merging it.

WHY THIS EXISTS. A region is routed with GND stripped (that is the only variant
that completes: gpio 8/8 nets in 18 s), which means the router could not see the
463 GND pads and 498 GND vias. Merging blindly produced 199-201 `shorting_items`
on every attempt, and the only fix so far was prune_shorts.py deleting 400+
segments of otherwise good copper.

This script answers the question that decides the merge strategy: of the region's
N segments and M vias, how many pass within the required clearance of a GND pad or
GND via that already exists on the target board? Segments that do are dropped at
merge time; segments that do not are kept. That preserves far more copper than
pruning afterwards, because the decision is made per segment against real geometry
instead of against whatever DRC noticed first.

Usage:
    python -X utf8 generators/gnd_clear_check.py work/regions/gpio_routed.kicad_pcb
Env: MERGE_TARGET (defaults to the project board)
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
CLEAR = 0.09          # Default class clearance, mm
GND_STUB = 0.09       # extra margin so we do not sit exactly on the limit


def seg_rect_dist(ax, ay, bx, by, halfw, x1, y1, x2, y2):
    """Distance from a track rectangle (a segment thickened by halfw) to a
    rectangle. Conservative: sample-based, because an exact rounded rectangle
    distance is not worth the code here and over-rejecting is safe."""
    # expand the target rect by halfw + clearance and test segment against it
    pad = halfw + CLEAR + GND_STUB
    rx1, ry1, rx2, ry2 = x1 - pad, y1 - pad, x2 + pad, y2 + pad
    # Liang-Barsky clip: if any part of the segment is inside, distance is 0
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - rx1), (dx, rx2 - ax), (-dy, ay - ry1), (dy, ry2 - ay)):
        if abs(p) < 1e-12:
            if q < 0:
                return 1e9          # parallel and outside
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return 1e9
    return 0.0


def main(argv):
    if not argv:
        print("usage: gnd_clear_check.py <region_routed.kicad_pcb>")
        return 2
    target_path = os.environ.get("MERGE_TARGET") or os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    target = pcbnew.LoadBoard(target_path)

    gnd_pads = []
    for fp in target.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() != "GND":
                continue
            bb = p.GetBoundingBox()
            gnd_pads.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                             bb.GetRight() / MM, bb.GetBottom() / MM))
    gnd_vias = []
    for t in target.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T or t.GetNetname() != "GND":
            continue
        p = t.GetPosition()
        ls = list(t.GetLayerSet().Seq())
        r = t.GetWidth(ls[0]) / MM / 2.0
        gnd_vias.append((p.x / MM - r, p.y / MM - r,
                         p.x / MM + r, p.y / MM + r))

    src = pcbnew.LoadBoard(argv[0])
    hit_seg = ok_seg = 0
    hit_via = ok_via = 0
    for t in src.GetTracks():
        name = t.GetNetname()
        if not name or name == "GND":
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            ls = list(t.GetLayerSet().Seq())
            r = t.GetWidth(ls[0]) / MM / 2.0 + CLEAR + GND_STUB
            x, y = p.x / MM, p.y / MM
            bad = any(x1 <= x <= x2 and y1 <= y <= y2
                      for x1, y1, x2, y2 in gnd_pads)
            if not bad:
                bad = any(x1 - r <= x <= x2 + r and y1 - r <= y <= y2 + r
                          for x1, y1, x2, y2 in gnd_vias)
            if bad:
                hit_via += 1
            else:
                ok_via += 1
        else:
            a, b = t.GetStart(), t.GetEnd()
            hw = t.GetWidth() / MM / 2.0
            bad = False
            for x1, y1, x2, y2 in gnd_pads:
                if seg_rect_dist(a.x / MM, a.y / MM, b.x / MM, b.y / MM,
                                 hw, x1, y1, x2, y2) == 0.0:
                    bad = True
                    break
            if not bad:
                for x1, y1, x2, y2 in gnd_vias:
                    if seg_rect_dist(a.x / MM, a.y / MM, b.x / MM, b.y / MM,
                                     hw, x1, y1, x2, y2) == 0.0:
                        bad = True
                        break
            if bad:
                hit_seg += 1
            else:
                ok_seg += 1

    print("%s: %d GND pads, %d GND vias on the target"
          % (os.path.basename(target_path), len(gnd_pads), len(gnd_vias)))
    print("segments: %d clear, %d collide" % (ok_seg, hit_seg))
    print("vias:     %d clear, %d collide" % (ok_via, hit_via))
    tot = ok_seg + hit_seg
    if tot:
        print("keepable fraction: %.1f%%" % (100.0 * ok_seg / tot))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))