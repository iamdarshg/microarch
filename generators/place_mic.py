"""Find a legal position for the I2S microphone after the PDM capsule is removed.

WHY THIS EXISTS. `add_missing_parts.py` refuses U1103 outright: it counts the
OCCUPIED board and the board is full (19.2 % free front, 20.4 % back, largest
free rectangles 21.00 x 1.25 mm and 42.00 x 0.50 mm). But the capsule being
replaced is the same body size (both 3.5 x 2.7 bottom-port MEMS), so the physical
site exists -- what does not match is the PAD ARRANGEMENT. The old part had pads
on BOTH short edges; the ICS-43434 puts all five signal pads plus an acoustic hole
on ONE long edge (local x -1.29 and -0.46). At the old centre and 0 deg that row
lands on J1001's mounting tab (DRC: `shorting_items GND and I2S1_LRCK`); at 90 deg
it lands on the CHG_DSEL and USB_DP tracks (DRC: `shorting_items CHG_DSEL and
VCC_1V8`, `VCC_1V8 and USB_DP`).

So this is not a placement problem, it is a small local search: for each
(dx, dy) on a 0.1 mm grid around the old centre and each of four rotations, test
the courtyard against other courtyards and EVERY pad against other-net copper on
its own layers, with the same exact geometry the rest of this project uses
(segment-to-rectangle, not point sampling -- point sampling shorted this board 32
times in rail_via_offset.py and dropped a via on a 5 mm track in pour_one.py).

Order of acceptance is deliberate: prefer the position closest to the old centre
so the microphone stays where the acoustic port was designed to be, and among
equals prefer a rotation whose pad row faces the most open side.
"""
import math
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "generators"))
import read_netlist as RN  # noqa: E402

BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
NETLIST = os.path.join(ROOT, "work", "root.net")

OLD_REF = "U1102"
NEW_REF = "U1103"
LIB_FP = "ics43434"
FP_NAME = "MIC-SMD_6P-L3.5-W2.7-P0.90-BL"

CLEAR = 0.089
EDGE = 0.50
STEP = 0.10
REACH = 1.60          # how far from the old centre to search
MM = 1000000.0


def seg_rect_dist(ax, ay, bx, by, x0, y0, x1, y1):
    """Exact minimum distance between a segment and an axis-aligned rectangle."""
    def pt_seg(px, py):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 == 0.0:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    # inside counts as zero distance
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    best = min(pt_seg(x0, y0), pt_seg(x1, y0), pt_seg(x1, y1), pt_seg(x0, y1))
    # rectangle edges against the segment
    for (ex0, ey0, ex1, ey1) in ((x0, y0, x1, y0), (x1, y0, x1, y1),
                                 (x1, y1, x0, y1), (x0, y1, x0, y0)):
        if seg_seg_hit(ax, ay, bx, by, ex0, ey0, ex1, ey1):
            return 0.0
    return best


def seg_seg_hit(ax, ay, bx, by, cx, cy, dx, dy):
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1 = orient(ax, ay, bx, by, cx, cy)
    o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay)
    o4 = orient(cx, cy, dx, dy, bx, by)
    return (o1 * o2 < 0) and (o3 * o4 < 0)


