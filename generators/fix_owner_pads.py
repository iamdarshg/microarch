"""Fix the two footprint-class DRC defects on the owner's placement.

Both are pad defects inside vendor footprints, not placement errors:
  * J401 shell pegs are unnumbered plated pads with pad == drill, so KiCad
    reports "PTH pad hole leaves no copper" plus a negative annular ring, and
    since they carry no net they also collide with J1201's GND lug.
  * U203/U301 thermal vias are unnumbered plated pads sitting inside the
    exposed pad; being netless they generate internal clearance rows, and their
    oval size gives a 0.047 mm ring against a 0.100 mm board minimum.

Fix: give every such pad the net already carried by its footprint's ground pad
(so same-net contact is legal), make it round and size it to drill + 2*0.125 mm
so the ring clears the 0.100 mm minimum. Idempotent: a pad already at the
target size and net is skipped.
"""
import sys
from pathlib import Path
import pcbnew as k

SRC, DST = map(Path, sys.argv[1:3])
assert SRC != DST and not DST.exists(), "in place edit refused"
b = k.LoadBoard(str(SRC))
RING_MM = 0.125
EARTH = ("GND", "/GND", "GNDA", "AGND")

fixed = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref not in ("J401", "U203", "U301"):
        continue
    pads = list(fp.Pads())
    # the ground reference of this footprint: the numbered pad whose net is GND,
    # preferring the large exposed pad (never the tiny thermal via itself).
    earth = None
    for p in pads:
        if p.GetNumber() and p.GetNetname() in EARTH:
            if earth is None or p.GetSizeX() > earth.GetSizeX():
                earth = p
    if earth is None:
        print("SKIP %s: no numbered GND pad to borrow a net from" % ref)
        continue
    code = earth.GetNetCode()
    for p in pads:
        if p.GetNumber():
            continue                      # keep numbered signal pads untouched
        drill = p.GetDrillSizeX()
        if not drill:
            continue                      # nothing drilled, nothing to fix
        want = int(drill + 2 * RING_MM * k.FromMM(1.0))
        if p.GetNetCode() != code:
            p.SetNet(b.FindNet(code))
        if p.GetShape() != k.PAD_SHAPE_CIRCLE or abs(p.GetSizeX() - want) > 1000 or abs(p.GetSizeY() - want) > 1000:
            p.SetShape(k.PAD_SHAPE_CIRCLE)
            p.SetSize(k.VECTOR2I(want, want))
        fixed.append((ref, k.ToMM(drill), k.ToMM(p.GetSizeX()), p.GetNetname()))

assert fixed, "no thermal/shield pad matched: refusing to save an unchanged board"
print("fixed pads:", len(fixed))
for row in sorted(set(fixed)):
    print("  %-4s drill %.3f pad %.3f net %s" % row)
k.SaveBoard(str(DST), b)
c = k.LoadBoard(str(DST))
bad = [p for fp in c.GetFootprints() if fp.GetReference() in ("J401", "U203", "U301")
       for p in fp.Pads() if not p.GetNumber() and p.GetDrillSizeX()
       and (p.GetNetCode() == 0 or p.GetSizeX() - p.GetDrillSizeX() < int(2 * 0.100 * 1e6))]
print("reloaded, pads still failing the ring/net test:", len(bad))
assert not bad, "fix did not survive the round trip"