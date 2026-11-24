r"""Is a VCC_DDR pin collinear with a GND pin on the same edge of a DRAM?

Two pins of different nets on the same row of the same edge means both
horizontal taps run along the same y, so they overlap whatever the spine
distance is. Measure before choosing a fix.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kicad_sch as K
import libs  # noqa: F401
import nets
import ddr_ballmap
from ic_sheet import Part
from sch_idioms import Sheet, snap

DDR = "ddr:MT41K512M16VRP"
DDR_FP = "MT41K512M16:FBGA-96_L14.0-W8.0-R16-C6-P0.80-TL"


def main():
    sch = K.Sch("small-board", sheet_path="/dbg.kicad_sch", title="dbg",
                paper="A2", root_uuid=K.uid("dbgroot2"))
    S = Sheet(sch, "small-board")
    part = Part(S, DDR, "U201", "MT41K512M16VRP", 260.0, 110.0,
                footprint=DDR_FP)
    netmap = nets.ddr_device_nets(0)
    rows = {}
    for num in part.pins:
        px, py = part.at(num)
        dx, dy = part.outward(num)
        net = netmap.get(ddr_ballmap.BALLS[num[0]][int(num[1:])], "?")
        if dy == 0:
            rows.setdefault((dx, round(py, 2)), []).append((num, net))
    print("pins grouped by edge and row (only rows with >1 pin shown):")
    bad = 0
    for (dx, y), lst in sorted(rows.items()):
        if len(lst) > 1:
            bad += 1
            print("  edge dx=%+d y=%8.2f -> %s" % (dx, y, lst))
    print("colliding rows:", bad)

    # and the real question: do VCC_DDR and GND share a row on the same edge?
    vcc = [n for n in part.pins
           if netmap.get(ddr_ballmap.BALLS[n[0]][int(n[1:])]) == "VCC_DDR"]
    gnd = [n for n in part.pins
           if netmap.get(ddr_ballmap.BALLS[n[0]][int(n[1:])]) == "GND"]
    print("\nVCC pins with geometry:")
    for n in vcc:
        print("   %-3s at %s outward %s" % (n, part.at(n), part.outward(n)))
    print("\nGND pins with geometry:")
    for n in gnd:
        print("   %-3s at %s outward %s" % (n, part.at(n), part.outward(n)))


if __name__ == "__main__":
    main()
