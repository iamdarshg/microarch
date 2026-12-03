"""Why do J401's shield pads still short to back-side passives?

The refiner's far-side test only runs when the two COURTYARDS overlap. That gate
is a proxy for "could these two parts touch", and a proxy is exactly the kind of
assumption that has been wrong four times already. This prints the real boxes so
the gate can be judged against copper instead of assumed correct.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pcbnew

import netlist
import make_pcb
import placement as P
import refine as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = 1000000.0

PAIRS = [("J401", "C113"), ("J401", "C116"), ("J401", "C133"),
         ("J401", "R611"), ("J401", "C328"), ("J401", "C1102"),
         ("J401", "C1103"), ("J401", "C420")]


def main():
    b = pcbnew.LoadBoard(os.path.join(ROOT, sys.argv[1]
                                      if len(sys.argv) > 1
                                      else r"work\floor6.kicad_pcb"))
    pos = {}
    for f in b.GetFootprints():
        p = f.GetPosition()
        pos[f.GetReference()] = (p.x / MM, p.y / MM,
                                 0, "B" if f.IsFlipped() else "F")
    for a, z in PAIRS:
        if a not in pos or z not in pos:
            print("missing %s/%s" % (a, z))
            continue
        fa = b.FindFootprintByReference(a)
        fz = b.FindFootprintByReference(z)
        ca = fa.GetCourtyard(pcbnew.F_CrtYd if not fa.IsFlipped()
                             else pcbnew.B_CrtYd).BBox()
        cz = fz.GetCourtyard(pcbnew.F_CrtYd if not fz.IsFlipped()
                             else pcbnew.B_CrtYd).BBox()
        # Pad COPPER boxes, which is what actually shorts.
        pa = [(p.GetBoundingBox().GetLeft() / MM, p.GetBoundingBox().GetTop() / MM,
               p.GetBoundingBox().GetRight() / MM, p.GetBoundingBox().GetBottom() / MM)
              for p in fa.Pads()]
        pz = [(p.GetBoundingBox().GetLeft() / MM, p.GetBoundingBox().GetTop() / MM,
               p.GetBoundingBox().GetRight() / MM, p.GetBoundingBox().GetBottom() / MM)
              for p in fz.Pads()]

        def hit(x, y):
            return not (x[2] <= y[0] or y[2] <= x[0] or
                        x[3] <= y[1] or y[3] <= x[1])

        cq = hit((ca.GetLeft() / MM, ca.GetTop() / MM, ca.GetRight() / MM,
                  ca.GetBottom() / MM),
                 (cz.GetLeft() / MM, cz.GetTop() / MM, cz.GetRight() / MM,
                  cz.GetBottom() / MM))
        npads = sum(1 for x in pa for y in pz if hit(x, y))
        both = sum(1 for x in pa for y in pz
                   if hit(x, y) and x[0] < 0)  # x[0]<0: local, meaningless
        print("%-6s %s  %-6s %s  courtyard-overlap %-5s  touching pad pairs %d"
              % (a, pos[a][3], z, pos[z][3], cq, npads))


if __name__ == "__main__":
    main()
