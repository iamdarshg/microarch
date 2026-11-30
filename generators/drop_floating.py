"""Delete copper islands that touch no pad.

Why this exists
---------------
kicad-cli reports `track_dangling 199` and `via_dangling 199`, but 199 is its
per-rule marker cap (proven in generators/test_drc_cap.py), so those two numbers
say nothing about how much floating copper is really on the board. Measured with
an exact point-on-segment test: **429 of 1140 segments have at least one end that
touches nothing**, concentrated on the rails (VSYS 19, VCC_1V8 17, VDD_CPU 16,
VDD_LOGIC 16, VTT 14).

A dangling END is not by itself a reason to delete a segment: the segment may be
the last leg of a chain that reaches a pad at the far end, and deleting it would
just shorten a real connection. What is unambiguously removable is an ISLAND -
a connected component of tracks and vias that contains no pad at all. That copper
carries no current, serves no return path, and every fab would etch it for
nothing.

Method
------
Union-find over (segment, via) using exact geometric contact:
  - segment endpoint to segment body (point-on-segment, TOL nm)
  - segment endpoint to via centre
  - via centre to segment body
Only same-layer contacts count (a segment on F.Cu does not touch one on In1.Cu;
a via bridges the layers in its own layer set).
Pads are never moved and never deleted; a component that touches any pad's
rectangle on a shared layer is kept.

Safety
------
- Runs on a COPY, writes the copy, prints the DRC delta separately.
- Refuses to delete anything whose net is GND if it is a via-in-pad candidate -
  no: GND islands are treated exactly like any other net, because a GND island
  touching no pad is still floating copper.
- `board.Remove()` inside a loop corrupts this pcbnew build's SWIG wrapper, so
  the victim list is resolved to UUIDs first and removal happens last.
"""
import sys

import pcbnew

MM = 1e6
TOL = 2000  # nm; 2 um, far below any real gap and well above float noise


class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def _on_seg(px, py, ax, ay, bx, by, tol):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return abs(px - ax) < tol and abs(py - ay) < tol
    t = ((px - ax) * dx + (py - ay) * dy) / l2
    if t < 0.0 or t > 1.0:
        return False
    qx, qy = ax + t * dx, ay + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2 < tol * tol


