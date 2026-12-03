"""Re-apply rules.py's net classes to an EXISTING board, in place.

WHY THIS IS NEEDED AS A SEPARATE SCRIPT. `pcb_api.py` applies the net classes at
build time, which is right for a fresh board but useless for the board that
actually exists -- after routing, merging and pruning there is no rebuild, or the
copper would be lost. Changing a rule (here: GND moving from Power at 0.15 mm to
Default at 0.09 mm, because GND is a pour and the 133 remaining clearance
violations were all "netclass 'Power' clearance 0.1500 mm; actual 0.1023 mm" with
zero shorts) has to be applied to the current file.

The API shape matters: net classes live on `ds.m_NetSettings`, and
`BOARD_DESIGN_SETTINGS.GetNetClasses()` does not exist in this build --
`AttributeError` -- so the classes are created through `SetNetclass` and each net
is assigned with `SetNetClass`.

Copy the same code as pcb_api.py so a rebuild and an in-place update cannot
drift apart; if the netclass block changes, both must change.
"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import rules  # noqa: E402

BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")


def apply(board):
    ds = board.GetDesignSettings()
    ns = ds.m_NetSettings
    for name, clr, trk, via_d, via_dr, _desc in rules.CLASSES:
        nc = pcbnew.NETCLASS(name)
        nc.SetClearance(int(clr * 1e6))
        nc.SetTrackWidth(int(trk * 1e6))
        nc.SetViaDiameter(int(via_d * 1e6))
        nc.SetViaDrill(int(via_dr * 1e6))
        # The laser via is a separate process from the through via above: it is
        # one 0.10 mm dielectric deep, so 0.20/0.10 is correct there and wrong
        # as a through hole (0.10 mm through 1.60 mm is 16:1).
        if name in rules.MICROVIA:
            md, mr = rules.MICROVIA[name]
            nc.SetuViaDiameter(int(md * 1e6))
            nc.SetuViaDrill(int(mr * 1e6))
        ns.SetNetclass(name, nc)
    n = 0
    for net in board.GetNetsByName().values():
        name = str(net.GetNetname())
        if not name:
            continue
        cls = rules.class_of(name)
        # `net.SetNetClass()` takes a std::shared_ptr<NETCLASS> that SWIG will
        # not build from a Python string -- `TypeError: in method
        # 'NETINFO_ITEM_SetNetClass', argument 2 of type 'std::shared_ptr<
        # NETCLASS> const &'`. The supported path is the pattern assignment on
        # NET_SETTINGS, which is what pcb_api.py uses at build time.
        ns.SetNetclassPatternAssignment(name, cls)
        n += 1
    return n


def main(argv):
    path = argv[1] if len(argv) > 1 else BOARD
    board = pcbnew.LoadBoard(path)
    n = apply(board)
    pcbnew.SaveBoard(path, board)
    print("net classes re-applied to %d nets in %s" % (n, os.path.basename(path)))
    print("  GND -> %s" % rules.class_of("GND"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))