"""What blocks the GND spine tail at x=228.6 on sheet 02?"""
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
                paper="A2", root_uuid=K.uid("dbgroot3"))
    S = Sheet(sch, "small-board")
    part = Part(S, DDR, "U201", "MT41K512M16VRP", 260.0, 110.0,
                footprint=DDR_FP)
    netmap = nets.ddr_device_nets(0)
    vdd, gnd = [], []
    for num in part.pins:
        sig = ddr_ballmap.BALLS[num[0]][int(num[1:])]
        n = netmap.get(sig)
        if n == "VCC_DDR":
            vdd.append(num)
        elif n == "GND":
            gnd.append(num)
    print("vdd", len(vdd), "gnd", len(gnd))

    segs_before = len(sch._segs)
    part.spine(vdd, "VCC_DDR", dist=6.35)
    print("after vCC spine, segs", len(sch._segs))
    for s in sch._segs[segs_before:]:
        print("   ", s)

    sx = 228.60
    for ty in (133.35, 130.81):
        ex = 226.06
        hits = [(a, b, c, d, n) for a, b, c, d, n in sch._segs
                if n != "GND" and K.seg_intersect((sx, ty, ex, ty), (a, b, c, d))]
        print("tail y=%.2f hits %s" % (ty, hits))


if __name__ == "__main__":
    main()
