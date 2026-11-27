"""Can the 208 unfanned RK3562 signal balls actually be fanned out on THIS stackup?

The measured wall is not the router, it is the land pattern: 0.50 mm pitch with
0.250 mm pads leaves a 0.25 mm gap, and a 0.20 mm track needs 0.378 mm of lateral
room, so no track can pass between two balls. The only escape is via-in-pad, and
`via_in_pad.py` already implements it (0.20 diameter / 0.10 laser drill,
F.Cu -> In1.Cu, type set before layer pair).

But a microvia from a ball lands on In1.Cu, and In1.Cu is not empty: it carries
pours for WIFI_VBAT, DDR_VREF, VBAT, VBUS_C, VCC3V3_SYS, VCCA_1V8, VCCIO1..4,
VDDA_0V9, VDD_CPU, VDD_NPU, VSYS and VTT. A via punched there in the middle of
somebody else's pour is a SHORT, which is exactly how the earlier GND via-in-pad
attempt produced four `Items shorting two nets (nets GND and )` errors.

So before adding anything, measure what each candidate ball actually faces on
In1.Cu: its own net's pour (fine), no copper at all (fine), or a foreign pour
(illegal). This script answers that per ball and prints a census, so the decision
to fan out is made on geometry rather than on the hope that vias are free.

Read-only. Run with KiCad's python:
    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -X utf8 generators\\fanout_probe.py
"""
import collections
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0

VIA_DIA = 0.20
CLEAR = 0.089
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def inside(poly, x, y):
    """Point in a KiCad SHAPE_POLY_SET (nm coordinates)."""
    return bool(poly.Contains(pcbnew.VECTOR2I(int(x * MM), int(y * MM))))


def main(argv):
    path = argv[0] if argv else BOARD
    board = pcbnew.LoadBoard(path)

    u1 = None
    for fp in board.GetFootprints():
        if fp.GetReference() == "U1":
            u1 = fp
    if u1 is None:
        print("U1 not on the board")
        return 1

    # Existing vias, keyed by net, so a ball that already escaped is not counted
    # as missing one. Radius 0.60 mm matches the census in the route report.
    vias = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            # GetWidth() WITHOUT a layer argument trips a MODAL assert in
            # pcb_track.cpp(381) and the process then sits at ~100 MB forever.
            dia = t.GetWidth(ls[0]) / MM if ls else t.GetDrillValue() / MM * 2.0
            p = t.GetPosition()
            vias.append((p.x / MM, p.y / MM, dia, t.GetNetname()))

    in1 = board.GetLayerID("In1.Cu")
    zones = {}
    for z in board.Zones():
        if z.GetLayer() == in1 and z.IsFilled():
            polys = z.GetFilledPolysList(in1)
            zones.setdefault(z.GetNetname(), []).append(polys)

    tracks, seg_vias, pads = {}, [], {}
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            ls = list(t.GetLayerSet().Seq())
            seg_vias.append((p.x / MM, p.y / MM,
                             (t.GetWidth(ls[0]) / MM if ls else 0.45),
                             t.GetNetname(), frozenset(ls)))
        elif t.GetLayer() == in1:
            s, e = t.GetStart(), t.GetEnd()
            tracks.setdefault(t.GetNetname(), []).append(
                (s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if in1 in p.GetLayerSet().Seq():
                bb = p.GetBoundingBox()
                pads.setdefault(p.GetNetname(), []).append(
                    (bb.GetLeft() / MM, bb.GetTop() / MM,
                     bb.GetRight() / MM, bb.GetBottom() / MM))

    def seg_hit(seg, x, y, r):
        ax, ay, bx, by, w = seg
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
        px, py = ax + dx * t, ay + dy * t
        return ((px - x) ** 2 + (py - y) ** 2) ** 0.5 <= r + w / 2.0

    def rect_hit(rc, x, y, r):
        x0, y0, x1, y1 = rc
        cx = min(max(x, x0), x1)
        cy = min(max(y, y0), y1)
        return ((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 <= r

    stats = collections.Counter()
    per_net = collections.Counter()
    for pad in u1.Pads():
        net = pad.GetNet()
        nm = net.GetNetname() if net else ""
        if not nm or nm == "GND":
            continue
        pos = pad.GetPosition()
        x, y = pos.x / MM, pos.y / MM
        if any(v[3] == nm and ((v[0] - x) ** 2 + (v[1] - y) ** 2) ** 0.5 < 0.60
               for v in vias):
            stats["already fanned"] += 1
            continue

        r = VIA_DIA / 2.0 + CLEAR
        own = any(inside(p, x, y) for p in zones.get(nm, ()))
        # A FOREIGN POUR DOES NOT BLOCK A VIA, and treating it as blocking was a
        # false verdict this script shipped for one run: it reported 81 of U1's
        # signal balls as illegal, 78 of them blamed on DDR_VREF's 515 mm2 In1
        # pour. Measured with `generators/zone_via_test.py` - drop five vias whose
        # only "obstacle" is that pour, refill with ZONE_FILLER, and DRC reports
        # shorts = 0, because Fill() carves the clearance around new copper of a
        # different net. Only fixed geometry blocks a via: pads, tracks, existing
        # vias and drilled holes. So pours are deliberately NOT consulted here.
        foreign_track = None
        for onm, segs in tracks.items():
            if onm == nm:
                continue
            if any(seg_hit(s, x, y, r) for s in segs):
                foreign_track = onm
                break
        if foreign_track:
            stats["illegal: foreign In1 track"] += 1
            per_net["illegal track " + foreign_track] += 1
            continue
        foreign_via = None
        for (vx, vy, dia, vnm, span) in seg_vias:
            if vnm == nm or in1 not in span:
                continue
            if ((vx - x) ** 2 + (vy - y) ** 2) ** 0.5 <= r + dia / 2.0:
                foreign_via = vnm
                break
        if foreign_via:
            stats["illegal: foreign via"] += 1
            per_net["illegal via " + foreign_via] += 1
            continue
        foreign_pad = None
        for onm, rects in pads.items():
            if onm == nm:
                continue
            if any(rect_hit(rc, x, y, r) for rc in rects):
                foreign_pad = onm
                break
        if foreign_pad:
            stats["illegal: foreign In1 pad"] += 1
            per_net["illegal pad " + foreign_pad] += 1
            continue
        if own:
            stats["OK - lands on its own In1 pour"] += 1
        else:
            stats["OK - lands on empty In1"] += 1

    total = sum(stats.values())
    print("U1 signal balls examined: %d" % total)
    for k, v in stats.most_common():
        print("   %-34s %d" % (k, v))
    ok = sum(v for k, v in stats.items() if k.startswith("OK"))
    print("\nfanout possible: %d of %d (%.1f %%)"
          % (ok, total, 100.0 * ok / total if total else 0.0))
    if per_net:
        print("\nwhat blocks the rest (top 12):")
        for k, v in per_net.most_common(12):
            print("   %-34s %d" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))