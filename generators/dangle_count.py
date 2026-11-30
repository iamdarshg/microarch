"""True dangling-end census, independent of kicad-cli's 199-per-rule cap.

kicad-cli reports `track_dangling 199` and `via_dangling 199` on this board, but
199 is its marker cap per rule (proven in generators/test_drc_cap.py), so the
real figures are unknown. This measures them directly.

A segment endpoint (or a via) is NOT dangling when it touches:
  - any pad rectangle on a shared layer,
  - any other segment body on a shared layer (exact point-on-segment),
  - another via centre on a shared layer,
  - a SAME-NET filled pour on a shared layer.

That last test is what the first version of this tool got wrong: 31 GND
stitching vias touch no track and no pad, yet each sits inside the GND pour on
F.Cu, B.Cu, In2.Cu and In5.Cu - they join four plane layers and are exactly what
a stitching via is for. Only GetFilledPolysList(layer).Contains(point) can see
filled copper; a bounding-box test is wrong because a pour is a multipolygon.

Usage:  python -X utf8 generators/dangle_count.py <board.kicad_pcb> [<board2> ...]
"""
import sys

import pcbnew

TOL = 2000  # nm, 2 um


def _on_seg(px, py, ax, ay, bx, by, tol=TOL):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return abs(px - ax) < tol and abs(py - ay) < tol
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    if t < 0.0 or t > 1.0:
        return False
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2 < tol * tol


def census(path):
    b = pcbnew.LoadBoard(path)
    segs = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    pads = [(p.GetBoundingBox(), set(p.GetLayerSet().Seq()))
            for fp in b.GetFootprints() for p in fp.Pads()]
    seg_l = [set(t.GetLayerSet().Seq()) for t in segs]
    via_l = [set(t.GetLayerSet().Seq()) for t in vias]
    via_p = [t.GetPosition() for t in vias]
    seg_e = []
    for t in segs:
        s, e = t.GetStart(), t.GetEnd()
        seg_e.append((s.x, s.y, e.x, e.y))
    seg_n = [t.GetNetname() for t in segs]
    via_n = [t.GetNetname() for t in vias]

    pours = []
    for z in b.Zones():
        L = z.GetLayer()
        try:
            pl = z.GetFilledPolysList(L)
        except Exception:
            pl = None
        if pl is None or pl.OutlineCount() == 0:
            continue
        pours.append((z.GetNetname(), L, pl))

    def in_pour(net, L, x, y):
        for nm, pl, poly in pours:
            if nm != net or pl != L:
                continue
            if poly.Contains(pcbnew.VECTOR2I(x, y)):
                return True
        return False

    bad = 0
    for k, t in enumerate(segs):
        hit = False
        for pt in (t.GetStart(), t.GetEnd()):
            ok = False
            for bb, pls in pads:
                if not (seg_l[k] & pls):
                    continue
                if (bb.GetLeft() - TOL <= pt.x <= bb.GetRight() + TOL
                        and bb.GetTop() - TOL <= pt.y <= bb.GetBottom() + TOL):
                    ok = True
                    break
            if not ok:
                for j, (ax, ay, bx, by) in enumerate(seg_e):
                    if j == k or not (seg_l[k] & seg_l[j]):
                        continue
                    if _on_seg(pt.x, pt.y, ax, ay, bx, by):
                        ok = True
                        break
            if not ok:
                for j, q in enumerate(via_p):
                    if not (seg_l[k] & via_l[j]):
                        continue
                    if abs(pt.x - q.x) < TOL and abs(pt.y - q.y) < TOL:
                        ok = True
                        break
            if not ok:
                for L in seg_l[k]:
                    if in_pour(seg_n[k], L, pt.x, pt.y):
                        ok = True
                        break
            if not ok:
                hit = True
                break
        if hit:
            bad += 1

    bad_v = 0
    for k, v in enumerate(vias):
        p = via_p[k]
        ok = False
        for bb, pls in pads:
            if not (via_l[k] & pls):
                continue
            if (bb.GetLeft() - TOL <= p.x <= bb.GetRight() + TOL
                    and bb.GetTop() - TOL <= p.y <= bb.GetBottom() + TOL):
                ok = True
                break
        if not ok:
            for j, (ax, ay, bx, by) in enumerate(seg_e):
                if not (via_l[k] & seg_l[j]):
                    continue
                if _on_seg(p.x, p.y, ax, ay, bx, by):
                    ok = True
                    break
        if not ok:
            for j, q in enumerate(via_p):
                if j == k or not (via_l[k] & via_l[j]):
                    continue
                if abs(p.x - q.x) < TOL and abs(p.y - q.y) < TOL:
                    ok = True
                    break
        if not ok:
            for L in via_l[k]:
                if in_pour(via_n[k], L, p.x, p.y):
                    ok = True
                    break
        if not ok:
            bad_v += 1

    return len(segs), len(vias), bad, bad_v


def main(paths):
    print("%-42s %6s %6s %8s %8s" % ("board", "segs", "vias", "dangSeg", "dangVia"))
    for p in paths:
        s, v, ds, dv = census(p)
        print("%-42s %6d %6d %8d %8d" % (p.split("\\")[-1], s, v, ds, dv))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    main(sys.argv[1:])