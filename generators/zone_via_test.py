"""Is a via inside a FOREIGN POUR actually illegal?

`fanout_probe.py` reported 81 of U1's unfanned signal balls as
"illegal: inside foreign pour" and 78 of those blamed DDR_VREF, whose In1.Cu
pour is 515 mm2 and covers most of the ball field. If that verdict is true then
via-in-pad fanout is impossible for two thirds of the SoC. If it is false then
the fanout is available and a large part of the routing wall disappears.

The physics says it should be FALSE. A KiCad zone is a pour that is REFILLED
against the board's copper: after new copper of another net appears, `Fill()`
carves its clearance, so a via legally inside the outline of somebody else's
pour does not touch it. The things that genuinely block a via are other COPPER
OBJECTS -- pads, tracks, existing vias, drilled holes -- because those are fixed
geometry that will not move to accommodate it.

This script decides it by experiment on a copy of the board: add one via at a
ball whose only obstacle is the DDR_VREF pour, refill the zones, and count shorts.
Two outcomes, both informative:

    refill carves the pour, 0 shorts  -> the probe's verdict was wrong, and the
                                         fanout is available; fix the probe
    shorts appear                     -> the pour really does block, and the
                                         recorded limitation stands

Run with KiCad's python:
    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -X utf8 generators\\zone_via_test.py
"""
import os
import shutil
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
WORK = os.path.join(ROOT, "work")
SRC = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
DST = os.path.join(WORK, "zone_via_test.kicad_pcb")
KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"


def main():
    shutil.copyfile(SRC, DST)
    board = pcbnew.LoadBoard(DST)

    # An unfanned U1 signal ball that sits inside the DDR_VREF pour. Found by
    # fanout_probe; re-derived here rather than hard-coded, so the test follows
    # the board instead of a coordinate that will drift.
    in1 = board.GetLayerID("In1.Cu")
    pour = None
    for z in board.Zones():
        if z.GetLayer() == in1 and z.GetNetname() == "DDR_VREF" and z.IsFilled():
            pour = z.GetFilledPolysList(in1)
            break
    if pour is None:
        print("no DDR_VREF pour on In1.Cu - nothing to test")
        return 1

    u1 = [f for f in board.GetFootprints() if f.GetReference() == "U1"][0]
    candidates = []
    for pad in u1.Pads():
        net = pad.GetNet()
        nm = net.GetNetname() if net else ""
        if not nm or nm == "GND" or nm == "DDR_VREF":
            continue
        p = pad.GetPosition()
        x, y = p.x / MM, p.y / MM
        if pour.Contains(pcbnew.VECTOR2I(p.x, p.y)):
            candidates.append((nm, p, net))
    print("signal balls sitting inside the DDR_VREF pour: %d" % len(candidates))
    if not candidates:
        return 1

    ds = board.GetDesignSettings()
    for attr, val in (("m_MicroViasAllowed", True),
                      ("m_MicroViasMinDrill", int(0.10 * MM)),
                      ("m_MicroViasMinSize", int(0.20 * MM))):
        if hasattr(ds, attr):
            setattr(ds, attr, val)

    # Five spread across the field, not five neighbours, so the result is not an
    # artefact of one spot.
    step = max(1, len(candidates) // 5)
    sample = candidates[::step][:5]
    for (nm, pos, net) in sample:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pos)
        v.SetViaType(pcbnew.VIATYPE_MICROVIA)   # must precede SetLayerPair
        v.SetWidth(int(0.20 * MM))
        v.SetDrill(int(0.10 * MM))
        v.SetLayerPair(board.GetLayerID("F.Cu"), board.GetLayerID("In1.Cu"))
        v.SetNet(net)
        board.Add(v)
        print("   via %.3f,%.3f  net %s" % (pos.x / MM, pos.y / MM, nm))

    # Refill so the pour gets its chance to back off. This is the whole question:
    # does Fill() carve around the new vias or leave the copper touching them?
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(DST)
    print("refilled and saved %s" % os.path.basename(DST))

    rpt = os.path.join(WORK, "zone_via_test.rpt")
    subprocess.run([KICAD_CLI, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", rpt, DST], capture_output=True, text=True)
    text = open(rpt, encoding="utf-8", errors="replace").read()
    shorts = text.count("[shorting_items]")
    print("\nDRC on the test copy: shorts = %d" % shorts)
    for line in text.splitlines():
        if "[shorting_items]" in line or "shorting two nets" in line:
            print("   " + line.strip())
    if shorts == 0:
        print("\nVERDICT: a filled zone backs off around a foreign via. The probe's")
        print("'illegal: inside foreign pour' was wrong, and the fanout is available.")
    else:
        print("\nVERDICT: the pour really does block; the recorded limit stands.")
    return 0


if __name__ == "__main__":
    sys.exit(main())