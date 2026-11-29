"""Add a via-in-pad at one pad so it reaches its plane.

`U1103` pad 5 is `VCC_1V8` on F.Cu; the VCC_1V8 plane is In6.Cu and no track
reaches the pad because it sits in a corridor the router never entered. A
through via at the pad centre joins all three -- the same idiom this board
already uses 216 times on the SoC balls.

Refuses rather than guessing if the pad is not on F.Cu/B.Cu or the net has no
plane, so a mistyped reference cannot silently add floating copper.
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad\small-board\small-board.kicad_pcb"
VIA_DIA = 0.45
VIA_DRILL = 0.20


def main():
    ref = sys.argv[1]
    num = sys.argv[2]
    b = pcbnew.LoadBoard(BOARD)

    pad = None
    for f in b.GetFootprints():
        if f.GetReference() != ref:
            continue
        for p in f.Pads():
            if p.GetNumber() == num:
                pad = p
    if pad is None:
        print("FAIL: %s.%s not found" % (ref, num))
        return 1

    net = pad.GetNet()
    nm = (net.GetNetname() or "").split("/")[-1]
    layers = set(pad.GetLayerSet().Seq())
    if not (layers & {pcbnew.F_Cu, pcbnew.B_Cu}):
        print("FAIL: %s.%s is not on an outer layer" % (ref, num))
        return 1

    planes = [z.GetLayer() for z in b.Zones()
              if (z.GetNetname() or "").split("/")[-1] == nm]
    if not planes:
        print("FAIL: %s has no zone to join" % nm)
        return 1

    pos = pad.GetPosition()
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pos)
    v.SetWidth(int(VIA_DIA * MM))
    v.SetDrill(int(VIA_DRILL * MM))
    v.SetNet(net)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    b.Add(v)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(BOARD)
    print("added %s via %.2f/%.2f at (%s) pad %s.%s"
          % (nm, VIA_DIA, VIA_DRILL,
             "(%.3f, %.3f)" % (pos.x / MM, pos.y / MM), ref, num))
    print("plane layers for %s: %s" % (nm, sorted(planes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())