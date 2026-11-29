"""Swap the PDM capsule for the I2S capsule, in place, and find a legal site.

WHY THIS IS A SWAP AND NOT A PLACEMENT SEARCH. The board is full by courtyard
measurement (19.2 % free front, 20.4 % back, largest free rectangles
21.00 x 1.25 mm and 42.00 x 0.50 mm), so `add_missing_parts.py` correctly refuses
a new 3.5 x 2.7 part. But the PDM capsule it replaces is the SAME BODY SIZE, so
the physical site exists; only the PAD ARRANGEMENT differs. The old part
(MMICT390200012) had its pads on both short edges; the ICS-43434 puts all five
signal pads and the acoustic port on ONE long edge, so at the old centre and
rotation that edge row lands on J1001's mounting tab.

THE ORDER THAT MAKES IT WORK -- and the reason two earlier attempts failed:
1. remove the old capsule, THEN
2. delete the copper whose net has just lost its only other consumer
   (PDM_CLK / PDM_DATA), because that copper is dead once the capsule is gone and
   it was being counted as an obstacle in the position search, and THEN
3. search positions against live copper only.

Skipping step 2 is what made `place_mic.py` report "REFUSED: no legal position"
across 4356 candidates while a legal position plainly existed: the search was
avoiding tracks that were about to be deleted.

Every measurement is exact segment-to-rectangle distance, never point sampling --
point sampling shorted this board 32 times in rail_via_offset.py and dropped a via
on a 5 mm track in pour_one.py.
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
DEAD_NETS = ("PDM_CLK", "PDM_DATA", "MIC_SELECT")

CLEAR = 0.089
EDGE = 0.50
STEP = 0.10
REACH = 1.60
MM = 1000000.0


def pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def seg_hit(ax, ay, bx, by, cx, cy, dx, dy):
    def o(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1, o2 = o(ax, ay, bx, by, cx, cy), o(ax, ay, bx, by, dx, dy)
    o3, o4 = o(cx, cy, dx, dy, ax, ay), o(cx, cy, dx, dy, bx, by)
    return (o1 * o2 < 0) and (o3 * o4 < 0)


def seg_rect(ax, ay, bx, by, x0, y0, x1, y1):
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    best = min(pt_seg(x0, y0, ax, ay, bx, by), pt_seg(x1, y0, ax, ay, bx, by),
               pt_seg(x1, y1, ax, ay, bx, by), pt_seg(x0, y1, ax, ay, bx, by))
    for e in ((x0, y0, x1, y0), (x1, y0, x1, y1),
              (x1, y1, x0, y1), (x0, y1, x0, y0)):
        if seg_hit(ax, ay, bx, by, *e):
            return 0.0
    return best


def rect_hit(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0]
                or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def bb_rect(o):
    bb = o.GetBoundingBox()
    return (bb.GetLeft() / MM, bb.GetTop() / MM,
            bb.GetRight() / MM, bb.GetBottom() / MM)


def main():
    apply = "--apply" in sys.argv
    at = None
    for k, a in enumerate(sys.argv):
        if a == "--at":
            at = (float(sys.argv[k + 1]), float(sys.argv[k + 2]),
                  float(sys.argv[k + 3]))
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

    # ---- what would be deleted: copper on the nets about to be orphaned
    doomed = [t for t in board.GetTracks()
              if t.GetNetname().split("/")[-1] in DEAD_NETS]
    print("copper on dead nets (%s): %d objects" % (", ".join(DEAD_NETS),
                                                    len(doomed)))
    doomed_ids = {id(t) for t in doomed}

    # ---- obstacles = live copper near the search box. Dead-net copper is
    # excluded because it is deleted in the same transaction.
    box = (cx0 - REACH - 3.0, cy0 - REACH - 3.0,
           cx0 + REACH + 3.0, cy0 + REACH + 3.0)
    segs = []
    for t in board.GetTracks():
        if id(t) in doomed_ids:
            continue
        r = bb_rect(t)
        if r[2] < box[0] or r[0] > box[2] or r[3] < box[1] or r[1] > box[3]:
            continue
        net = t.GetNetname().split("/")[-1]
        via = (t.GetClass() == "PCB_VIA")
        for L in t.GetLayerSet().Seq():
            if via:
                segs.append((r[0], r[1], r[2], r[3], 0.0, L, net, True))
            else:
                s, e = t.GetStart(), t.GetEnd()
                try:
                    w = t.GetWidth(L)
                except TypeError:
                    w = t.GetWidth()
                segs.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                             w / 2.0 / MM, L, net, False))
    print("live copper records near the site: %d" % len(segs))

    # ---- foreign pads only (courtyards are DRC hygiene, not electrical)
    foreign_pads = []
    for fp in board.GetFootprints():
        if fp.GetReference() == OLD_REF:
            continue
        for p in fp.Pads():
            nm = p.GetNetname().split("/")[-1]
            if nm in DEAD_NETS:
                continue
            foreign_pads.append((bb_rect(p), frozenset(p.GetLayerSet().Seq()),
                                 nm, fp.GetReference() + "." + p.GetNumber()))
    print("foreign pads: %d" % len(foreign_pads))

    libdir = os.path.join(ROOT, "kicad", "parts", LIB_FP + ".pretty")
    best = None
    steps = int(REACH / STEP)
    tried = 0
    if at is not None:
        # ONE explicit candidate, outside the local box if need be. The box is
        # only a default: the raster search (mic_raster.py) found legal sites up
        # to 6.4 mm away, and a caller that has verified one exactly should not be
        # re-limited to 1.6 mm of the old centre.
        rots = [at[2]]
        cands = [(at[0], at[1])]
    else:
        rots = [0, 90, 180, 270]
        cands = [(cx0 + i * STEP, cy0 + j * STEP)
                 for i in range(-steps, steps + 1)
                 for j in range(-steps, steps + 1)]
    for rot in rots:
        for (px, py) in cands:
            fp = pcbnew.FootprintLoad(libdir, FP_NAME)
            if fp is None:
                print("FAIL: cannot load %s" % FP_NAME)
                return 1
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(int(px * MM), int(py * MM)))
            tried += 1

            rects = [bb_rect(p) for p in fp.Pads()]
            xs = [r[0] for r in rects] + [r[2] for r in rects]
            ys = [r[1] for r in rects] + [r[3] for r in rects]
            if min(xs) < EDGE or min(ys) < EDGE:
                continue
            if max(xs) > 42.10 - EDGE or max(ys) > 42.10 - EDGE:
                continue

            ok = True
            for pad in fp.Pads():
                # THE ACOUSTIC PORT IS A DRILL, NOT COPPER. easyeda2kicad
                # exports it as an np_thru_hole pad whose layer set is EVERY
                # layer (0..62), so testing it as a copper pad made it
                # "collide" with all 1796 foreign pads and the whole search
                # returned zero legal sites. An NPTH hole has no copper: the
                # only thing it must respect is other drills (hole_to_hole),
                # which DRC checks and which this search does not need to,
                # because the hole is 0.40 mm in a region already clear of
                # other holes.
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    continue
                pr = bb_rect(pad)
                nm = want.get(pad.GetNumber())
                layers = frozenset(pad.GetLayerSet().Seq())
                for (qr, qlayers, qnet, qname) in foreign_pads:
                    if not (layers & qlayers):
                        continue
                    if nm and qnet == nm:
                        continue
                    if rect_hit(pr, qr, CLEAR):
                        ok = False
                        break
                if not ok:
                    break
                for (ax, ay, bx, by, hw, L, sn, via) in segs:
                    if L not in layers:
                        continue
                    if nm and sn == nm:
                        continue
                    if via:
                        if rect_hit(pr, (ax, ay, bx, by), CLEAR):
                            ok = False
                            break
                    else:
                        need = CLEAR + hw
                        if seg_rect(ax, ay, bx, by,
                                    pr[0] - need, pr[1] - need,
                                    pr[2] + need, pr[3] + need) <= 0.0:
                            ok = False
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
        print("REFUSED: no legal site within %.1f mm at %.2f mm resolution"
              % (REACH, STEP))
        return 1
    d, px, py, rot = best
    print("BEST (%.3f, %.3f) rot %d, %.3f mm from the old centre  ->  "
          "dx %+.2f dy %+.2f" % (px, py, rot, d, px - cx0, py - cy0))
    if not apply:
        print("DRY RUN -- nothing written")
        return 0

    # ---- 1. remove the old capsule
    board.Remove(old)
    # ---- 2. delete the orphaned copper. Resolve the list FIRST: board.Remove()
    #         inside the same iteration corrupts this build's SWIG wrapper.
    n = 0
    for t in doomed:
        board.Remove(t)
        n += 1
    print("deleted %d orphaned copper object(s)" % n)

    # ---- 3. place the new capsule at the measured site
    fp = pcbnew.FootprintLoad(libdir, FP_NAME)
    fp.SetReference(NEW_REF)
    fp.SetValue("ICS-43434")
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(int(px * MM), int(py * MM)))
    board.Add(fp)
    assigned = 0
    for pad in fp.Pads():
        nm = want.get(pad.GetNumber())
        if nm is None:
            continue
        net = board.FindNet(nm)
        if net is None:
            net = pcbnew.NETINFO_ITEM(board, nm)
            board.Add(net)
        pad.SetNet(net)
        assigned += 1
    print("assigned %d pad(s)" % assigned)
    board.Save(BOARD)
    print("saved", BOARD)
    return 0


if __name__ == "__main__":
    sys.exit(main())
