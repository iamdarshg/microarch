"""Separate real track copper from fanout vias on the MIPI lanes, and check
pair length matching.

A via reports GetLength() == 0, so counting objects told us nothing: a net with
one via and no track looked "routed".  This reports track-only length.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\lane_drc.py
"""
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")

PAIRS = [
    ("DSI", "DSI_D0P", "DSI_D0N"), ("DSI", "DSI_D1P", "DSI_D1N"),
    ("DSI", "DSI_D2P", "DSI_D2N"), ("DSI", "DSI_D3P", "DSI_D3N"),
    ("DSI", "DSI_CLKP", "DSI_CLKN"),
    ("CSI", "CSI_D0P", "CSI_D0N"), ("CSI", "CSI_D1P", "CSI_D1N"),
    ("CSI", "CSI_D2P", "CSI_D2N"), ("CSI", "CSI_D3P", "CSI_D3N"),
    ("CSI", "CSI_CLK0P", "CSI_CLK0N"),
]


def main():
    b = pcbnew.LoadBoard(BOARD)
    names = {c: n.GetNetname() for c, n in b.GetNetsByNetcode().items()}

    segs = {}   # net -> [(length_mm, width_mm)]
    vias = {}   # net -> count
    for t in b.GetTracks():
        nm = names.get(t.GetNetCode(), "")
        if t.Type() == pcbnew.PCB_VIA_T:
            vias[nm] = vias.get(nm, 0) + 1
        else:
            segs.setdefault(nm, []).append((t.GetLength() / 1e6, t.GetWidth() / 1e6))

    print(f"{'pair':<12} {'P trk mm':>9} {'N trk mm':>9} {'skew':>8} "
          f"{'P vias':>7} {'N vias':>7} {'widths':<16} state")
    for bus, p, n in PAIRS:
        lp = sum(s[0] for s in segs.get(p, []))
        ln = sum(s[0] for s in segs.get(n, []))
        vp, vn = vias.get(p, 0), vias.get(n, 0)
        ws = sorted({round(s[1], 3) for s in segs.get(p, []) + segs.get(n, [])})
        # A pair counts as routed end-to-end only when both sides carry real
        # copper; a lone via is a fanout, not a route.
        state = "routed" if (lp > 0.5 and ln > 0.5) else "FANOUT ONLY"
        print(f"{p.replace('DSI_','').replace('CSI_',''):<12} {lp:>9.3f} {ln:>9.3f} "
              f"{abs(lp - ln):>8.3f} {vp:>7} {vn:>7} {str(ws):<16} {state}")

    print()
    for bus in ("DSI", "CSI"):
        routed = sum(
            1 for _, p, n in PAIRS
            if _.startswith(bus) and bus in p
            and sum(s[0] for s in segs.get(p, [])) > 0.5
            and sum(s[0] for s in segs.get(n, [])) > 0.5
        )
        total = sum(1 for _, p, n in PAIRS if bus in p)
        print(f"{bus}: {routed} of {total} pairs have copper on BOTH sides")

    # Netclass check: a lane is only impedance-controlled if it is in MIPI/USB,
    # not in Default.
    bad = []
    for _, p, n in PAIRS:
        for nm in (p, n):
            for c, net in b.GetNetsByNetcode().items():
                if net.GetNetname() == nm and net.GetNetClassName() == "Default":
                    bad.append(nm)
    print(f"lane nets left in the Default class: {len(bad)}")
    for nm in sorted(set(bad)):
        print("  ", nm)


if __name__ == "__main__":
    main()