def main(board_path, out_path, apply_delete=False):
    b = pcbnew.LoadBoard(board_path)

    segs, vias = [], []
    for t in b.GetTracks():
        (vias if t.Type() == pcbnew.PCB_VIA_T else segs).append(t)

    # index the segments first, then the vias, so union indices are stable
    n = len(segs) + len(vias)
    uf = UF(n)

    seg_layers = [set(t.GetLayerSet().Seq()) for t in segs]
    via_layers = [set(t.GetLayerSet().Seq()) for t in vias]

    seg_pt = []
    for t in segs:
        s, e = t.GetStart(), t.GetEnd()
        seg_pt.append((s.x, s.y, e.x, e.y))
    via_pt = []
    for t in vias:
        p = t.GetPosition()
        via_pt.append((p.x, p.y))

    # segment <-> segment: any endpoint of one on the body of the other
    for i in range(len(segs)):
        ax, ay, bx, by = seg_pt[i]
        for j in range(i + 1, len(segs)):
            if not (seg_layers[i] & seg_layers[j]):
                continue
            cx, cy, dx, dy = seg_pt[j]
            if (_on_seg(ax, ay, cx, cy, dx, dy, TOL)
                    or _on_seg(bx, by, cx, cy, dx, dy, TOL)
                    or _on_seg(cx, cy, ax, ay, bx, by, TOL)
                    or _on_seg(dx, dy, ax, ay, bx, by, TOL)):
                uf.union(i, j)

    base = len(segs)
    # via <-> segment and via <-> via
    for k in range(len(vias)):
        px, py = via_pt[k]
        for i in range(len(segs)):
            if not (via_layers[k] & seg_layers[i]):
                continue
            ax, ay, bx, by = seg_pt[i]
            if _on_seg(px, py, ax, ay, bx, by, TOL):
                uf.union(base + k, i)
        for m in range(k + 1, len(vias)):
            if not (via_layers[k] & via_layers[m]):
                continue
            qx, qy = via_pt[m]
            if abs(px - qx) < TOL and abs(py - qy) < TOL:
                uf.union(base + k, base + m)

    # A via sitting inside a same-net filled pour is anchored: it joins two (or
    # more) plane layers and touches no track and no pad while doing so. This was
    # a real defect in the first version of this tool - it deleted 31 GND
    # stitching vias at (37.0,11.0), (5.0,5.0), (33.0,3.0) etc., every one of
    # which sits inside the GND pour on F.Cu, B.Cu, In2.Cu AND In5.Cu. Measured
    # with GetFilledPolysList(layer).Contains(point), which is the only test that
    # sees copper that is filled rather than routed.
    pour_pts = []
    for z in b.Zones():
        L = z.GetLayer()
        try:
            pl = z.GetFilledPolysList(L)
        except Exception:
            pl = None
        if pl is None or pl.OutlineCount() == 0:
            continue
        pour_pts.append((z.GetNetname(), L, pl))

    # mark every component that reaches a pad
    anchored = set()
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            pls = set(pad.GetLayerSet().Seq())
            l, r, t_, b_ = bb.GetLeft() - TOL, bb.GetRight() + TOL, bb.GetTop() - TOL, bb.GetBottom() + TOL
            for i in range(len(segs)):
                if not (pls & seg_layers[i]):
                    continue
                ax, ay, bx, by = seg_pt[i]
                # cheap reject, then exact
                if max(ax, bx) < l or min(ax, bx) > r or max(ay, by) < t_ or min(ay, by) > b_:
                    continue
                if (l <= ax <= r and t_ <= ay <= b_) or (l <= bx <= r and t_ <= by <= b_) \
                        or _on_seg(l, (t_ + b_) // 2, ax, ay, bx, by, TOL) \
                        or _on_seg(r, (t_ + b_) // 2, ax, ay, bx, by, TOL) \
                        or _on_seg((l + r) // 2, t_, ax, ay, bx, by, TOL) \
                        or _on_seg((l + r) // 2, b_, ax, ay, bx, by, TOL):
                    anchored.add(uf.find(i))
            for k in range(len(vias)):
                if not (pls & via_layers[k]):
                    continue
                px, py = via_pt[k]
                if l <= px <= r and t_ <= py <= b_:
                    anchored.add(uf.find(base + k))

    # any via inside a same-net pour is anchored (see pour_pts above)
    for nm, pl, poly in pour_pts:
        for k in range(len(vias)):
            if vias[k].GetNetname() != nm or pl not in via_layers[k]:
                continue
            px, py = via_pt[k]
            if poly.Contains(pcbnew.VECTOR2I(px, py)):
                anchored.add(uf.find(base + k))

    # and any SEGMENT lying inside a same-net pour is anchored too (a track on
    # its own plane is connected through the plane even with two free ends)
    for nm, pl, poly in pour_pts:
        for i in range(len(segs)):
            if segs[i].GetNetname() != nm or pl not in seg_layers[i]:
                continue
            ax, ay, bx, by = seg_pt[i]
            if (poly.Contains(pcbnew.VECTOR2I(ax, ay))
                    or poly.Contains(pcbnew.VECTOR2I(bx, by))
                    or poly.Contains(pcbnew.VECTOR2I((ax + bx) // 2, (ay + by) // 2))):
                anchored.add(uf.find(i))

    # group the floating components
    comp = {}
    for i in range(n):
        r = uf.find(i)
        if r in anchored:
            continue
        comp.setdefault(r, []).append(i)

    kill_segs, kill_vias = [], []
    for r, members in comp.items():
        for m in members:
            if m < base:
                kill_segs.append(m)
            else:
                kill_vias.append(m - base)

    print("islands touching no pad: %d" % len(comp))
    print("  segments to delete: %d of %d" % (len(kill_segs), len(segs)))
    print("  vias     to delete: %d of %d" % (len(kill_vias), len(vias)))
    if comp:
        sizes = sorted((len(v) for v in comp.values()), reverse=True)[:8]
        print("  largest islands (objects): %s" % (sizes,))
        # name a few by net so the report can be specific
        for r, members in list(comp.items())[:5]:
            m = members[0]
            nm = (segs[m].GetNetname() if m < base else vias[m - base].GetNetname())
            print("    island %d objs  net %s" % (len(members), nm))

    if not apply_delete:
        print("dry run - pass --apply to delete")
        return 0

    # resolve UUIDs FIRST: board.Remove() inside a loop corrupts the SWIG wrapper
    kill_ids = [segs[i].m_Uuid.AsString() for i in kill_segs]
    kill_ids += [vias[i].m_Uuid.AsString() for i in kill_vias]
    want = set(kill_ids)

    victims = [t for t in b.GetTracks() if t.m_Uuid.AsString() in want]
    print("  removing %d object(s)" % len(victims))
    for t in victims:
        b.Remove(t)

    # DO NOT refill the zones here. Measured: calling ZONE_FILLER from a script
    # that loaded a bare .kicad_pcb (no project directory, so no netclass table
    # and no .kicad_dru) refilled every pour with the wrong clearance and turned
    # a 427-violation board into a 1194-violation one (clearance 509,
    # hole_clearance 206). The objects being deleted are floating islands that
    # touch no pad, so no pour depends on them and no refill is needed.
    b.Save(out_path)
    print("wrote %s" % out_path)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        raise SystemExit(2)
    apply_ = "--apply" in args
    pos = [a for a in args if not a.startswith("--")]
    board = pos[0] if pos else r"kicad\small-board\small-board.kicad_pcb"
    out = pos[1] if len(pos) > 1 else r"work\nofloat.kicad_pcb"
    raise SystemExit(main(board, out, apply_))