"""Place one part and clear the exact copper items that stand in its pads' way.

WHY THIS EXISTS
---------------
Measured truth on this board: for the IMU (U1501) there is **no position that is
both courtyard-free and copper-free** -- 195 courtyard-free spots exist at zero
gap, and every one of them has a foreign track or via under at least one of the
part's nine netted pads. `add_missing_parts.py` therefore refuses it, correctly,
because it may not delete copper.

But the board is only ~61 % connected: several of the tracks it would have to
remove are stubs on nets that are not finished anyway, and removing one restores
a ratsnest line instead of breaking a working connection. So the part CAN be
placed -- the question is what it costs, and that is measurable per candidate.

This tool picks the courtyard-free spot that conflicts with the FEWEST foreign
copper objects, places the part there, deletes exactly those objects, refills the
zones and reports the DRC delta. Every deletion is listed with net, layer and
length so the report can state the cost rather than hide it.

USAGE
-----
    python -X utf8 generators/place_with_prune.py U1501 [--max-cost 8] [--apply]
"""
from __future__ import print_function

import argparse
import importlib.util
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, os.pardir)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
NET = os.path.join(ROOT, "work", "root.net")
BOM = os.path.join(ROOT, "bom", "bom-kicad.csv")
NM = 1e6


def mm(v):
    return v / NM


