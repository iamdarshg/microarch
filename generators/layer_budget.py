"""Measure how full each copper layer is, to judge whether 8 layers is enough.

The question the layer count hinges on is not "how many links are open" (that
number is dominated by pads inside the 0.50 mm BGA field, which no track can
reach at this stackup). It is: how much room is left on each signal layer, and
how many signal layers are there?

Stackup as built: F, In1, In2(GND), In3, In4, In5(GND), In6, B.
That is SIX signal layers and TWO ground planes -- and no dedicated power plane
at all, so every rail is poured onto signal layers.

Output per layer: track length, via count, and a raster estimate of the fraction
of the board covered by copper.

    python -X utf8 generators/layer_budget.py [board]
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = sys.argv[1] if len(sys.argv) > 1 else \
    r"D:\CodeProjects\small-board\kicad\small-board\small-board.kicad_pcb"

ORDER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu",
         "B.Cu"]


def main():
    b = pcbnew.LoadBoard(BOARD)
    box = b.GetBoardEdgesBoundingBox()
    W = (box.GetRight() - box.GetLeft()) / MM
    H = (box.GetBottom() - box.GetTop()) / MM
    print("board %.2f x %.2f mm\n" % (W, H))

    # Track length and via count per copper layer.
    length = {n: 0.0 for n in ORDER}
    segs = {n: 0 for n in ORDER}
    vias = {n: 0 for n in ORDER}
    via_layers = {n: 0 for n in ORDER}   # barrels crossing the layer
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            ul = list(t.GetLayerSet().Seq())
            # A barrel crosses every layer between its ends, not just the two.
            span = set(ul)
            for n, lid in ((n, b.GetLayerID(n)) for n in ORDER if n in
                           [b.GetLayerName(x) for x in range(32)]):
                pass
            for x in span:
                nm = b.GetLayerName(x)
                if nm in via_layers:
                    via_layers[nm] += 1
            continue
        nm = b.GetLayerName(t.GetLayer())
        if nm not in length:
            continue
        p1, p2 = t.GetStart(), t.GetEnd()
        length[nm] += (((p2.x - p1.x) ** 2 + (p2.y - p1.y) ** 2) ** 0.5) / MM
        segs[nm] += 1

    # Copper coverage per layer, from a 0.25 mm raster over every item.
    RES = 0.25
    nx, ny = int(W / RES) + 1, int(H / RES) + 1
    cover = {n: bytearray(nx * ny) for n in ORDER}

    def mark(lid, x0, y0, x1, y1):
        nm = b.GetLayerName(lid)
        if nm not in cover:
            return
        a = cover[nm]
        i0 = max(0, int((x0 - box.GetLeft() / MM) / RES))
        i1 = min(nx - 1, int((x1 - box.GetLeft() / MM) / RES))
        j0 = max(0, int((y0 - box.GetTop() / MM) / RES))
        j1 = min(ny - 1, int((y1 - box.GetTop() / MM) / RES))
        for j in range(j0, j1 + 1):
            row = j * nx
            for i in range(i0, i1 + 1):
                a[row + i] = 1

    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            w = t.GetWidth(pcbnew.F_Cu) / MM / 2
            x, y = p.x / MM, p.y / MM
            for lid in t.GetLayerSet().Seq():
                mark(lid, x - w, y - w, x + w, y + w)
            continue
        w = t.GetWidth() / MM / 2
        p1, p2 = t.GetStart(), t.GetEnd()
        mark(t.GetLayer(), min(p1.x, p2.x) / MM - w, min(p1.y, p2.y) / MM - w,
             max(p1.x, p2.x) / MM + w, max(p1.y, p2.y) / MM + w)

    for f in b.GetFootprints():
        for p in f.Pads():
            bb = p.GetBoundingBox()
            x0, y0 = bb.GetLeft() / MM, bb.GetTop() / MM
            x1, y1 = bb.GetRight() / MM, bb.GetBottom() / MM
            for lid in p.GetLayerSet().Seq():
                mark(lid, x0, y0, x1, y1)

    print("%-8s %-8s %6s %7s %8s %8s" %
          ("layer", "role", "segs", "vias", "length", "coverage"))
    print("-" * 52)
    total_sig = 0
    for n in ORDER:
        role = "signal"
        if n in ("In2.Cu", "In5.Cu"):
            role = "GND plane"
        else:
            total_sig += 1
        cov = 100.0 * sum(cover[n]) / (nx * ny)
        print("%-8s %-8s %6d %7d %7.0fmm %7.1f%%"
              % (n, role, segs[n], via_layers[n], length[n], cov))
    print("\nsignal layers: %d of %d copper" % (total_sig, len(ORDER)))
    print("dedicated POWER plane: none (every rail is poured on a signal layer)")

    # How many open links touch a pad inside the BGA field?
    u1 = None
    for f in b.GetFootprints():
        if f.GetReference() == "U1":
            u1 = f
            break
    if u1 is None:
        return
    bbx = u1.GetBoundingBox()
    bx0, by0 = bbx.GetLeft() / MM, bbx.GetTop() / MM
    bx1, by1 = bbx.GetRight() / MM, bbx.GetBottom() / MM
    print("\nU1 field: x %.2f..%.2f  y %.2f..%.2f" % (bx0, bx1, by0, by1))

    bw = b.GetConnectivity()
    bw.Build(b)
    inside = outside = 0
    pairs = 0
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetCode() <= 0:
                continue
            pp = p.GetPosition()
            x, y = pp.x / MM, pp.y / MM
            is_in = bx0 <= x <= bx1 and by0 <= y <= by1
            if is_in:
                inside += 1
            else:
                outside += 1
    print("pads inside U1 field: %d   outside: %d  (total %d)"
          % (inside, outside, inside + outside))
    print("\nopen ratsnest links: %d" % bw.GetUnconnectedCount(False))


if __name__ == "__main__":
    main()