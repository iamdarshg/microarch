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


def add_via(board, pos, net, top="F.Cu", bottom="In1.Cu"):
    """One laser microvia from a pad, through the adjacent dielectric, downward.

    ORDER OF CALLS IS LOAD-BEARING. `SetLayerPair` before `SetViaType` produces
    `(layers "F.Cu" "B.Cu")` -- a full-stack barrel that calls itself a microvia.
    It is not a legal object: DRC then judges it against the THROUGH rules and
    reports `annular_width 0.05 < 0.10` and `via_diameter 0.20 < 0.30` on all 423
    of them, and freerouting's BGA escape committer rejects every proposal for
    the same reason. Measured with `generators/_probe_microvia.py`, which tries
    five orderings on a throwaway board and reads back the saved sexpr:

        size, drill, pair, type_micro   -> micro, F.Cu -> B.Cu   WRONG
        type_micro, size, drill, pair   -> micro, F.Cu -> In1.Cu CORRECT
        pair, size, drill, type_micro   -> micro, F.Cu -> B.Cu   WRONG
        size, drill, type_micro         -> micro, F.Cu -> B.Cu   WRONG

    So the type is set first and the layer pair last.

    TOP AND BOTTOM MUST FOLLOW THE PART'S SIDE. A microvia only reaches the first
    inner layer on the side it starts from: F.Cu binds to In1.Cu, B.Cu binds to
    In6.Cu. Giving a back-side part a front-side via pair puts the via at the
    part's X/Y but on the WRONG SIDE, where it lands in whatever is placed up
    there. That is not hypothetical -- the eMMC is on B.Cu, and the first version
    of this file gave it F.Cu->In1.Cu vias, which freerouting then reported as
    `FixedVia#4419 [net EMMC_CLK] <-> U201.M7 [net DDR3_A15]`: the eMMC's vias
    were sitting on the DDR ball field on the front of the board.
    """
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pos)
    v.SetViaType(pcbnew.VIATYPE_MICROVIA)      # must precede SetLayerPair
    v.SetWidth(int(VIA_DIA * MM))
    v.SetDrill(int(VIA_DRILL * MM))
    v.SetLayerPair(board.GetLayerID(top), board.GetLayerID(bottom))
    v.SetNet(net)
    # Tented and plugged: the BGA ball must reflow onto a flat surface.
    v.SetIsFree(False)
    board.Add(v)
    return v


def main(argv):
    pcb = argv[0] if argv else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)

    exists = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    if exists:
        print("board already has %d vias; removing them first" % len(exists))
        for v in exists:
            board.Remove(v)

    # The board must be told that 0.10 mm microvias are legal, or DRC judges
    # every one of them against the through-via minimums (0.30 mm diameter,
    # 0.10 mm annular ring) and reports all of them as errors.
    ds = board.GetDesignSettings()
    for attr, val in (("m_MicroViasAllowed", True),
                      ("m_MicroViasMinDrill", int(VIA_DRILL * MM)),
                      ("m_MicroViasMinSize", int(VIA_DIA * MM))):
        if hasattr(ds, attr):
            setattr(ds, attr, val)
            print("design setting %s = %s" % (attr, val))
        else:
            print("WARNING: %s not present on this pcbnew build" % attr)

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
        # A microvia only reaches the first inner layer ON THE SIDE IT STARTS
        # FROM: F.Cu binds In1.Cu, B.Cu binds In6.Cu. Using the front pair for a
        # back-side part puts the via at the part's X/Y but on the opposite face,
        # where it lands in whatever is placed there -- that is how the eMMC's
        # 153 vias ended up inside the DDR ball field (FixedVia#4419 EMMC_CLK vs
        # U201.M7 DDR3_A15 in the freerouting log).
        if fp.GetLayer() == pcbnew.B_Cu:
            top, bottom = "B.Cu", "In6.Cu"
        else:
            top, bottom = "F.Cu", "In1.Cu"
        n = 0
        skipped_gnd = 0
        for pad in fp.Pads():
            net = pad.GetNet()
            if net is None or not net.GetNetname():
                continue
            # A GND BALL DOES NOT NEED A VIA. The F.Cu (or B.Cu) GND pour already
            # touches every GND pad on that face, so a via here adds nothing --
            # and it DANGLES: the microvia lands on In1.Cu, where there is no
            # plane (the planes are on In2/In5). DRC reported exactly that, 199
            # times: `[via_dangling]: Micro Via [GND] on F.Cu - In1.Cu`.
            if net.GetNetname() == "GND":
                skipped_gnd += 1
                continue
            add_via(board, pad.GetPosition(), net, top=top, bottom=bottom)
            n += 1
        added += n
        print("%s: %d via-in-pad %s -> %s (%s at %.2f/%.2f mm, %s), "
              "%d GND balls left to the pour"
              % (ref, n, top, bottom, "microvia", VIA_DIA, VIA_DRILL,
                 "B.Cu" if top == "B.Cu" else "F.Cu", skipped_gnd))

    board.Save(pcb)
    print("\nvias added: %d   saved %s" % (added, os.path.basename(pcb)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))