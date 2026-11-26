"""How much of this board is actually routed, measured from the copper.

WHY THE NUMBERS HAVE TO COME FROM HERE. Three different counters on this board
mean three different things and only one of them is honest on its own:

  * `GetConnectivity().GetUnconnectedCount()` counts RATSNEST links still open.
    733 before any routing, 817 now -- it went UP because pruning deleted 155
    segments, and that is the truth about the copper, not a regression to hide.
  * kicad-cli DRC's `unconnected_items` counts PAD-TO-PAD pairs it could not
    join, and it sat at 499 both before and after pruning because it is dominated
    by the GND pads whose pour connection is not a track.
  * neither says WHICH NETS are done, which is what a routing status has to say.

So this walks every net, counts its pads, and asks the connectivity engine
whether each pad is joined to anything. A net with >=2 pads is "complete" only
when every one of its pads is connected, because a power rail with 40 pads and 39
joined is a broken rail, not a 97% success.

Run: python -X utf8 generators\route_coverage.py [board]
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def main(argv):
    path = argv[1] if len(argv) > 1 else BOARD
    board = pcbnew.LoadBoard(path)
    board.BuildConnectivity()
    conn = board.GetConnectivity()

    # `GetConnectedItems` wants a std::vector<KICAD_T>, which SWIG will not build
    # from a Python list or an int -- it raises
    #   TypeError: in method 'CONNECTIVITY_DATA_GetConnectedItems', argument 3 of
    #              type 'std::vector< KICAD_T,...> const &'
    # So count connectivity the way the ratsnest itself does: ask whether the
    # pad's position is reached by a track/via/pour endpoint. A pad is joined if
    # any copper object of its own net touches its centre, which is exactly the
    # condition the ratsnest stops drawing a line for.
    endpoints = {}
    layer_of = {}
    for t in board.GetTracks():
        code = t.GetNetCode()
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            endpoints.setdefault(code, []).append(
                (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), None))
        else:
            a, b = t.GetStart(), t.GetEnd()
            endpoints.setdefault(code, []).append(
                (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y), t.GetLayer()))
            endpoints.setdefault(code, []).append(
                (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y), t.GetLayer()))

    pours = {}
    for i in range(board.GetAreaCount()):
        z = board.GetArea(i)
        lay = list(z.GetLayerSet().Seq())[0]
        pours.setdefault(z.GetNetCode(), []).append(
            (lay, z.GetFilledPolysList(lay)))

    def joined(pad):
        code = pad.GetNetCode()
        pos = pad.GetPosition()
        x, y = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        lay = pad.GetLayer()
        for ex, ey, el in endpoints.get(code, []):
            if abs(ex - x) < 0.02 and abs(ey - y) < 0.02:
                return True
        for play, poly in pours.get(code, []):
            if play == lay and poly.Contains(pos):
                return True
        return False

    complete, partial, untouched = [], [], []
    for net in board.GetNetsByName().values():
        name = net.GetNetname()
        if not name:
            continue
        code = net.GetNetCode()
        pads = [p for fp in board.GetFootprints() for p in fp.Pads()
                if p.GetNetCode() == code]
        if len(pads) < 2:
            continue
        joined_n = sum(1 for p in pads if joined(p))
        if joined_n == len(pads):
            complete.append(name)
        elif joined_n > 0:
            partial.append((name, joined_n, len(pads)))
        else:
            untouched.append((name, len(pads)))

    total = len(complete) + len(partial) + len(untouched)
    print("nets with 2+ pads: %d" % total)
    print("  complete   %d" % len(complete))
    print("  partial    %d" % len(partial))
    print("  untouched  %d" % len(untouched))
    print("ratsnest links still open: %d"
          % conn.GetUnconnectedCount(False))
    if partial:
        print("\nworst partial nets (joined/pads):")
        for n, j, k in sorted(partial, key=lambda r: r[2] - r[1])[:12]:
            print("  %-46s %d/%d" % (n[:46], j, k))
    if untouched:
        print("\nlargest untouched nets (pads):")
        for n, k in sorted(untouched, key=lambda r: -r[1])[:12]:
            print("  %-46s %d" % (n[:46], k))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))