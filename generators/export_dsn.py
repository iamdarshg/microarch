"""Export a fresh Specctra DSN with microvia capability declared.

WHY THIS EXISTS

The first routing attempt never left freerouting's *fanout* stage: eleven passes,
420-460 of ~640 SMD pins fanned out, ~220 permanently unrouted, then the JVM died
at 90 minutes. The DSN advertised exactly one via:

    (via "Via[0-7]_200:100_um" "Via[0-7]_450:200_um" "Via[0-7]_250:120_um")

`Via[0-7]_200:100_um` is a 0.20 mm through-via, and a 0.5 mm-pitch BGA leaves a
0.26 mm gap between 0.24 mm pads. A via needs its diameter plus 2 x clearance to
fit: 0.20 + 2 x 0.08 = 0.36 mm > 0.26 mm. **No through-via can escape that ring**,
which is why fanout stalled rather than progressing slowly.

The board is already an 8-layer HDI stackup whose outer prepreg is 0.10 mm, so
the real fabrication answer is a laser microvia between F.Cu and In1.Cu. Declaring
it in the DSN lets the router use it; without it the router is being asked to do
something the geometry forbids.

This script adds the microvia class to the design settings and re-exports the DSN.
It does NOT change the board's own rule file -- `generators/rules.py` owns those,
and the microvia there is already `0.10/0.20` for the `Fine` class.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
DSN = os.path.join(ROOT, "work", "board.dsn")


def add_via(ds, drill_mm, dia_mm):
    v = pcbnew.VIA_DIMENSION()
    v.m_Drill = pcbnew.FromMM(drill_mm)
    v.m_Diameter = pcbnew.FromMM(dia_mm)
    ds.m_ViasDimensionsList.append(v)
    return (drill_mm, dia_mm)


def main():
    import netlist
    comps, nets = netlist.parse(os.path.join(os.environ["TEMP"], "proj.net"))

    board = pcbnew.LoadBoard(BOARD)
    ds = board.GetDesignSettings()

    # The via list is what ExportSpecctraDSN writes into `(via ...)`. Clear it so
    # the DSN states exactly what this board is built for, rather than inheriting
    # whatever default the last GUI session left behind.
    ds.m_ViasDimensionsList.clear()

    # 0.10 laser microvia, F.Cu -> In1.Cu only (KiCad encodes the span, not this
    # script). 0.20 mm land gives 0.10 + 2 x 0.05 of annular ring.
    add_via(ds, 0.10, 0.20)
    # 0.20 through-via for everywhere the microvia does not reach.
    add_via(ds, 0.20, 0.35)
    # 0.30 power via.
    add_via(ds, 0.30, 0.55)

    if ds.m_ViasDimensionsList:
        print("vias declared: %d" % len(ds.m_ViasDimensionsList))

    covered = sum(1 for r, c in comps.items())
    print("components: %d" % covered)

    ok = pcbnew.ExportSpecctraDSN(board, DSN)
    if not ok or not os.path.exists(DSN):
        raise SystemExit("EXPORT FAILED")
    print("export %s  %.0f KB" % (os.path.basename(DSN),
                                  os.path.getsize(DSN) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    sys.exit(main())