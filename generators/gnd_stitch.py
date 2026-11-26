"""Place GND stitching vias so the In2/In5 planes are actually tied to GND.

WHY THIS EXISTS

The two ground planes (In2, In5) are poured and each is a single continuous
1652 mm2 polygon -- correct. But a plane only connects to the rest of the net
where something pierces the board on the GND net. Measured before this script:
463 GND pads, of which **4** are through-hole (the USB-C shell), and **0** GND
vias of any kind. So the entire GND return between the planes and the surface
copper was four holes in one connector, and DRC reported 77 of its 499
unconnected items as GND.

A 0.5 mm-pitch BGA sits on a solid pour on F.Cu, but an inner plane cannot reach
an SMD pad without a via. Stitching vias are what a human adds after pouring --
a coarse grid across the board, denser near the fine-pitch parts.

WHAT THIS DOES

Grids candidate positions at PITCH over the board, inset by EDGE (the board's
own edge rule), and keeps a candidate only if it is at least
`via_radius + clearance` away from every pad rectangle of any net -- including
GND pads, because a via placed on top of a pad is a hole in a land, which DRC
reports as `hole_clearance` and which is a real assembly risk for an SMD pad.

Through vias (F.Cu -> B.Cu) at 0.45/0.20 mm, which is the board's `Power` class
geometry and comfortably inside any 8-layer HDI process. Microvias would not do:
a laser microvia stops at In1/In6 and would never reach In2/In5.

WHY A GRID AND NOT A CLEVER ALGORITHM

The pour is already the copper; a stitching via only needs to be within a few
millimetres of the return current's path. A 2 mm grid is far tighter than any
signal on this board has a right to complain about, and it is trivially
verifiable: count them, check they are all GND, check they all span F.Cu->B.Cu.
"""
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(os.path.dirname(HERE), "kicad", "small-board",
                     "small-board.kicad_pcb")

MM = 1000000.0
PITCH = 2.0          # mm, stitching grid
EDGE = 1.0           # mm, keep vias inside the outline
CLEARANCE = 0.20     # mm, to any pad of any net
VIA_DIA = 0.45       # mm
VIA_DRILL = 0.20     # mm


def pad_rects(board):
    """Every pad's bounding box in board coordinates."""
    out = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            out.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                        pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
                        fp.GetReference(), p.GetNumber(), p.GetNetname()))
    return out


def rect_dist(rect, x, y):
    """Distance from a point to an axis-aligned rectangle (0 if inside)."""
    l, t, r, b, *_ = rect
    dx = max(l - x, 0.0, x - r)
    dy = max(t - y, 0.0, y - b)
    return math.hypot(dx, dy)


def existing_vias(board):
    """Every via already on the board.

    DO NOT CALL GetWidth() HERE. In KiCad 9.0.7 `PCB_VIA::GetWidth()` without a
    layer argument trips an assert in pcb_track.cpp -- and that assert opens a
    MODAL dialog, so the process does not fail, it hangs at ~90 MB with almost
    no CPU until something kills it. That cost one full stall on this script's
    first run. GetDrillValue() is safe and is all the spacing test needs; the
    via diameter is assumed to be the largest class on the board.
    """
    out = []
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        p = t.GetPosition()
        out.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y),
                    t.GetNetname(), VIA_DIA))
    return out


def track_segments(board, skip_net=None):
    """Every routed segment as an axis-aligned-ish line, for obstacle testing.

    WHY THIS EXISTS. This script originally tested only pads and other vias, on
    the correct reasoning that the board had no copper yet (it had 0 tracks when
    the grid was written). Once the router's copper was merged in, that
    assumption was false: the grid started dropping GND stitching vias straight
    onto signal tracks, and DRC reported it as real shorts --

        [shorting_items]: Items shorting two nets (nets CHG_TS and GND)
            @(13.4100 mm, 0.9600 mm): Track [CHG_TS] on F.Cu, length 3.5478 mm
            @(10.2000 mm, 1.0175 mm): Micro Via [GND] on F.Cu - In1.Cu

    A through via is a hole through every layer, so it must stay clear of every
    segment on every layer unless the segment is on the same net.
    """
    out = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        if skip_net is not None and t.GetNetname() == skip_net:
            continue
        a, b = t.GetStart(), t.GetEnd()
        halfw = pcbnew.ToMM(t.GetWidth()) / 2.0
        out.append((pcbnew.ToMM(a.x), pcbnew.ToMM(a.y),
                    pcbnew.ToMM(b.x), pcbnew.ToMM(b.y), halfw))
    return out


def seg_dist(s, x, y):
    """Distance from a point to a segment (0 if it lands on it)."""
    ax, ay, bx, by, _hw = s
    dx, dy = bx - ax, by - ay
    if dx == 0.0 and dy == 0.0:
        return math.hypot(x - ax, y - ay)
    t = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def board_box(board):
    """Board outline extent, from the Edge.Cuts drawing items."""
    xs, ys = [], []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        for pt in (d.GetStart(), d.GetEnd()):
            xs.append(pcbnew.ToMM(pt.x))
            ys.append(pcbnew.ToMM(pt.y))
    if not xs:
        raise SystemExit("no Edge.Cuts geometry found")
    return min(xs), min(ys), max(xs), max(ys)


def main():
    if not os.path.exists(BOARD):
        raise SystemExit("no board at %s" % BOARD)
    board = pcbnew.LoadBoard(BOARD)
    net = board.FindNet("GND")
    if net is None:
        raise SystemExit("no GND net on this board")
    code = net.GetNetCode()

    rects = pad_rects(board)
    vias = existing_vias(board)
    segs = track_segments(board, skip_net="GND")
    x0, y0, x1, y1 = board_box(board)
    print("board %.2f x %.2f mm, %d pads, %d vias, %d signal segments"
          % (x1 - x0, y1 - y0, len(rects), len(vias), len(segs)))

    via_r = VIA_DIA / 2.0
    reach = via_r + CLEARANCE

    added = skipped_pad = skipped_via = skipped_track = 0
    y = y0 + EDGE
    while y <= y1 - EDGE:
        x = x0 + EDGE
        while x <= x1 - EDGE:
            # stay clear of every pad, whatever its net: a via through a land is
            # a hole_clearance violation and a real assembly risk
            if any(rect_dist(r, x, y) < reach for r in rects):
                skipped_pad += 1
            elif any(math.hypot(x - vx, y - vy) < reach + vr / 2.0
                     for vx, vy, _n, vr in vias):
                skipped_via += 1
            elif any(seg_dist(s, x, y) < reach + s[4] for s in segs):
                # a through via is a hole on every layer, so signal copper on
                # ANY layer is an obstacle (see track_segments docstring)
                skipped_track += 1
            else:
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pcbnew.VECTOR2I(int(x * MM), int(y * MM)))
                v.SetWidth(int(VIA_DIA * MM))
                v.SetDrill(int(VIA_DRILL * MM))
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNetCode(code)
                board.Add(v)
                vias.append((x, y, "GND", VIA_DIA))
                added += 1
            x += PITCH
        y += PITCH

    print("added %d GND stitching vias (skipped %d next to pads, %d next to "
          "vias, %d next to signal tracks)"
          % (added, skipped_pad, skipped_via, skipped_track))
    if added == 0:
        raise SystemExit("added nothing -- the grid found no legal spot")

    # the planes have to be refilled or the new vias sit on stale fill
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(BOARD)
    print("refilled zones and saved %s" % os.path.basename(BOARD))


if __name__ == "__main__":
    sys.exit(main())
