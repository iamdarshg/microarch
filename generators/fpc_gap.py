"""Can a lane leave the FPC finger field on an inner layer at all?

Measures the actual gap between neighbouring pads of J901 (30P) and J1001 (22P)
and compares it with what a track or a via needs.  This is the arithmetic that
decides whether the lane gap is a router limitation or a geometry one.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -u -X utf8 generators\\fpc_gap.py
"""
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
MM = 1e6


def main():
    b = pcbnew.LoadBoard(BOARD)
    want = {"J901": "DSI 30P", "J1001": "CSI 22P", "J1201": "PCIe 40P"}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref not in want:
            continue
        pads = [p for p in fp.Pads()]
        rows = {}
        for p in pads:
            pos = p.GetPosition()
            bb = p.GetBoundingBox()
            rows.setdefault(round(pos.y / MM, 3), []).append(
                (pos.x / MM, bb.GetWidth() / MM, bb.GetHeight() / MM, p.GetNumber()))
        print(f"\n{ref}  ({want[ref]})  {len(pads)} pads")
        for y in sorted(rows):
            r = sorted(rows[y])
            if len(r) < 3:
                continue
            print(f"  row y={y}: {len(r)} pads, pad w={r[0][1]:.3f} h={r[0][2]:.3f}")
            gaps = [round(r[k + 1][0] - r[k][0] - (r[k][1] + r[k + 1][1]) / 2.0, 3)
                    for k in range(len(r) - 1)]
            if gaps:
                print(f"    pitch {round(r[1][0]-r[0][0],3)} mm, "
                      f"copper gap min {min(gaps):.3f} max {max(gaps):.3f} mm")
            print(f"    track 0.12 needs {0.12 + 2*0.10:.2f} mm  -> "
                  f"{'FITS' if min(gaps) >= 0.32 else 'does NOT fit'}")
            print(f"    via 0.20 needs {0.20 + 2*0.10:.2f} mm    -> "
                  f"{'FITS' if min(gaps) >= 0.40 else 'does NOT fit'}")

    # how far the existing stubs already reach away from the connector
    print("\nstub reach on the lane nets (F.Cu, from the connector pad):")
    names = {c: n.GetNetname() for c, n in b.GetNetsByNetcode().items()}
    reach = {}
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        nm = names.get(t.GetNetCode(), "")
        if not (nm.startswith("DSI_") or nm.startswith("CSI_")):
            continue
        s, e = t.GetStart(), t.GetEnd()
        L = t.GetLength() / MM
        reach[nm] = reach.get(nm, 0.0) + L
    for nm in sorted(reach):
        print(f"  {nm:<11} {reach[nm]:.2f} mm of F.Cu track")


if __name__ == "__main__":
    main()