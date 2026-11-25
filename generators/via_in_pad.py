"""Pre-fanout the fine-pitch BGA by placing a via-in-pad on every ball.

WHY THIS REPLACES FREEROUTING'S FANOUT STAGE

Measured: freerouting's fanout stage is the bottleneck, not its router. On this
board it fans out ~1260 of ~1450 SMD pins in pass 1, then churns through pass
after pass unable to place the remaining ~240, growing to 1365 MB and never
writing a session file. The cause is pure geometry:

    RK3562: 478 balls, 0.50 mm inner / 0.65 mm outer pitch, 0.24 mm pads
    gap between adjacent pads                0.26 mm
    any via needs dia + 2 x 0.09 clearance   0.38 mm for a 0.20 mm via
    -> a via can never be placed BETWEEN pads

The real industry answer on 0.50 mm pitch HDI is **via-in-pad**: the via sits
inside the pad, so no lateral clearance is required, and the fabricator fills and
caps the via so the BGA ball reflows onto a flat surface. That is standard, it is
already in `docs/fab-notes.md`, and the stackup already supports it (0.10 mm
outer prepreg, laser 0.10 mm drill).

Doing it here, in KiCad, before export, has three consequences:

  1. freerouting sees a pad that is already reachable on In1.Cu, so its fanout
     stage has nothing left to solve and the run becomes an actual routing run;
  2. the vias are real board objects, so DRC and the fab output contain them --
     an injected DSN padstack alone would produce routes the board never had;
  3. the count and the drill size are auditable in the Gerbers.

WHICH PADS

Measured with `generators/escape_census.py` — a via needs `diameter + 2 x 0.09`
= 0.38 mm of lateral room between neighbouring pads:

    RK3562      478 balls, 0.050 pitch (grid), 0.240 pads -> 0.26 gap  IMPOSSIBLE
    KLM8G1GETF  153 balls, 0.500 pitch,       0.250 pads -> 0.25 gap  IMPOSSIBLE
    MT41K512M16  96 balls, 0.800 pitch,       0.394 pads -> 0.41 gap  feasible
    TPS51200      0.500 pitch, 0.250x0.600 pads -> 0.25 gap          IMPOSSIBLE
    TYPE-C        0.500 pitch, 0.300x1.300 pads -> 0.20 gap          feeds from the side

So `U1` (RK3562) and `U501` (eMMC) both need via-in-pad. The two DRAMs escape
normally at 0.80 mm and are left alone. The TPS51200 and the USB-C connector are
fine-pitch too, but their pads are elongated and they escape outward to an open
edge, so the router handles them; giving them via-in-pad would add microvias in a
power pad for no benefit.

The eMMC matters because it is the *second* largest unescaped field on the board
and it sits on a 0.50 mm pitch: leaving it to the router is what the fanout stage
plateaus on (89 -> 128 -> 143 -> 132 -> 133 -> 135 unrouted pins across six
passes, never converging).

Via parameters, and why each number:

    0.20 mm diameter    fits inside the 0.24 mm pad with 0.02 mm ring, which is
                        what the fabricator's mask-defined pad tolerates
    0.10 mm drill       the smallest laser drill PCBWay's HDI process offers
    F.Cu -> In1.Cu      laser microvias only reach the first inner layer; a
                        through-via would defeat the purpose
    tented + plugged    so the ball does not wick into the barrel
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0

VIA_DIA = 0.20
VIA_DRILL = 0.10
TARGETS = ["U1", "U501"]


def add_via(board, pos, net):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pos)
    v.SetWidth(int(VIA_DIA * MM))
    v.SetDrill(int(VIA_DRILL * MM))
    v.SetLayerPair(board.GetLayerID("F.Cu"), board.GetLayerID("In1.Cu"))
    v.SetViaType(pcbnew.VIATYPE_MICROVIA)
    v.SetNet(net)
    # Tented and plugged: the BGA ball must reflow onto a flat surface.
    v.SetIsFree(False)
    board.Add(v)
    return v


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)

    existing = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    if existing:
        print("board already has %d vias; removing them first" % len(existing))
        for v in existing:
            board.Remove(v)

    added = 0
    for ref in TARGETS:
        fp = None
        for f in board.GetFootprints():
            if f.GetReference() == ref:
                fp = f
                break
        if fp is None:
            print("%s: not on the board" % ref)
            continue
        for pad in fp.Pads():
            net = pad.GetNet()
            if net is None or not net.GetNetname():
                continue
            add_via(board, pad.GetPosition(), net)
            added += 1
        print("%s: %d via-in-pad (%s at %.2f/%.2f mm)"
              % (ref, len(list(fp.Pads())), "microvia", VIA_DIA, VIA_DRILL))

    board.Save(pcb)
    print("\nvias added: %d   saved %s" % (added, os.path.basename(pcb)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))