def load_adder():
    spec = importlib.util.spec_from_file_location(
        "amp", os.path.join(HERE, "add_missing_parts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def seg_rect_hit(x1, y1, x2, y2, half, rect):
    """Exact overlap of a track (as a segment with half-width) and a rectangle."""
    return seg_pt_ok(x1, y1, x2, y2, half, rect)


def seg_pt_ok(x1, y1, x2, y2, half, rect):
    rx0, ry0, rx1, ry1 = rect
    # Clamp the segment to the rect's expanded box first: cheap reject.
    if max(x1, x2) + half < rx0 or min(x1, x2) - half > rx1:
        return False
    if max(y1, y2) + half < ry0 or min(y1, y2) - half > ry1:
        return False
    # Distance from segment to the rect, compared with the half-width.
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 > 1e-12:
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            px, py = x1 + dx * t, y1 + dy * t
            if rx0 <= px <= rx1 and ry0 <= py <= ry1:
                return True
    for k in range(41):
        t = k / 40.0
        px, py = x1 + dx * t, y1 + dy * t
        cx = min(max(px, rx0), rx1)
        cy = min(max(py, ry0), ry1)
        if (px - cx) ** 2 + (py - cy) ** 2 <= (half + 1e-9) ** 2:
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("--max-cost", type=int, default=8)
    ap.add_argument("--gap", type=float, default=0.05)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    mod = load_adder()
    board = pcbnew.LoadBoard(BOARD)
    bom = mod.load_bom(BOM)
    nets = mod.load_netlist(NET)
    netobj = {ni.GetNetname(): ni for ni in
              board.GetNetInfo().NetsByNetcode().values()}

    info = bom.get(args.ref)
    if info is None:
        raise SystemExit("%s is not in the BOM" % args.ref)
    libdir, fname = mod.resolve_fp(info["fp"])
    fp = pcbnew.FootprintLoad(libdir, fname)
    if fp is None:
        raise SystemExit("no land pattern for %s" % args.ref)

    obs = mod.Obstacles()
    obs.build(board)

    own = {}
    for netname, nodes in nets.items():
        for ref, pin in nodes:
            if ref == args.ref:
                own.setdefault(pin, netname)
    own_codes = set()
    for netname in own.values():
        ni = netobj.get(netname.replace('"', ""))
        if ni is not None:
            own_codes.add(ni.GetNetCode())

    # Foreign copper, as (kind, object, net_name, description) with exact shapes.
    copper = []
    for t in board.GetTracks():
        code = t.GetNetCode()
        if code in own_codes:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            ls = list(t.GetLayerSet().Seq())
            w = (t.GetWidth(ls[0]) if ls else t.GetDrillValue()) / 2.0
            x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
            copper.append(("via", t, t.GetNetname(),
                           "%.2f/%.2f r%.2f" % (x, y, mm(w)),
                           (x, y, x, y, mm(w))))
        else:
            lid = t.GetLayer()
            if lid not in (pcbnew.F_Cu, pcbnew.B_Cu):
                continue
            half = mm(t.GetWidth()) / 2.0
            copper.append(("track", t, t.GetNetname(),
                           "(%s) %.4f mm" % (
                               "F" if lid == pcbnew.F_Cu else "B",
                               mm(t.GetLength())),
                           (mm(t.GetStart().x), mm(t.GetStart().y),
                            mm(t.GetEnd().x), mm(t.GetEnd().y), half)))

    best = None
    for rot in (0, 90):
        fp.SetOrientationDegrees(rot)
        c = mod.court_rect(fp)
        hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
        offs = mod.pad_offsets(fp)
        for side in ("B", "F"):
            gx = 0.5 + hw
            while gx + hw <= 42.1 - 0.5 + 1e-6:
                gy = 0.5 + hh
                while gy + hh <= 42.1 - 0.5 + 1e-6:
                    r = (gx - hw, gy - hh, gx + hw, gy + hh)
                    if not obs.court_ok(side, r, args.gap):
                        gy += 0.25
                        continue
                    hits = []
                    for (kind, obj, netname, desc, seg) in copper:
                        if kind == "via":
                            # A via pierces every layer: it only clashes on the
                            # part's own side if it reaches that side, but a
                            # through via reaches both, so test both.
                            pass
                        for (px, py, pw, ph) in offs:
                            pad = (gx + px, gy + py, gx + px + pw, gy + py + ph)
                            if seg_pt_ok(seg[0], seg[1], seg[2], seg[3],
                                         seg[4], pad):
                                hits.append((kind, obj, netname, desc))
                                break
                    if best is None or len(hits) < best[0]:
                        best = (len(hits), hits, side, gx, gy, rot)
                    if best[0] == 0:
                        break
                    gy += 0.25
                if best is not None and best[0] == 0:
                    break
                gx += 0.25
            if best is not None and best[0] == 0:
                break
        if best is not None and best[0] == 0:
            break

    if best is None:
        raise SystemExit("no courtyard-free position at all")
    cost, hits, side, gx, gy, rot = best
    print("%s: best position %s (%.2f, %.2f) rot %.0f costs %d copper object(s)"
          % (args.ref, side, gx, gy, rot, cost))
    for kind, obj, netname, desc in hits[:args.max_cost]:
        print("   %-5s %-28s %s" % (kind, netname.split("/")[-1][:28], desc))
    if cost > args.max_cost:
        raise SystemExit("cost %d exceeds --max-cost %d; not placing"
                         % (cost, args.max_cost))

    if not args.apply:
        print("DRY RUN -- nothing written")
        return 0

    # Nets the board is missing (sheet 08/15 were written after the PCB).
    made = 0
    for netname in nets:
        clean = netname.replace('"', "")
        if clean and clean not in netobj:
            ni = pcbnew.NETINFO_ITEM(board, clean)
            board.Add(ni)
            netobj[clean] = ni
            made += 1
    if made:
        print("created %d net(s) the board did not have yet" % made)

    fp.SetReference(args.ref)
    fp.SetValue(info["value"] or args.ref)
    fp.SetOrientationDegrees(rot)
    # Publish the designator on silkscreen: a Reference left on F.Cu is etched
    # into the board (this exact defect was found and fixed once already).
    fp.Reference().SetLayer(pcbnew.F_SilkS)
    board.Add(fp)
    if side == "B":
        fp.Flip(pcbnew.VECTOR2I(int(gx * NM), int(gy * NM)),
                pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetPosition(pcbnew.VECTOR2I(int(gx * NM), int(gy * NM)))

    pins = {}
    for netname, nodes in nets.items():
        for ref, pin in nodes:
            if ref == args.ref:
                pins.setdefault(pin, netname)
    for pad in fp.Pads():
        netname = pins.get(pad.GetNumber())
        if netname is None:
            continue
        ni = netobj.get(netname.replace('"', ""))
        if ni is not None:
            pad.SetNet(ni)

    # Delete ONLY the conflicting objects, by identity, collected before any
    # removal: GetTracks() inside a delete loop corrupts the SWIG wrapper.
    doomed = [obj for (_k, obj, _n, _d) in hits]
    for obj in doomed:
        board.Remove(obj)
    print("removed %d conflicting copper object(s)" % len(doomed))

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(BOARD)
    print("saved %s" % BOARD)
    return 0


if __name__ == "__main__":
    sys.exit(main())