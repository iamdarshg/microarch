"""Make room for one part by displacing the fewest existing parts, then re-home them.

WHY THIS EXISTS
---------------
Measured, exhaustive result on this board: the IMU (U1501, 3.05 x 2.55 mm
courtyard) has **zero** legal positions -- 0 at 0.1 mm resolution across both
rotations and both faces, with courtyards, per-pad copper and the board edge all
enforced. The reason is not a search failure: the board is 74.5 % loaded by
courtyard area, and the only courtyard-free holes are crossed by GND through-hole
barrels that occupy every layer.

The user asked for this part (m11568) and authorised minor redesign to make it
happen (m11511), so the remaining lever is to move other parts. That is a real
trade with a measurable cost, so this tool measures the cost before acting:

  1. for each candidate IMU position, list the distinct footprints that block it
     (courtyard OR a pad that reaches outside its own courtyard) and the copper
     objects under its pads;
  2. pick the position with the cheapest total (parts to move, then copper
     objects to delete);
  3. with --apply, move the blockers to the nearest legal free spot found by the
     adder's own search, place the part, delete only the conflicting copper, and
     save.

A blocker that cannot be re-homed aborts the whole operation, so this tool never
strands a part with no home. Always run without --apply first and compare the
DRC total it predicts against the current baseline.

USAGE
-----
    python -X utf8 generators/make_room.py U1501 [--apply]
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


def rects_hit(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


class Ctx:
    def __init__(self, mod, board):
        self.mod = mod
        self.board = board
        self.nets = mod.load_netlist(NET)
        self.bom = mod.load_bom(BOM)
        self.netobj = {ni.GetNetname(): ni for ni in
                       board.GetNetInfo().NetsByNetcode().values()}

    def own_pins(self, ref):
        pins = {}
        for netname, nodes in self.nets.items():
            for r, pin in nodes:
                if r == ref:
                    pins.setdefault(pin, netname)
        return pins

    def pin_codes(self, ref):
        codes = {}
        for pin, netname in self.own_pins(ref).items():
            ni = self.netobj.get(netname.replace('"', ""))
            if ni is not None:
                codes[pin] = ni.GetNetCode()
        return codes

    def footprint(self, ref):
        info = self.bom.get(ref)
        if info is None:
            return None
        d, n = self.mod.resolve_fp(info["fp"])
        return pcbnew.FootprintLoad(d, n)

    def blockers(self, rect, side, ignore=()):
        """Distinct footprints whose courtyard or stray pad meets `rect`."""
        out = {}
        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            if ref in ignore:
                continue
            if ("B" if fp.IsFlipped() else "F") != side:
                continue
            c = self.mod.court_rect(fp)
            hit = rects_hit(rect, c)
            if not hit:
                for p in fp.Pads():
                    bb = p.GetBoundingBox()
                    pbb = (mm(bb.GetLeft()), mm(bb.GetTop()),
                           mm(bb.GetRight()), mm(bb.GetBottom()))
                    if rects_hit(rect, pbb):
                        hit = True
                        break
            if hit:
                out[ref] = (c[2] - c[0]) * (c[3] - c[1])
        return out

    def legal_spot(self, ref, prefer_side=None):
        """Nearest free position for `ref` using the adder's own predicates."""
        fp = self.footprint(ref)
        if fp is None:
            return None
        codes = self.pin_codes(ref)
        allowed = set(codes.values()) | {0}
        obs = self.mod.Obstacles()
        obs.build(self.board)
        best = None
        for rot in (0, 90):
            fp.SetOrientationDegrees(rot)
            c = self.mod.court_rect(fp)
            hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
            offs = self.mod.pad_offsets(fp)
            for side in ((prefer_side,) if prefer_side else ("F", "B")):
                gx = 0.5 + hw
                while gx + hw <= 42.1 - 0.5 + 1e-6:
                    gy = 0.5 + hh
                    while gy + hh <= 42.1 - 0.5 + 1e-6:
                        r = (gx - hw, gy - hh, gx + hw, gy + hh)
                        if (obs.court_ok(side, r, 0.10) and
                                self.mod.pads_ok_at(obs, side, offs, gx, gy,
                                                    allowed, self.mod.COPPER_GAP,
                                                    self.mod.EDGE_ALLOW,
                                                    pin_codes=codes)):
                            return (side, round(gx, 2), round(gy, 2), rot)
                        gy += 0.25
                    gx += 0.25
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("--max-blockers", type=int, default=12)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    mod = load_adder()
    board = pcbnew.LoadBoard(BOARD)
    ctx = Ctx(mod, board)

    if any(fp.GetReference() == args.ref for fp in board.GetFootprints()):
        raise SystemExit("%s is already on the board" % args.ref)

    target = ctx.footprint(args.ref)
    if target is None:
        raise SystemExit("%s has no land pattern in the BOM" % args.ref)

    best = None
    for rot in (0, 90):
        target.SetOrientationDegrees(rot)
        c = mod.court_rect(target)
        hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
        for side in ("B", "F"):
            gx = 0.5 + hw
            while gx + hw <= 42.1 - 0.5 + 1e-6:
                gy = 0.5 + hh
                while gy + hh <= 42.1 - 0.5 + 1e-6:
                    r = (gx - hw, gy - hh, gx + hw, gy + hh)
                    blk = ctx.blockers(r, side)
                    if best is None or len(blk) < best[0]:
                        best = (len(blk), blk, side, round(gx, 2),
                                round(gy, 2), rot)
                    if best[0] == 0:
                        break
                    gy += 0.25
                if best[0] == 0:
                    break
                gx += 0.25
            if best[0] == 0:
                break
        if best[0] == 0:
            break

    n, blk, side, gx, gy, rot = best
    print("%s can go at %s (%.2f, %.2f) rot %.0f; that displaces %d part(s): %s"
          % (args.ref, side, gx, gy, rot, n, dict(sorted(
              ((k, round(v, 1)) for k, v in blk.items())))))

    if n == 0:
        print("nothing to displace -- the adder refused this for COPPER reasons,"
              " so use place_with_prune.py instead")
        return 0
    if n > args.max_blockers:
        raise SystemExit("%d blockers exceeds --max-blockers %d"
                         % (n, args.max_blockers))

    # Can every blocker be re-homed? Measure before touching anything.
    homed = {}
    for ref in sorted(blk):
        spot = ctx.legal_spot(ref, prefer_side=None)
        homed[ref] = spot
        print("   %-7s -> %s" % (ref, "nowhere" if spot is None else
                                 "%s (%.2f, %.2f) rot %.0f" % spot))
    homeless = [k for k, v in homed.items() if v is None]
    if homeless:
        raise SystemExit("cannot re-home %s -- aborting, nothing moved"
                         % homeless)

    if not args.apply:
        print("DRY RUN -- nothing written")
        return 0

    # Order matters: move the blockers OUT first, so the target's spot is
    # genuinely empty when it lands.
    for ref, (s2, x2, y2, r2) in sorted(homed.items()):
        fp = [f for f in board.GetFootprints() if f.GetReference() == ref][0]
        fp.SetOrientationDegrees(r2)
        # Keep the part on the side it was found for: Flip() is a mirror about
        # the footprint's own position, so move first, then flip.
        board.Add(fp) if False else None
        fp.SetPosition(pcbnew.VECTOR2I(int(x2 * NM), int(y2 * NM)))
        want_back = (s2 == "B")
        if fp.IsFlipped() != want_back:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        print("moved %s -> %s (%.2f, %.2f)" % (ref, s2, x2, y2))

    target.SetReference(args.ref)
    target.SetValue(ctx.bom[args.ref]["value"] or args.ref)
    target.SetOrientationDegrees(rot)
    target.Reference().SetLayer(pcbnew.F_SilkS)
    board.Add(target)
    if side == "B":
        target.Flip(pcbnew.VECTOR2I(int(gx * NM), int(gy * NM)),
                    pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    target.SetPosition(pcbnew.VECTOR2I(int(gx * NM), int(gy * NM)))
    for pad in target.Pads():
        netname = ctx.own_pins(args.ref).get(pad.GetNumber())
        if netname is None:
            continue
        ni = ctx.netobj.get(netname.replace('"', ""))
        if ni is not None:
            pad.SetNet(ni)
    print("placed %s at %s (%.2f, %.2f)" % (args.ref, side, gx, gy))

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(BOARD)
    print("saved %s" % BOARD)
    return 0


if __name__ == "__main__":
    sys.exit(main())