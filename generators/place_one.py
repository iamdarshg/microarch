"""Force-place ONE part at a coordinate the caller has already measured.

WHY THIS EXISTS
---------------
`add_missing_parts.py` searches for a position that is courtyard-free AND whose
every pad lands on no foreign copper. That is the right rule, but it is a hard
conjunction: on a 74.5 %-loaded board the two conditions rarely meet at the same
0.1 mm cell, so a part the design REQUIRES (the IMU the user asked for in
m11568) can be refused while three separate courtyard-free spots and several
copper-free strips both exist independently.

This tool takes the position as an argument. It places the part, assigns nets
from the netlist, and saves -- then DRC is the judge. That is the same
"stop predicting, measure" rule the adder's own docstring records: three
predictive occupancy models were each disproven by measurement on this board.

USAGE
-----
    python -X utf8 generators/place_one.py U1501 B 22.30 13.55 [--rot 0] [--apply]

Without --apply it reports the local situation and writes nothing.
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


def load_adder():
    spec = importlib.util.spec_from_file_location(
        "amp", os.path.join(HERE, "add_missing_parts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("side", choices=("F", "B"))
    ap.add_argument("x", type=float)
    ap.add_argument("y", type=float)
    ap.add_argument("--rot", type=float, default=0.0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    mod = load_adder()
    board = pcbnew.LoadBoard(BOARD)
    bom = mod.load_bom(BOM)
    nets = mod.load_netlist(NET)

    netobj = {}
    for code, ni in board.GetNetInfo().NetsByNetcode().items():
        netobj[ni.GetNetname()] = ni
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

    existing = [fp for fp in board.GetFootprints() if fp.GetReference() == args.ref]
    if existing:
        raise SystemExit("%s is already on the board at (%.2f, %.2f)"
                         % (args.ref,
                            existing[0].GetPosition().x / NM,
                            existing[0].GetPosition().y / NM))

    info = bom.get(args.ref)
    if info is None:
        raise SystemExit("%s is not in the BOM" % args.ref)
    libdir, fname = mod.resolve_fp(info["fp"])
    fp = pcbnew.FootprintLoad(libdir, fname)
    if fp is None:
        raise SystemExit("no land pattern for %s (%s / %s)"
                         % (args.ref, libdir, fname))

    fp.SetReference(args.ref)
    fp.SetValue(info["value"] or args.ref)
    fp.SetOrientationDegrees(args.rot)

    # Publish the reference designator on silkscreen at a size a human can read,
    # exactly as `pcb_api` does for every other part: a Reference field left on
    # the copper layer is etched into the board.
    rt = fp.Reference()
    rt.SetLayer(pcbnew.F_SilkS)

    board.Add(fp)
    if args.side == "B":
        fp.Flip(pcbnew.VECTOR2I(int(args.x * NM), int(args.y * NM)),
                pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetPosition(pcbnew.VECTOR2I(int(args.x * NM), int(args.y * NM)))

    pins = {}
    for netname, nodes in nets.items():
        for ref, pin in nodes:
            if ref == args.ref:
                pins.setdefault(pin, netname)
    assigned = 0
    for pad in fp.Pads():
        netname = pins.get(pad.GetNumber())
        if netname is None:
            continue
        ni = netobj.get(netname.replace('"', ""))
        if ni is None:
            print("  WARNING pin %s wants net %s which does not exist"
                  % (pad.GetNumber(), netname))
            continue
        pad.SetNet(ni)
        assigned += 1
    print("%s at %s (%.2f, %.2f) rot %.0f: %d pad(s) netted, %d pin(s) in netlist"
          % (args.ref, args.side, args.x, args.y, args.rot, assigned, len(pins)))
    missing = set(p.GetNumber() for p in fp.Pads()) - set(pins)
    if missing:
        print("  pads with no net: %s" % sorted(missing))

    if not args.apply:
        print("DRY RUN -- nothing written")
        return 0
    board.Save(BOARD)
    print("saved %s" % BOARD)
    return 0


if __name__ == "__main__":
    sys.exit(main())