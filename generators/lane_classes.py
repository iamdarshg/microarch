"""Report the netclass and the pad-to-pad geometry of every MIPI lane on the board.

Answers "is DSI actually emitted as a differential pair with controlled
impedance, or just as nets?" from the board file, not from intent.

Run under KiCad python:
    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -X utf8 generators\\lane_classes.py
"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

LANE_RE_PREFIX = ("DSI_D", "DSI_CLK", "CSI_D", "CSI_CLK")


def main():
    b = pcbnew.LoadBoard(BOARD)
    ds = b.GetDesignSettings()
    print("track min width:", ds.m_TrackMinWidth / 1e6, "mm")
    print("track min clearance:", ds.m_MinClearance / 1e6, "mm")
    print()

    names = {}
    for code, net in b.GetNetsByNetcode().items():
        names[code] = net.GetNetname()

    counts = {}
    for code, nm in names.items():
        if any(nm.endswith(p) or p in nm for p in LANE_RE_PREFIX):
            counts[nm] = 0

    rows = []
    for t in b.GetTracks():
        nm = names.get(t.GetNetCode(), "")
        if nm not in counts:
            continue
        counts[nm] += 1
        # PCB_VIA::GetWidth() with NO layer argument trips a MODAL assert
        # (pcb_track.cpp(381)) and the process then hangs forever instead of
        # failing.  A via must be asked per layer; a track takes no argument.
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            w = t.GetWidth(ls[0]) if ls else t.GetDrillValue() * 2
        else:
            ls = list(t.GetLayerSet().Seq())
            w = t.GetWidth()
        rows.append((nm, w / 1e6, t.GetLength() / 1e6,
                     pcbnew.LayerName(ls[0]) if ls else "?"))

    classes = {}
    for code, net in b.GetNetsByNetcode().items():
        nm = net.GetNetname()
        if nm in counts:
            try:
                classes[nm] = net.GetNetClassName()
            except Exception:
                classes[nm] = "?"

    print(f"{'net':<12} {'class':<10} {'objs':>5} {'widths':<18} {'len mm':<10} layer")
    for nm in sorted(counts):
        mine = [r for r in rows if r[0] == nm]
        widths = sorted({round(r[1], 3) for r in mine})
        length = sum(r[2] for r in mine)
        layer = mine[0][3] if mine else "-"
        print(f"{nm:<12} {classes.get(nm,'-'):<10} {counts[nm]:>5} {str(widths):<18} "
              f"{length:<10.3f} {layer}")

    routed = [n for n in counts if counts[n] > 0]
    unrouted = [n for n in counts if counts[n] == 0]
    print()
    print(f"lane nets with copper: {len(routed)} / {len(counts)}")
    if unrouted:
        print("lane nets with NO copper:")
        for n in sorted(unrouted):
            print("  ", n)


if __name__ == "__main__":
    main()