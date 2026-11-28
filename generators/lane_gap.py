"""Where exactly do the incomplete MIPI lane halves stop?

For each lane net: the two pads, any track endpoints, any vias, and the distance
the copper actually covers. Written before routing so the fix targets the real
gap instead of re-running a general router and hoping.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\lane_gap.py
"""
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
MM = 1e6

LANES = [
    "DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
    "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN",
    "CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N", "CSI_D2P", "CSI_D2N",
    "CSI_D3P", "CSI_D3N", "CSI_CLK0P", "CSI_CLK0N",
]


def main():
    b = pcbnew.LoadBoard(BOARD)
    names = {c: n.GetNetname() for c, n in b.GetNetsByNetcode().items()}

    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            nm = p.GetNetname()
            if nm in LANES:
                pos = p.GetPosition()
                bb = p.GetBoundingBox()
                pads.setdefault(nm, []).append(
                    (fp.GetReference(), p.GetNumber(), pos.x / MM, pos.y / MM,
                     p.GetLayer(), bb.GetWidth() / MM, bb.GetHeight() / MM))

    seg = {}
    via = {}
    for t in b.GetTracks():
        nm = names.get(t.GetNetCode(), "")
        if nm not in LANES:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            w = t.GetWidth(ls[0]) if ls else 0
            via.setdefault(nm, []).append(
                (t.GetPosition().x / MM, t.GetPosition().y / MM, w / MM,
                 pcbnew.LayerName(ls[0]), pcbnew.LayerName(ls[-1])))
        else:
            s, e = t.GetStart(), t.GetEnd()
            seg.setdefault(nm, []).append(
                (s.x / MM, s.y / MM, e.x / MM, e.y / MM,
                 pcbnew.LayerName(t.GetLayer()), t.GetWidth() / MM))

    for nm in LANES:
        pl = pads.get(nm, [])
        ss = seg.get(nm, [])
        print(f"\n{nm}")
        for (ref, num, x, y, lay, w, h) in pl:
            print(f"  pad  {ref}.{num:<3} ({x:7.3f},{y:7.3f}) "
                  f"{pcbnew.LayerName(lay):<6} {w:.3f}x{h:.3f}")
        for s in ss:
            print(f"  trk  ({s[0]:7.3f},{s[1]:7.3f})->({s[2]:7.3f},{s[3]:7.3f}) "
                  f"{s[4]:<6} w={s[5]:.3f}")
        for v in via.get(nm, []):
            print(f"  via  ({v[0]:7.3f},{v[1]:7.3f}) d={v[2]:.3f} {v[3]}->{v[4]}")
        if len(pl) == 2 and ss:
            d = ((pl[0][2] - pl[1][2]) ** 2 + (pl[0][3] - pl[1][3]) ** 2) ** 0.5
            print(f"  pad centre distance: {d:.3f} mm, copper segs: {len(ss)}")


if __name__ == "__main__":
    main()