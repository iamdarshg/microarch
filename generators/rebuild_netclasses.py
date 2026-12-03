"""Rebuild every net-class assignment from rules.py, replacing rather than adding.

WHY THIS EXISTS. `apply_rules.py` used `ns.SetNetclassPatternAssignment(name, cls)`
once per net and that call APPENDS. Left alone it is fine, but when a net's class
CHANGES it appends a second assignment and the net ends up in two classes at once.
Measured on this board after USB was split out of MIPI:

    'USB_DP' -> 'MIPI,USB'

and the board then failed DRC against MIPI's 0.10 mm clearance while the copper
was laid at the Default 0.09 mm -- nine "clearance violations" that are a rules
bookkeeping bug, not geometry. `GetNetClassName()` returning a comma-joined string
is the tell.

So: clear every pattern assignment first, then write exactly one per net.
`ClearNetclassPatternAssignments()` is the supported call (the object exposes it
alongside `SetNetclasses`/`RecomputeEffectiveNetclasses` -- note there is no
`BOARD_DESIGN_SETTINGS.GetNetClasses()` in this build, and `NET_SETTINGS()` has no
public constructor, so this must run against a loaded board).
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import rules  # noqa: E402

BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def rebuild(path):
    board = pcbnew.LoadBoard(path)
    ns = board.GetDesignSettings().m_NetSettings
    # GetNetclassPatternAssignments() returns a SwigPyObject that is not
    # iterable in this build (`TypeError: 'SwigPyObject' object is not
    # iterable`), so it cannot be counted -- clear and then verify by reading
    # each net back through GetNetClassName() at the end.
    ns.ClearNetclassPatternAssignments()
    print("cleared existing pattern assignments")

    for name, clr, trk, vd, vdr, _desc in rules.CLASSES:
        nc = pcbnew.NETCLASS(name)
        nc.SetClearance(int(clr * 1e6))
        nc.SetTrackWidth(int(trk * 1e6))
        nc.SetViaDiameter(int(vd * 1e6))
        nc.SetViaDrill(int(vdr * 1e6))
        if name in rules.MICROVIA:
            _md, _mr = rules.MICROVIA[name]
            nc.SetuViaDiameter(int(_md * 1e6))
            nc.SetuViaDrill(int(_mr * 1e6))
        ns.SetNetclass(name, nc)

    n = 0
    for net in board.GetNetsByName().values():
        name = str(net.GetNetname())
        if not name:
            continue
        ns.SetNetclassPatternAssignment(name, rules.class_of(name))
        n += 1
    print("assigned %d net(s)" % n)

    ns.RecomputeEffectiveNetclasses()
    pcbnew.SaveBoard(path, board)

    # read back through the ORIGINAL board handle: a reload would be a second
    # LoadBoard and the counts below must describe what was written
    for probe in ("USB_DP", "USB_DN", "SOC_USB_DP", "DSI_D2N", "GND", "VCC_DDR"):
        ni = board.FindNet(probe)
        print("  %-12s -> %s" % (probe, ni.GetNetClassName() if ni else "absent"))
    return 0


def main(argv):
    path = argv[1] if len(argv) > 1 else BOARD
    return rebuild(path)


if __name__ == "__main__":
    sys.exit(main(sys.argv))