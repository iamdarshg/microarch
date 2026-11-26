"""Give every pad on a poured rail a via, so the inner pour can actually feed it.

WHY THIS IS NEEDED. Putting a rail on an inner layer only connects pads that
already reach that layer. Measured after the first three pours: VCC_DDR
112 -> 88, VCC_3V3 104 -> 90, VCC_1V8 50 -> 38 unconnected items. The balls of
U1/U501 improved because they had via-in-pad; the bypass capacitors and the
regulator pins did not, because they are plain SMD pads with no via.

WHAT IT DOES. For every pad on the poured rails that has no via within 0.02 mm,
place a through via at the pad centre and, where the pad is too small for the
via to sit inside it, still place it and let the DRC judge -- a 0.20 mm via in a
0.50 x 0.60 mm 0402 pad leaves a 0.15 mm ring, which is "via in pad, plated
over" (VIPPO) and is the same process the BGA field already uses.

WHY THROUGH, NOT MICROVIA. The rails live on In3/In4/In6; a through via reaches
all of them, and it costs nothing extra because it is inside the pad.

COLLISION GUARD, and why it is not optional: this board already has 273 routed
segments and 407 vias. A naive "via on every pad" run produced 71 shorts on the
first attempt because a new via landed on a neighbour's track. So every candidate
is rejected if any other-net copper (track segment, existing via, pad rectangle)
is closer than VIA_R + 0.09. Rejected candidates are counted by reason, so a run
that silently skips half the pads is visible in the output rather than being
mistaken for success.
"""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

VIA_DIA = 0.20
VIA_DRILL = 0.10
CLEAR = 0.09
RAILS = ("VCC_DDR", "VCC_3V3", "VCC_1V8")


def seg_dist(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return math.hypot(px - ax,
                          py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def main(argv):
    dry = "--dry" in argv
    board = pcbnew.LoadBoard(BOARD)
    R = VIA_DIA / 2.0

    # snapshot every obstacle that is not on a poured rail
    track_obs = []
    via_obs = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            if t.GetNetname() not in RAILS:
                via_obs.append((p.x / MM, p.y / MM, t.GetDrillValue() / 2.0 / MM))
            continue
        if t.GetNetname() in RAILS:
            continue
        s, e = t.GetStart(), t.GetEnd()
        track_obs.append((s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                          t.GetWidth() / 2.0 / MM))
    pad_obs = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n in RAILS or not n:
                continue
            bb = p.GetBoundingBox()
            pad_obs.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                            pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())))

    def blocked(x, y):
        for (a, b, c, d, hw) in track_obs:
            if seg_dist(a, b, c, d, x, y) < R + hw + CLEAR:
                return "track"
        for (vx, vy, vr) in via_obs:
            if math.hypot(x - vx, y - vy) < R + vr + CLEAR:
                return "via"
        for (x0, y0, x1, y1) in pad_obs:
            if (x0 - R - CLEAR < x < x1 + R + CLEAR and
                    y0 - R - CLEAR < y < y1 + R + CLEAR):
                return "pad"
        return None

    have_via = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            have_via.append((p.x / MM, p.y / MM))

    added = 0
    rej = {"track": 0, "via": 0, "pad": 0}
    seen = 0
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() not in RAILS:
                continue
            seen += 1
            pos = p.GetPosition()
            x, y = pos.x / MM, pos.y / MM
            if any(abs(x - vx) < 0.02 and abs(y - vy) < 0.02 for vx, vy in have_via):
                continue
            why = blocked(x, y)
            if why:
                rej[why] += 1
                continue
            if dry:
                added += 1
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pos)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetWidth(int(VIA_DIA * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(p.GetNet())
            board.Add(v)
            have_via.append((x, y))
            added += 1

    print("rail pads seen: %d, via %s: %d"
          % (seen, "planned" if dry else "added", added))
    print("  rejected: track %d, via %d, pad %d"
          % (rej["track"], rej["via"], rej["pad"]))

    if dry or not added:
        return 0
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    print("saved: %d vias, %d zones"
          % (sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T),
             board.GetAreaCount()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))