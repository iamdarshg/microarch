"""Fan out the RK3562 signal balls that currently have no escape.

WHY THIS IS THE UNLOCK
----------------------
Measured on the board before this ran: of U1's 478 balls, 103 signal balls had a
via within 0.60 mm and 208 had none. `generators/gap_cause.py` then showed the
consequence directly - of the 81 fully-open two-pad nets, 59 are routable on an
EMPTY board and only 42 are routable on this one, and 57 of the 81 have a U1 end.
The wall is not the copper, it is the LAND PATTERN: 0.50 mm pitch with 0.250 mm
pads leaves a 0.25 mm gap and a 0.20 mm track needs 0.378 mm, so nothing can pass
between two balls. Via-in-pad is the only escape, which `docs/fab-notes.md`
already specifies and the stackup already supports.

THE FALSE VERDICT THAT HID THIS
-------------------------------
The first eligibility probe said only 31 of 223 balls could take a via, blaming
"inside foreign pour" for 81 of them (78 blamed on DDR_VREF's 515 mm2 In1.Cu
pour). That is wrong, and `generators/zone_via_test.py` proved it: five vias whose
only obstacle was that pour, then `ZONE_FILLER.Fill()`, then DRC ->
`shorts = 0`, because a zone is REFILLED against the copper and carves clearance
around a foreign net. Only fixed geometry blocks a via: pads, tracks, existing
vias, drilled holes. With the pour test removed, 110 of 223 balls qualify.

WHAT THIS SCRIPT DOES, AND WHAT IT DELIBERATELY DOES NOT
--------------------------------------------------------
For each unfanned signal ball whose In1.Cu landing spot is clear of fixed copper,
place a 0.20 mm / 0.10 mm laser microvia INSIDE the pad, spanning F.Cu -> In1.Cu
(B.Cu -> In6.Cu for a back-side part). Then REFILL every zone, because the pour
must back off before the file is consistent, and a stale fill is a short waiting
in the Gerbers.

It does NOT touch GND balls: the GND pour on the part's own face already reaches
them, and a microvia from a GND ball would land on In1.Cu, which carries no GND
plane - that is the `[via_dangling]: Micro Via [GND] on F.Cu - In1.Cu` defect this
project already shipped 199 of once.

The via is a real board object, so DRC and the drill files contain it and the
count is auditable - unlike an injected DSN padstack, which would let the router
propose routes the board never had.

Run with KiCad's python:
    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" -X utf8 generators\\fanout_u1.py [--apply]
"""
import collections
import os
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
WORK = os.path.join(ROOT, "work")
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
KICAD_CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"

VIA_DIA = 0.20
VIA_DRILL = 0.10
CLEAR = 0.089
ESCAPE_R = 0.60
TARGETS = ["U1"]          # U501 (eMMC) already fanned out; DRAMs escape at 0.80 mm


def seg_hit(ax, ay, bx, by, w, x, y, r):
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
    px, py = ax + dx * t, ay + dy * t
    return ((px - x) ** 2 + (py - y) ** 2) ** 0.5 <= r + w / 2.0


def rect_hit(x0, y0, x1, y1, x, y, r):
    cx = min(max(x, x0), x1)
    cy = min(max(y, y0), y1)
    return ((cx - x) ** 2 + (cy - y) ** 2) ** 0.5 <= r


def fixed_copper(board, layer):
    """Everything on `layer` that will NOT move out of a via's way.

    Pours are excluded on purpose - see the module docstring. `zone_via_test.py`
    measured that a refill carves around a foreign via, so counting a pour here
    would reject two thirds of the field for no physical reason.
    """
    tracks = collections.defaultdict(list)
    vias = []
    pads = collections.defaultdict(list)
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            # GetWidth() with no layer argument trips a MODAL assert in
            # pcb_track.cpp(381) and the process then sits forever.
            dia = t.GetWidth(ls[0]) / MM if ls else t.GetDrillValue() / MM * 2.0
            p = t.GetPosition()
            vias.append((p.x / MM, p.y / MM, dia, t.GetNetname(), frozenset(ls)))
        elif t.GetLayer() == layer:
            s, e = t.GetStart(), t.GetEnd()
            tracks[t.GetNetname()].append(
                (s.x / MM, s.y / MM, e.x / MM, e.y / MM, t.GetWidth() / MM))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if layer in p.GetLayerSet().Seq():
                bb = p.GetBoundingBox()
                pads[p.GetNetname()].append(
                    (bb.GetLeft() / MM, bb.GetTop() / MM,
                     bb.GetRight() / MM, bb.GetBottom() / MM))
    holes = []
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetDrillSize().x > 0:
                q = p.GetPosition()
                holes.append((q.x / MM, q.y / MM, (p.GetDrillSize().x / MM) / 2.0))
    for (vx, vy, dia, vnm, span) in vias:
        holes.append((vx, vy, dia / 2.0))
    return tracks, vias, pads, holes


