"""What via classes does the board offer a router, and are they buildable?

copperline produced 1335 vias of 0.100 mm drill spanning F.Cu..B.Cu. On a
1.60 mm board that is a 16:1 aspect ratio, which no fabricator will make. Before
blaming the router, read the via list it was given: `ExportSpecctraDSN` writes
whatever is in the board's design settings, so a bad default here becomes every
via in the output.

Also prints the layer stackup thicknesses so the aspect ratio is arithmetic
rather than an assumption.
"""
import sys

import pcbnew

COPPER = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"]


def main(path):
    board = pcbnew.LoadBoard(path)
    ds = board.GetDesignSettings()

    print("=== via classes in the design settings ===")
    try:
        seen = False
        for key in ("m_ViasDimensionsList",):
            v = getattr(ds, key, None)
            if v is None:
                continue
            for item in v:
                seen = True
                print("  drill %.3f  width %.3f"
                      % (item.m_Diameter / 1e6, item.m_Drill / 1e6))
        if not seen:
            print("  (empty)")
    except Exception as exc:                      # noqa: BLE001
        print("  unreadable: %s" % exc)

    print()
    print("=== track widths offered ===")
    try:
        for item in ds.m_TrackWidthList:
            print("  %.3f" % (item / 1e6))
    except Exception as exc:                      # noqa: BLE001
        print("  unreadable: %s" % exc)

    print()
    print("=== stackup ===")
    print("  board thickness %.3f mm" % (ds.GetBoardThickness() / 1e6))
    try:
        sd = ds.GetStackupDescriptor()
        if sd is not None:
            total = 0.0
            for item in sd.GetList():
                nm = item.GetLayerName()
                th = item.GetThickness()
                if nm:
                    print("  %-10s %8.4f mm  %s"
                          % (nm, th / 1e6, item.GetTypeName()))
                    total += th / 1e6
            print("  summed 1-copper-thickness-way: %.4f mm" % total)
    except Exception as exc:                      # noqa: BLE001
        print("  unreadable: %s" % exc)

    # The aspect ratio for a through via is the whole board thickness, so state
    # that number next to the drill rather than leaving it implicit.
    print()
    print("=== what a through via actually costs ===")
    thick = ds.GetBoardThickness() / 1e6
    for drill in (0.100, 0.150, 0.200, 0.250, 0.300):
        print("  drill %.3f mm through %.2f mm = %.1f:1 aspect"
              % (drill, thick, thick / drill))
    print("  cited ceiling is 16:1 mechanical (JLCPCB HDI FAQ Q6); 8:1 is the standard tier;")
    print("  laser microvias are limited to roughly one dielectric layer deep.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))