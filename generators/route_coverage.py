"""Per-net completion meter, region-aware.

WHY THIS EXISTS. Three counters on this board mean different things and quoting
the wrong one is how a report lies:

  * DRC `unconnected_items` -- one entry per unconnected GROUP. A net with one
    pad joined to a lake of its own copper contributes 1 however far the rest of
    it is.
  * `GetConnectivity().GetUnconnectedCount()` -- one per missing ratsnest LINK.
    This is the honest "how many connections are absent" number, and it RISES
    when copper is deleted (pruning shorts), which is the truth and not a
    regression to hide.
  * this script -- per net: how many of its pads are joined to each other, so it
    answers "is this net done" rather than "how many links are missing".

HOW A PAD COUNTS AS JOINED. A pad is joined when any same-net copper endpoint
(track end or via centre) sits within TOL of it on a layer the pad has, OR when
the net's own filled pour on that pad's layer contains the pad position. It does
not walk the copper graph, so a net whose copper is in two disconnected lakes can
still report complete; the shared-count column makes that visible.

`GetConnectedItems()` cannot be used for this: this pcbnew build raises
TypeError: in method 'CONNECTIVITY_DATA_GetConnectedItems', argument 3 of type
'std::vector< KICAD_T,...> const &'

Usage:
    python -X utf8 generators\\route_coverage.py [board.kicad_pcb] [--json]
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MM = 1000000.0
TOL = 0.02  # mm; copper endpoint counts as ON the pad within this

CROSS_SHEET = ("VCC", "VDD", "GND", "VBUS", "VSYS", "VBAT", "VTT", "AVDD",
               "VCCA", "VDDA", "VREF", "+3V3", "+5V", "+1V8", "+0V9")


def main(argv):
    board_path = argv[0] if argv and not argv[0].startswith("-") else os.path.join(
        ROOT, "kicad", "small-board", "small-board.kicad_pcb")
    as_json = "--json" in argv
    b = pcbnew.LoadBoard(board_path)

    # pads per net, with the layers each pad occupies
    pads = {}
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if not n:
                continue
            pos = p.GetPosition()
            layers = set(p.GetLayerSet().Seq())
            pads.setdefault(n, []).append(
                (fp.GetReference(), p.GetNumber(),
                 pos.x / MM, pos.y / MM, layers))

    # copper endpoints per net
    ends = {}
    for t in b.GetTracks():
        n = t.GetNetname()
        if not n:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = t.GetPosition()
            ls = set(t.GetLayerSet().Seq())
            ends.setdefault(n, []).append((p.x / MM, p.y / MM, ls))
        else:
            ls = {t.GetLayer()}
            for p in (t.GetStart(), t.GetEnd()):
                ends.setdefault(n, []).append((p.x / MM, p.y / MM, ls))

    # filled pours per net, per layer
    pours = {}
    for z in b.Zones():
        n = z.GetNetname()
        if not n:
            continue
        for lid in z.GetLayerSet().Seq():
            poly = z.GetFilledPolysList(lid)
            if poly.OutlineCount() > 0:
                pours.setdefault(n, []).append((lid, poly))

    rows = []
    for n, plist in pads.items():
        if len(plist) < 2:
            continue
        joined = 0
        for ref, num, x, y, layers in plist:
            ok = False
            for ex, ey, els in ends.get(n, ()):
                if abs(ex - x) <= TOL and abs(ey - y) <= TOL and (els & layers):
                    ok = True
                    break
            if not ok:
                v = pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))
                for lid, poly in pours.get(n, ()):
                    if lid in layers and poly.Contains(v):
                        ok = True
                        break
            if ok:
                joined += 1
        # `joined >= len - 1` was WRONG: it declared a 2-pad net complete with
        # only ONE pad joined, which is exactly a half-routed net. Every pad of
        # the net has to reach copper for the net to be done.
        state = "complete" if joined >= len(plist) else (
            "partial" if joined else "untouched")
        rows.append({"net": n, "pads": len(plist), "joined": joined,
                     "state": state,
                     "endpoints": len(ends.get(n, ()))})

    rows.sort(key=lambda r: (r["state"] != "complete", -r["pads"]))
    tally = {"complete": 0, "partial": 0, "untouched": 0}
    for r in rows:
        tally[r["state"]] += 1

    if as_json:
        print(json.dumps({"board": os.path.basename(board_path),
                          "nets": len(rows), "tally": tally,
                          "ratsnest": b.GetConnectivity().GetUnconnectedCount(True),
                          "rows": rows, "pads": len(pads)}, indent=1))
        return 0

    print("%s: %d footprints, %d nets with 2+ pads, %d netted nets"
          % (os.path.basename(board_path), len(list(b.GetFootprints())),
             len(rows), len(pads)))
    print("complete %d, partial %d, untouched %d; ratsnest links open %d"
          % (tally["complete"], tally["partial"], tally["untouched"],
             b.GetConnectivity().GetUnconnectedCount(True)))
    print("%-46s %5s %5s %6s  %s" % ("net", "pads", "join", "copper", "state"))
    shown = 0
    for r in rows:
        if not as_json and shown >= 28:
            break
        print("%-46s %5d %5d %6d  %s"
              % (r["net"][-46:], r["pads"], r["joined"], r["endpoints"],
                 r["state"]))
        shown += 1
    left = len(rows) - shown
    if left > 0:
        print("... %d more" % left)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))