def clear_spot(nm, x, y, r, tracks, vias, pads, holes, land_layer):
    """True when a via of radius r at (x,y) touches no fixed copper of another net."""
    for onm, segs in tracks.items():
        if onm == nm:
            continue
        for s in segs:
            if seg_hit(*s, x, y, r):
                return "track " + onm
    for (vx, vy, dia, vnm, span) in vias:
        if vnm == nm or land_layer not in span:
            continue
        if ((vx - x) ** 2 + (vy - y) ** 2) ** 0.5 <= r + dia / 2.0:
            return "via " + vnm
    for onm, rects in pads.items():
        if onm == nm:
            continue
        for rc in rects:
            if rect_hit(*rc, x, y, r):
                return "pad " + onm
    for (hx, hy, hr) in holes:
        if ((hx - x) ** 2 + (hy - y) ** 2) ** 0.5 <= r + hr:
            return "hole"
    return None


def main(argv):
    apply_ = "--apply" in argv
    board = pcbnew.LoadBoard(BOARD)

    ds = board.GetDesignSettings()
    for attr, val in (("m_MicroViasAllowed", True),
                      ("m_MicroViasMinDrill", int(VIA_DRILL * MM)),
                      ("m_MicroViasMinSize", int(VIA_DIA * MM))):
        if hasattr(ds, attr):
            setattr(ds, attr, val)

    existing = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            existing.append((p.x / MM, p.y / MM, t.GetNetname()))

    added = 0
    skip = collections.Counter()
    for ref in TARGETS:
        fp = None
        for f in board.GetFootprints():
            if f.GetReference() == ref:
                fp = f
        if fp is None:
            print("%s: not on the board" % ref)
            continue
        back = fp.GetLayer() == pcbnew.B_Cu
        top, bottom = (("B.Cu", "In6.Cu") if back else ("F.Cu", "In1.Cu"))
        land = board.GetLayerID(bottom)
        tracks, vias, pads, holes = fixed_copper(board, land)
        r = VIA_DIA / 2.0 + CLEAR
        n = 0
        for pad in fp.Pads():
            net = pad.GetNet()
            nm = net.GetNetname() if net else ""
            if not nm:
                continue
            if nm == "GND":
                skip["GND ball (pour reaches it)"] += 1
                continue
            pos = pad.GetPosition()
            x, y = pos.x / MM, pos.y / MM
            if any(v[2] == nm and ((v[0] - x) ** 2 + (v[1] - y) ** 2) ** 0.5 < ESCAPE_R
                   for v in existing):
                skip["already has an escape"] += 1
                continue
            why = clear_spot(nm, x, y, r, tracks, vias, pads, holes, land)
            if why:
                skip["blocked by " + why] += 1
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pos)
            v.SetViaType(pcbnew.VIATYPE_MICROVIA)   # must precede SetLayerPair
            v.SetWidth(int(VIA_DIA * MM))
            v.SetDrill(int(VIA_DRILL * MM))
            v.SetLayerPair(board.GetLayerID(top), land)
            v.SetNet(net)
            v.SetIsFree(False)
            board.Add(v)
            existing.append((x, y, nm))
            # the new via is itself fixed copper for every later candidate
            vias.append((x, y, VIA_DIA, nm, frozenset((board.GetLayerID(top), land))))
            holes.append((x, y, VIA_DRILL / 2.0))
            n += 1
        added += n
        print("%s: %d via-in-pad %s -> %s" % (ref, n, top, bottom))

    print("\nvias-in-pad placed: %d" % added)
    for k, v in skip.most_common(8):
        print("   skipped %-38s %d" % (k, v))

    if not apply_:
        print("\ndry run - pass --apply to keep")
        return 0

    # REFILL before saving: the pour has to back off around the new vias, or the
    # file ships a fill that still claims the copper.
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(BOARD)
    print("refilled all zones and saved %s" % os.path.basename(BOARD))

    rpt = os.path.join(WORK, "after_fanout.rpt")
    subprocess.run([KICAD_CLI, "pcb", "drc", "--severity-all", "--units", "mm",
                    "-o", rpt, BOARD], capture_output=True, text=True)
    text = open(rpt, encoding="utf-8", errors="replace").read()
    print("DRC: shorts = %d, total headers = %d"
          % (text.count("[shorting_items]"),
             len([l for l in text.splitlines() if l.startswith("[")])))
    for line in text.splitlines():
        if "shorting two nets" in line:
            print("   " + line.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))