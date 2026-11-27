"""Pour ONE rail onto ONE inner layer and via its pads to that layer.

WHY THIS, AFTER THE REGION WORK. `worst_nets.py` ranks the remaining work and
the answer is not "route more signals": of 611 still-isolated pads, the top
fifteen nets are all power - GND 95, VTT 32, VCC_3V3 24, VCC_DDR 23,
VCC3V3_SYS 22, VCC_1V8 11, VDD_LOGIC 8, VSYS 7, DDR_VREF 7, WIFI_VBAT 7,
VBUS_C 6, VBAT 6, VDD_CPU 5, VCCA_1V8 5, VDD_GPU 4. A 33-pad rail is not a
routing problem, it is a distribution problem: a filled zone joins every
same-net pad inside it at once, with lower impedance than any practical trace,
and that is how dense boards actually do it.

THREE CONSTRAINTS, EACH MEASURED ON THIS BOARD RATHER THAN ASSUMED:

  1. ONE RAIL PER LAYER. A multi-rail-per-layer attempt shredded itself -
     In3 VCC_DDR reached 1008.6 mm2 while VTT on the same layer got 0.5 mm2 -
     because these rails are DISTRIBUTED (bypass caps everywhere) so every pad
     bbox is the whole board and the zones overlap; the filler runs in order and
     a later zone only receives what the earlier one left.
  2. THE ZONE MUST BE CLAMPED to the net's own pad bbox + MARGIN, or it floods
     the layer and starves the other rails and the ground pour.
  3. EVERY PAD NEEDS A VIA TO THE LAYER. A pour only joins a pad that is inside
     it ON A LAYER THE PAD HAS, and these pads are all on F.Cu/B.Cu, so a pad
     without a via stays isolated no matter how large the pour is. Measured:
     VCC_DDR pads reached the In3 pour only after `rail_vias.py` drilled them.

    python -X utf8 generators/pour_one.py <net> <layer> <board> [--dry]
"""

import sys

import math

import pcbnew

MM = 1000000.0
MARGIN = 0.60      # mm outside the net's own pad bbox
CLEARANCE = 0.09   # Default class, not the planes' 0.30: these sit inside routed copper
MIN_THICK = 0.10
PRIORITY = 2       # above the ground pour: a fragmented rail is a broken rail


def rect_zone(b, box, net, layer_id, priority=PRIORITY, clearance=CLEARANCE):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetLocalClearance(int(clearance * MM))
    z.SetMinThickness(int(MIN_THICK * MM))
    z.SetAssignedPriority(priority)
    z.SetIsRuleArea(False)
    o = z.Outline()
    o.NewOutline()
    for x, y in box:
        o.Append(int(x * MM), int(y * MM))
    b.Add(z)
    return z


def seg_dist(s, px, py):
    """Distance from a point to a track SEGMENT, minus half the track width.

    Why this exists next to `blocked`: the first version tested a candidate via
    against each track's two ENDPOINTS only, so a via at a pad centre 5 mm along
    another net's track passed the test and shorted WIFI_VBAT to SDIO_D1 at
    (6.175, 32.580). Identical point-sampling mistake to rail_via_offset.py.
    """
    ax, ay, bx, by, hw = s
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 0.0:
        return math.hypot(px - ax, py - ay) - hw
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)) - hw