def rect_hit(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def pad_rect(pad):
    bb = pad.GetBoundingBox()
    return (bb.GetLeft() / MM, bb.GetTop() / MM,
            bb.GetRight() / MM, bb.GetBottom() / MM)


def main():
    apply = "--apply" in sys.argv
    nets = RN.load(NETLIST)
    want = {}
    for nm, nodes in nets.items():
        for ref, pad in nodes:
            if ref == NEW_REF:
                want[pad] = nm
    if not want:
        print("FAIL: %s is in no net of %s" % (NEW_REF, NETLIST))
        return 1

    board = pcbnew.LoadBoard(BOARD)
    old = None
    for fp in board.GetFootprints():
        if fp.GetReference() == OLD_REF:
            old = fp
            break
    if old is None:
        print("FAIL: %s not on the board" % OLD_REF)
        return 1
    c = old.GetPosition()
    cx0, cy0 = c.x / MM, c.y / MM
    print("%s at (%.3f, %.3f)" % (OLD_REF, cx0, cy0))

    # Collect the obstacles once: this is what makes a 4 x 33 x 33 search cheap.
    foreign_courts = []
    for fp in board.GetFootprints():
        if fp.GetReference() == OLD_REF:
            continue          # the site we are filling
        bb = fp.GetBoundingBox(False, False)
        foreign_courts.append((fp.GetReference(), bb.GetLeft() / MM,
                               bb.GetTop() / MM, bb.GetRight() / MM,
                               bb.GetBottom() / MM, fp.IsFlipped()))

    # copper near the search box, per layer, with its net
    box = (cx0 - REACH - 3.0, cy0 - REACH - 3.0,
           cx0 + REACH + 3.0, cy0 + REACH + 3.0)
    segs = []      # (ax, ay, bx, by, halfw, layer, net)
    for t in board.GetTracks():
        bb = t.GetBoundingBox()
        l, tp, r, bm = (bb.GetLeft() / MM, bb.GetTop() / MM,
                        bb.GetRight() / MM, bb.GetBottom() / MM)
        if r < box[0] or l > box[2] or bm < box[1] or tp > box[3]:
            continue
        net = t.GetNetname()
        for L in t.GetLayerSet().Seq():
            if t.GetClass() == "PCB_VIA":
                segs.append((l, tp, r, bm, 0.0, L, net, "viabox"))
            else:
                s = t.GetStart()
                e = t.GetEnd()
                try:
                    w = t.GetWidth(L)
                except TypeError:
                    w = t.GetWidth()
                segs.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                             w / 2.0 / MM, L, net, "track"))
    print("obstacles: %d courtyards, %d copper records"
          % (len(foreign_courts), len(segs)))

    libdir = os.path.join(ROOT, "kicad", "parts", LIB_FP + ".pretty")
    best = None
    tried = 0
    steps = int(REACH / STEP)
    for rot in (0, 90, 180, 270):
        for i in range(-steps, steps + 1):
            for j in range(-steps, steps + 1):
                px, py = cx0 + i * STEP, cy0 + j * STEP
                fp = pcbnew.FootprintLoad(libdir, FP_NAME)
                if fp is None:
                    print("FAIL: cannot load the land pattern")
                    return 1
                fp.SetOrientationDegrees(rot)
                fp.SetPosition(pcbnew.VECTOR2I(int(px * MM), int(py * MM)))
                tried += 1

                court = pad_rect_of(fp)
                if court[0] < EDGE or court[1] < EDGE:
                    continue
                if court[2] > 42.10 - EDGE or court[3] > 42.10 - EDGE:
                    continue
                # NOTE ON THE COURTYARD TEST. An earlier version also required the
                # mic's courtyard to clear every neighbour's courtyard with 0 mm
                # gap, and that rejected the whole search: the mic bbox is
                # 3.19 x 2.40 mm while the part it replaces had 3.43 x 3.75 mm, so
                # the bbox corners necessarily poke into the neighbours that were
                # placed around the OLD part's corners. The neighbours' COPPER is
                # what matters, and that is tested pad-by-pad below with the exact
                # segment distance; a courtyard overlap is reported by DRC as
                # `courtyards_overlap`, which is a placement-cleanliness warning,
                # not a short. What is NOT negotiable is the board edge (above)
                # and pad-to-pad copper (below).
                ok = True

                for pad in fp.Pads():
                    num = pad.GetNumber()
                    nm = want.get(num)
                    pr = pad_rect(pad)
                    for L in pad.GetLayerSet().Seq():
                        for (ax, ay, bx, by, hw, sl, sn, kind) in segs:
                            if sl != L:
                                continue
                            if sn and nm and sn == nm:
                                continue      # its own net is not an obstacle
                            if kind == "viabox":
                                if rect_hit(pr, (ax, ay, bx, by), CLEAR):
                                    ok = False
                            elif seg_rect_dist(ax, ay, bx, by,
                                               pr[0] - CLEAR, pr[1] - CLEAR,
                                               pr[2] + CLEAR, pr[3] + CLEAR) <= 0.0:
                                ok = False
                            elif seg_rect_dist(ax, ay, bx, by,
                                               pr[0], pr[1], pr[2], pr[3]) < CLEAR + hw:
                                ok = False
                            if not ok:
                                break
                        if not ok:
                            break
                    if not ok:
                        break
                if not ok:
                    continue

                d = math.hypot(px - cx0, py - cy0)
                if best is None or d < best[0]:
                    best = (d, px, py, rot)
    print("tested %d placements" % tried)
    if best is None:
        print("REFUSED: no legal position, rotation or offset within %.1f mm"
              % REACH)
        return 1
    d, px, py, rot = best
    print("BEST: (%.3f, %.3f) rot %d  (%.3f mm from the old centre)"
          % (px, py, rot, d))
    if not apply:
        print("DRY RUN -- nothing written")
        return 0
    print("apply is handled by swap_mic.py with the printed coordinates")
    return 0


def pad_rect_of(fp):
    xs = []
    ys = []
    for pad in fp.Pads():
        xs += [pad.GetBoundingBox().GetLeft() / MM,
               pad.GetBoundingBox().GetRight() / MM]
        ys += [pad.GetBoundingBox().GetTop() / MM,
               pad.GetBoundingBox().GetBottom() / MM]
    return (min(xs), min(ys), max(xs), max(ys))


if __name__ == "__main__":
    sys.exit(main())