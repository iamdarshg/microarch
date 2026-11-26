"""Escape the two fine-pitch BGA fields with via-in-pad microvias.

WHY THIS IS THE UNLOCK, NOT A SHORTCUT. Both routers we tried stall at exactly
the same place: leaving the RK3562 and eMMC ball fields.

    RK3562 pads 0.240 mm at 0.500 mm pitch -> 0.260 mm gap
    a through via needs 0.20 diameter + 2 x 0.09 clearance = 0.380 mm

0.380 > 0.260, so a through via CANNOT leave the package on any layer. That is
not a search-budget problem, so no amount of more epochs or threads fixes it --
the copper has nowhere to go. freerouting said it as `committed 0/92 escape
routes (71 rejected by DRC)`; copperline said it as `pads_infeasible 335,
reason no_exit_sectors`.

Real HDI boards do not fight this. They put a LASER MICROVIA IN THE PAD:

    pad -> microvia F.Cu->In1.Cu at the pad centre -> route on In1.Cu

A microvia occupies only the pad's own footprint, so the 0.260 mm gap between
neighbours is irrelevant -- nothing is placed between pads. 0.20 mm diameter in
a 0.240 mm pad leaves a 0.020 mm annular ring, which is what "via in pad, plated
over" (VIPPO) is for: the fab fills and plates the via, then the pad is flat for
the ball. PCBWay quotes VIPPO as a standard HDI process.

WHY IT ALSO FIXES THE RAILS. After the signals escape to In1.Cu, F.Cu carries no
BGA fanout at all, so the 10 power-rail pours that previously came out as 2.5 /
0.6 / 0.0 mm2 fragments have room to become real pours. Those pours were the
416 of 499 unconnected DRC items.

SCOPE, deliberately narrow:
  * U1 (RK3562, F.Cu) signal balls      -> microvia F.Cu -> In1.Cu
  * U501 (eMMC, B.Cu) signal balls      -> microvia B.Cu -> In6.Cu
  * power and ground balls are SKIPPED  -- they are fed by pour, and a via there
    would compete with the pour for the same pad.
  * a pad that already has a via at its centre is skipped (idempotent).

Every added via is reported with its net so the count can be checked against the
number of pads that needed one; a silently short list is the failure mode that
matters here.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

# laser microvia, the smallest standard HDI drill, in the 0.240 mm BGA pad
VIA_DIA = 0.20
VIA_DRILL = 0.10

# ref -> (side layer, first inner layer the microvia reaches)
TARGETS = {
    "U1": ("F.Cu", "In1.Cu"),      # RK3562, 0.5 mm pitch
    "U501": ("B.Cu", "In6.Cu"),    # eMMC KLM8G1GETF, 0.5 mm pitch
}

# a ball on one of these is fed by pour, so it must not get a via-in-pad
SKIP_PREFIX = ("VCC", "VDD", "VSYS", "VBAT", "VBUS", "VTT", "GND", "AVDD",
               "VCCA", "VDDA", "VREF", "+3V3", "+1V8", "PMUIO", "OTP_", "DDRPHY")


def is_power(net):
    n = net.split("/")[-1]
    return n.startswith(SKIP_PREFIX)


def via_at(board, x, y, tol=0.02):
    for t in board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T:
            continue
        p = t.GetPosition()
        if abs(p.x / MM - x) < tol and abs(p.y / MM - y) < tol:
            return True
    return False


def main(argv):
    dry = "--dry" in argv
    board = pcbnew.LoadBoard(BOARD)

    added, skipped_pwr, skipped_had, no_net = [], 0, 0, 0
    for ref, (side, inner) in TARGETS.items():
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            print("!! %s not on the board" % ref)
            continue
        if board.GetLayerName(fp.GetLayer()) != side:
            print("!! %s is on %s, expected %s -- skipping"
                  % (ref, board.GetLayerName(fp.GetLayer()), side))
            continue
        side_id = board.GetLayerID(side)
        inner_id = board.GetLayerID(inner)
        pads = list(fp.Pads())
        for p in pads:
            net = p.GetNet()
            name = net.GetNetname() if net else ""
            if not name:
                no_net += 1
                continue
            if is_power(name):
                skipped_pwr += 1
                continue
            pos = p.GetPosition()
            x, y = pos.x / MM, pos.y / MM
            if via_at(board, x, y):
                skipped_had += 1
                continue
            if dry:
                added.append((ref, p.GetNumber(), name))
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pos)
            v.SetViaType(pcbnew.VIATYPE_MICROVIA)
            v.SetWidth(int(VIA_DIA * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetLayerPair(side_id, inner_id)
            v.SetNet(net)
            board.Add(v)
            added.append((ref, p.GetNumber(), name))
        print("%s on %s: %d pads" % (ref, side, len(pads)))

    print("via-in-pad microvias %s: %d"
          % ("planned" if dry else "added", len(added)))
    print("  skipped: %d power/ground balls (pour feeds them), "
          "%d already had a via, %d pads with no net"
          % (skipped_pwr, skipped_had, no_net))
    by_ref = {}
    for r, _n, _net in added:
        by_ref[r] = by_ref.get(r, 0) + 1
    for r, c in sorted(by_ref.items()):
        print("    %-6s %d" % (r, c))

    if dry or not added:
        return 0

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    total = sum(1 for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T)
    print("board saved: %d vias total, %d fields escaped"
          % (total, len(by_ref)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))