def main(argv):
    dry = "--dry" in argv
    argv = [a for a in argv if a != "--dry"]
    if len(argv) != 3:
        print(__doc__)
        return 2
    want, layer_name, board_path = argv

    b = pcbnew.LoadBoard(board_path)
    lid = b.GetLayerID(layer_name)

    pads = [p for fp in b.GetFootprints() for p in fp.Pads()
            if p.GetNetname() == want]
    if not pads:
        print("no pads on net %r" % want)
        return 2

    xs = [p.GetPosition().x / MM for p in pads]
    ys = [p.GetPosition().y / MM for p in pads]
    x0, x1 = min(xs) - MARGIN, max(xs) + MARGIN
    y0, y1 = min(ys) - MARGIN, max(ys) + MARGIN

    already = [z for z in b.Zones()
               if z.GetNetname() == want and lid in z.GetLayerSet().Seq()]
    print("%s: %d pads, bbox %.1f..%.1f x %.1f..%.1f on %s"
          % (want, len(pads), x0, x1, y0, y1, layer_name))
    print("existing zones on that net/layer: %d" % len(already))

    if dry:
        print("dry run: would pour %s on %s" % (want, layer_name))
        return 0

    net = pads[0].GetNet()
    if not already:
        rect_zone(b, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), net, lid)
        print("poured %s on %s" % (want, layer_name))

    # A via at each pad so the pad can actually reach the pour. Collision guard:
    # a through via is a hole on every layer, so other-net copper anywhere is an
    # obstacle - the same rule gnd_stitch.py had to learn.
    #
    # SIZE LADDER, because one size does not fit. The first attempt at 0.45/0.20
    # reached only 6 of VTT's 33 pads: 27 were rejected because the VTT
    # termination bank is 0402 resistors packed at ~1 mm pitch, so a 0.45 mm via
    # plus 0.09 mm clearance does not fit between neighbours. A bypass/termination
    # pad carries milliamps, so a smaller barrel is electrically fine there and
    # `via_classes SMALL 0.35/0.15` already exists in the copperline config for
    # exactly this. The ladder is tried in order and each pad takes the first that
    # fits; the count per size is printed so a silent downgrade is impossible.
    SIZES = ((0.45, 0.20), (0.35, 0.15), (0.30, 0.15))
    CLEAR = CLEARANCE
    # A track is a SEGMENT, not two points. The first version stored only its
    # endpoints, so a via dropped at a pad centre 5 mm along another net's track
    # passed the test and shorted WIFI_VBAT to SDIO_D1 at (6.175, 32.580). Same
    # point-sampling mistake as rail_via_offset.py; the fix is the same: measure
    # the distance from the via to the SEGMENT.
    blocked = []
    segs = []
    for t in b.GetTracks():
        if t.GetNetname() == want:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            blocked.append((p.x / MM, p.y / MM, (t.GetDrillValue() / MM) / 2.0))
        else:
            a, c = t.GetStart(), t.GetEnd()
            segs.append((a.x / MM, a.y / MM, c.x / MM, c.y / MM, t.GetWidth() / MM / 2.0))

    padboxes = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == want:
                continue
            bb = p.GetBoundingBox()
            padboxes.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                             bb.GetRight() / MM, bb.GetBottom() / MM))

    have = set()
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == want:
            p = t.GetPosition()
            have.add((round(p.x / MM, 2), round(p.y / MM, 2)))

    added = {}
    skipped = 0
    for p in pads:
        px, py = p.GetPosition().x / MM, p.GetPosition().y / MM
        if (round(px, 2), round(py, 2)) in have:
            skipped += 1
            continue
        placed = None
        for dia, drill in SIZES:
            R = dia / 2.0
            hit = False
            for bx, by, br in blocked:
                if (px - bx) ** 2 + (py - by) ** 2 < (R + br + CLEAR) ** 2:
                    hit = True
                    break
            if not hit:
                for sg in segs:
                    if seg_dist(sg, px, py) < R + CLEAR:
                        hit = True
                        break
            if not hit:
                for bx0, by0, bx1, by1 in padboxes:
                    nx = min(max(px, bx0), bx1)
                    ny = min(max(py, by0), by1)
                    if (px - nx) ** 2 + (py - ny) ** 2 < (R + CLEAR) ** 2:
                        hit = True
                        break
            if not hit:
                placed = (dia, drill)
                break
        if placed is None:
            skipped += 1
            continue
        dia, drill = placed
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(int(round(px * MM)), int(round(py * MM))))
        v.SetWidth(int(dia * MM))
        v.SetDrill(int(drill * MM))
        v.SetLayerPair(0, b.GetCopperLayerCount() - 1)
        v.SetNet(net)
        b.Add(v)
        added[dia] = added.get(dia, 0) + 1

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(board_path)
    print("vias added %s, skipped %d"
          % (", ".join("%.2f mm x%d" % (k, v) for k, v in sorted(added.items()))
             or "none", skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))