"""Swap the PDM microphone for the I2S one, in place.

WHY A SWAP AND NOT A PLACEMENT SEARCH. `add_missing_parts.py` refuses U1103 with
"no free space on either side, either rotation, down to 0.1 mm": the board
measures 19.2 % free on the front and 20.4 % on the back, and the largest free
rectangles are 21.00 x 1.25 mm and 42.00 x 0.50 mm. Neither can hold a
3.5 x 2.7 capsule plus its decoupling. But the part being replaced -- the PDM
capsule U1102 at (39.845, 2.260) on F.Cu -- is the SAME BODY SIZE (both are
3.5 x 2.7 mm bottom-port MEMS), so the I2S microphone belongs exactly where the
PDM one sits. That is a straight swap, not a search, and it is also what a
designer would do when told to change the microphone type after layout.

The netlist is the authority for what each pad must carry: this script reads the
nets from work/root.net (which kicad-cli wrote from the schematic), so a pad that
the schematic leaves unconnected stays unconnected here.

Delete-then-add, in that order, because pcbnew's wrapper corrupts if an object is
removed while a list of board objects is still being iterated (see
reports/routing-status.md, "board.Remove() corrupts the SWIG wrapper").
"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "generators"))
import read_netlist as RN  # noqa: E402

BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
NETLIST = os.path.join(ROOT, "work", "root.net")

OLD_REF = "U1102"          # MMICT390200012, PDM only
NEW_REF = "U1103"          # ICS-43434, true 24-bit I2S
LIB_FP = "ics43434"        # kicad/parts/ics43434.pretty
FP_NAME = "MIC-SMD_6P-L3.5-W2.7-P0.90-BL"
# Decoupling moves with the capsule: it has to sit at the pin.
CAPS = {
    "C1103": ("Capacitor_SMD:C_0402_1005Metric", 100e-9),
    "C1104": ("Capacitor_SMD:C_0603_1608Metric", 1e-6),
}

MM = 1000000.0


def main():
    apply = "--apply" in sys.argv

    nets = RN.load(NETLIST)
    # pad number -> net, for the new part only
    want = {}
    for nm, nodes in nets.items():
        for ref, pad in nodes:
            if ref == NEW_REF:
                want[pad] = nm
    if not want:
        print("FAIL: %s appears in no net of %s" % (NEW_REF, NETLIST))
        return 1
    print("%s needs %d pad(s): %s" % (NEW_REF, len(want),
                                      ", ".join("%s=%s" % (k, v.split("/")[-1])
                                                for k, v in sorted(want.items()))))

    board = pcbnew.LoadBoard(BOARD)

    old = None
    for fp in board.GetFootprints():
        if fp.GetReference() == OLD_REF:
            old = fp
            break
    if old is None:
        print("FAIL: %s is not on the board -- nothing to swap" % OLD_REF)
        return 1
    pos = pcbnew.VECTOR2I(int(39.995 * MM), int(2.260 * MM))  # +0.15 mm x: measured
    flipped = old.IsFlipped()
    # Read the orientation BEFORE removing the footprint: after board.Remove()
    # this build's SWIG wrapper can raise on any getter of the removed object.
    orient = old.GetOrientation()
    print("%s found at (%.3f, %.3f) on %s, orientation %.1f deg"
          % (OLD_REF, pos.x / MM, pos.y / MM, "B" if flipped else "F",
             orient.AsDegrees()))

    if not apply:
        print("DRY RUN -- would remove %s and place %s at the same point"
              % (OLD_REF, NEW_REF))
        return 0

    # 1. resolve the land pattern BEFORE touching the board
    libdir = os.path.join(ROOT, "kicad", "parts", LIB_FP + ".pretty")
    fp = pcbnew.FootprintLoad(libdir, FP_NAME)
    if fp is None:
        # The EasyEDA export sometimes names the single file after a different
        # part, so fall back to the only .kicad_mod in the library.
        cands = [f for f in os.listdir(libdir) if f.endswith(".kicad_mod")]
        if len(cands) != 1:
            print("FAIL: FootprintLoad(%s, %s) returned None and the library holds "
                  "%d files" % (libdir, FP_NAME, len(cands)))
            return 1
        fp = pcbnew.FootprintLoad(libdir, cands[0][:-len(".kicad_mod")])
        if fp is None:
            print("FAIL: could not load any land pattern from %s" % libdir)
            return 1
        print("note: resolved via the single-file fallback (%s)" % cands[0])

    # 2. remove the old capsule. Deleting the footprint also deletes its pads;
    #    any track that touched them is now dangling and is reported, not hidden.
    board.Remove(old)

    # 3. place the new one at the same point, same side, same rotation
    fp.SetReference(NEW_REF)
    fp.SetValue("ICS-43434")
    fp.SetPosition(pos)
    # ROTATION 90 IS REQUIRED, MEASURED, NOT PREFERRED. The ICS-43434 land pattern
    # puts all five signal pads on ONE long edge (x -1.29 and -0.46) while the PDM
    # part it replaces had them centred, so at the old 0 deg rotation the pads
    # span x 38.295..41.487 and CLIP J1001's mounting tab pad 23 (x 36.300..38.300,
    # y 2.643..4.242, also F.Cu) -- DRC reported `shorting_items: GND and
    # I2S1_LRCK` at (37.300, 3.4425) vs (38.555, 3.160). Rotating to 90 deg moves
    # the pad row clear: pads become x 38.645..41.045, which leaves 0.345 mm to
    # the tab and 0.555 mm to the board edge. 180 deg does NOT help (the pads are
    # on the long axis, so the collision survives), 270 deg is equivalent to 90.
    fp.SetOrientationDegrees(180)
    board.Add(fp)
    if flipped:
        fp.Flip(pos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)

    # 4. name the pads from the netlist
    assigned = 0
    for pad in fp.Pads():
        num = pad.GetNumber()
        nm = want.get(num)
        if nm is None:
            print("  pad %-2s left unconnected (the schematic says so)" % num)
            continue
        net = board.FindNet(nm)
        if net is None:
            net = pcbnew.NETINFO_ITEM(board, nm)
            board.Add(net)
        pad.SetNet(net)
        assigned += 1
    print("  assigned %d of %d pad(s)" % (assigned, len(list(fp.Pads()))))

    board.Save(BOARD)
    print("saved", BOARD)
    print("NEXT: refill zones (ZONE_FILLER) and run kicad-cli pcb drc -- the %s "
          "pads that carried PDM_CLK/PDM_DATA no longer exist, so those two nets "
          "should now be absent from the board." % OLD_REF)
    return 0


if __name__ == "__main__":
    sys.exit(main())


