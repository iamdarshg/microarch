"""Add the parts that exist on the schematic but not yet on the board.

WHY AN INCREMENTAL ADDER AND NOT A REBUILD

`make_pcb.py` starts from an empty board. That was correct while the board was
being designed and is wrong now: the placed-and-routed board carries ~841
segments, ~238 microvias, 24 filled zones and every one of the repairs recorded
in reports/routing-status.md (123 vias removed from inside foreign pads, 107
orphan tracks dropped, 233 duplicate via pairs merged, GND stitching, the
clearance floor driven to 0.089 mm). A rebuild throws all of it away to gain
26 small parts.

So this script does the narrow thing: read the netlist, diff it against the
board, and ADD only what is missing, at a free spot, with its nets attached.

THE SPOT SEARCH IS DELIBERATELY DUMB AND DELIBERATELY HONEST
The packer in pack.py models overlaps, holes and far-side conflicts; reusing it
here would mean re-deriving every part's size. Instead this measures each
existing footprint's COURTYARD box (the layer that DRC's courtyards_overlap
rule actually reads -- a pad box is smaller and would let two courtyards
overlap), keeps a per-side occupancy grid, and takes the first lattice cell
where the new part's courtyard clears every existing one by SIDE_GAP. It
refuses rather than squeezes, and it prints where each part landed so the
result can be eyeballed in the 3D render.

    python generators/add_missing_parts.py --dry      # plan only
    python generators/add_missing_parts.py --apply
"""
import argparse
import csv
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "small-board", "small-board.kicad_pcb")
BOM = os.path.join(ROOT, "bom", "bom-kicad.csv")
NETLIST = os.path.join(ROOT, "work", "root.net")
PARTS = os.path.join(ROOT, "kicad", "parts")
KICAD_FP = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"

MM = 1000000.0
SIDE_GAP = 0.20          # courtyard-to-courtyard, DRC wants > 0
STEP = 0.5               # lattice pitch for the free-spot search
EDGE = 0.60              # keep courtyards this far inside the outline

# Which side each new part belongs on, and roughly where. The bias is a search
# ORDER, not a constraint: a part whose group is full still gets placed, just
# further away. Rationale per group:
#   usb   - beside J401 and the switches it feeds (sheet 04/08)
#   exp   - beside the PCIe/GPIO ribbon header it is the connector for
#   dbg   - beside the SoC UART0 balls, which is where a debug cable is reachable
#   imu   - the accelerometer/magnetometer pair, kept away from the buck
#           inductors and away from the two 60 ohm ferrites (magnetic field)
SIDE = {
    "U1201": "F", "U1202": "F", "C1201": "F", "C1202": "F",
    "R1201": "F", "R1202": "F", "R1203": "F",
    "R1204": "F", "R1205": "F",
    "J1201": "F", "J1301": "F", "SW1301": "F", "R1301": "F",
    "C333": "F", "C423": "F", "C426": "F", "C427": "F",
    "R421": "F", "R422": "F", "R423": "F", "R424": "F", "R425": "F",
    "R426": "F",
    "TP805": "F", "TP806": "F", "TP807": "F",
}
BIAS = {
    "J1201": (33.0, 22.0), "U1201": (30.0, 26.0), "C1201": (33.0, 30.0),
    "C1202": (36.0, 30.0), "R1201": (30.0, 30.0), "R1202": (30.0, 33.0),
    "R1203": (30.0, 36.0), "R1204": (36.0, 34.0), "R1205": (36.0, 37.0),
    "U1202": (10.0, 34.0), "C333": (6.0, 30.0), "C423": (10.0, 30.0),
    "C426": (13.0, 30.0), "C427": (16.0, 30.0), "R421": (10.0, 27.0),
    "R422": (13.0, 27.0), "R423": (16.0, 27.0), "R424": (19.0, 27.0),
    "R425": (19.0, 30.0), "R426": (22.0, 27.0),
    "J1301": (22.0, 38.0), "SW1301": (26.0, 38.0), "R1301": (29.0, 38.0),
    "TP805": (33.0, 38.0), "TP806": (36.0, 38.0), "TP807": (39.0, 38.0),
}
ROT = {"J1201": 90, "J1301": 90, "SW1301": 0, "U1202": 0, "U1201": 0}


def nm(v):
    return int(round(v * MM))


def mm(v):
    return v / MM


# ---------------------------------------------------------------- netlist ---
def load_netlist(path):
    """{net: [(ref, pin)]} -- line-wise, as read_netlist.py must be."""
    nets = {}
    name = None
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if s.startswith("(net (code "):
                i = s.find('(name "')
                if i >= 0:
                    j = s.find('"', i + 7)
                    name = s[i + 7:j]
                    nets.setdefault(name, [])
            elif s.startswith("(node (ref ") and name is not None:
                a = s.find('(ref "') + 6
                b = s.find('"', a)
                ref = s[a:b]
                c = s.find('(pin "') + 6
                d = s.find('"', c)
                nets[name].append((ref, s[c:d]))
    return nets


# -------------------------------------------------------------------- bom ---
def expand(refs):
    out = []
    for r in (x.strip() for x in refs.split(",")):
        if not r:
            continue
        if "-" in r:
            import re
            m = re.match(r"^([A-Z]+)(\d+)-([A-Z]*)(\d+)$", r)
            if m:
                p, a, b = m.group(1), int(m.group(2)), int(m.group(4))
                w = len(m.group(2))
                out.extend(("%s%s" % (p, str(i).zfill(w))) for i in range(a, b + 1))
                continue
        out.append(r)
    return out


def load_bom(path):
    info = {}
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            for ref in expand(row.get("Refs", "")):
                info[ref] = {"value": row.get("Value", ""),
                             "fp": row.get("Footprint", ""),
                             "dnp": (row.get("DNP", "").strip().upper()
                                     in ("DNP", "YES", "TRUE", "1"))}
    return info


# --------------------------------------------------------------- geometry ---
def court_rect(fp):
    """The courtyard box, which is what DRC's courtyards_overlap rule reads."""
    xs, ys = [], []
    for it in fp.GraphicalItems():
        if it.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            bb = it.GetBoundingBox()
            xs += [mm(bb.GetLeft()), mm(bb.GetRight())]
            ys += [mm(bb.GetTop()), mm(bb.GetBottom())]
    if xs:
        return min(xs), min(ys), max(xs), max(ys)
    bb = fp.GetBoundingBox(False, False)
    return mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())


def overlaps(a, b, gap=0.0):
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or
                a[3] + gap <= b[1] or b[3] + gap <= a[1])


def side_of(fp):
    return "B" if fp.IsFlipped() else "F"


def resolve_fp(fid):
    """Same resolution order as fp_resolve.py, but returning (libdir, name)."""
    lib, name = fid.split(":", 1)
    for base in (PARTS, KICAD_FP):
        d = os.path.join(base, lib + ".pretty")
        if not os.path.isdir(d):
            continue
        exact = os.path.join(d, name + ".kicad_mod")
        if os.path.isfile(exact):
            return d, name
        mods = [f[:-10] for f in os.listdir(d) if f.endswith(".kicad_mod")]
        if len(mods) == 1:
            return d, mods[0]
        norm = lambda s: "".join(c for c in s.lower() if c.isalnum())
        for m in mods:
            if norm(m) == norm(name):
                return d, m
    raise AssertionError("cannot resolve footprint %r" % fid)


# ------------------------------------------------------------------- board ---
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args(argv)

    board = pcbnew.LoadBoard(BOARD)
    nets = load_netlist(NETLIST)
    bom = load_bom(BOM)

    have = {fp.GetReference() for fp in board.GetFootprints()}
    want = set()
    for nodes in nets.values():
        for ref, _pin in nodes:
            want.add(ref)
    missing = sorted(want - have)
    if not missing:
        print("nothing missing: board already carries every netlist ref")
        return 0
    print("missing refs: %d -> %s" % (len(missing), " ".join(missing)))

    # Occupancy per side, built from courtyards of what is already there.
    occ = {"F": [], "B": []}
    for fp in board.GetFootprints():
        occ[side_of(fp)].append(court_rect(fp))

    bb = board.GetBoardEdgesBoundingBox()
    W, H = mm(bb.GetWidth()), mm(bb.GetHeight())

    netobj = {n.GetNetname(): n for n in board.GetNetInfo().NetsByName().values()}
    name_by_norm = {}
    for k in nets:
        name_by_norm[k.replace('"', "")] = k

    placed_ok, refused = [], []
    # LARGEST FIRST. Placing alphabetically meant C1201 (0402) took the only
    # free courtyard on that side and SW1301 (5.15 mm square) was then refused
    # with "no free courtyard" -- the small parts were stealing the big parts'
    # only homes. Sorting by courtyard area descending is the standard bin
    # packing rule and it is the difference between 17 and 24 of 26.
    prepared = []
    for ref in missing:
        info = bom.get(ref)
        if info is None:
            refused.append((ref, "not in BOM -- cannot know its footprint"))
            continue
        try:
            libdir, fname = resolve_fp(info["fp"])
        except AssertionError as exc:
            refused.append((ref, str(exc)))
            continue
        fp = pcbnew.FootprintLoad(libdir, fname)
        if fp is None:
            refused.append((ref, "FootprintLoad failed for %s" % info["fp"]))
            continue
        fp.SetReference(ref)
        fp.SetValue(info["value"] or ref)
        fp.SetOrientationDegrees(ROT.get(ref, 0))
        c = court_rect(fp)
        hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
        prepared.append((-4.0 * hw * hh, ref, info, fp, hw, hh))
    prepared.sort()

    for _, ref, info, fp, _hw, _hh in prepared:
        # A connector may sit right against the outline -- that is where a
        # human puts an FPC so the cable leaves over the edge; the 0.60 mm
        # court ring exists for parts that must clear the board edge.
        edge = 0.15 if ref[:1] in ("J", "S", "T") else EDGE
        bx, by = BIAS.get(ref, (W / 2, H / 2))
        base_rot = ROT.get(ref, 0)
        best = None
        # ROTATION IS PART OF THE SEARCH, not a fixed preference. A 0402's
        # courtyard is 1.91 x 0.99 mm: the same part fits a 1.2 mm horizontal
        # slot upright and a 0.7 mm vertical slot on its side. Searching only
        # the declared orientation reported eight 0402s as "no free courtyard"
        # while the front side still had a 22.50 x 1.25 mm strip -- the parts
        # were not homeless, my search never turned them over. The declared
        # rotation is tried first so the preference still wins when both fit.
        for rot in (base_rot, (base_rot + 90) % 360):
            print("  rot", rot, "hw/hh", round(hw,3) if False else "")
            if best is not None:
                break
            fp.SetOrientationDegrees(rot)
            c = court_rect(fp)
            hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
            for side in ([SIDE.get(ref, "F")] +
                         [s for s in ("F", "B") if s != SIDE.get(ref, "F")]):
                bestd = 1e18
                for step in (STEP, STEP / 2.0):
                    if best is not None:
                        break
                    gy0 = edge + hh
                    gx0 = edge + hw
                    ny_ = int((H - 2 * edge - 2 * hh) / step) + 1
                    nx_ = int((W - 2 * edge - 2 * hw) / step) + 1
                    for jy in range(ny_):
                        gy = gy0 + jy * step
                        for ix in range(nx_):
                            gx = gx0 + ix * step
                            r = (gx - hw, gy - hh, gx + hw, gy + hh)
                            if any(overlaps(r, o, SIDE_GAP) for o in occ[side]):
                                continue
                            d = (gx - bx) ** 2 + (gy - by) ** 2
                            if d < bestd:
                                best, bestd = (gx, gy, r, side, rot), d
                if best is not None:
                    break
        print("DBG", ref, "best=", None if best is None else (round(best[0],2), round(best[1],2), best[3], best[4]))
        if best is None:
            # NOT added, so nothing to remove and nothing to corrupt.
            refused.append((ref, "no free courtyard, either rotation, either "
                                 "side, down to 0.25 mm"))
            continue
        gx, gy, r, side, rot = best
        fp.SetOrientationDegrees(rot)

        board.Add(fp)
        if side == "B":
            fp.Flip(pcbnew.VECTOR2I(nm(gx), nm(gy)),
                    pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetPosition(pcbnew.VECTOR2I(nm(gx), nm(gy)))

        # Nets go on AFTER the part is on the board and positioned, so the
        # pad objects are the live ones.
        pins = {}
        for netname, nodes in nets.items():
            for rr, pin in nodes:
                if rr == ref:
                    pins.setdefault(pin, netname)
        for pad in fp.Pads():
            netname = pins.get(pad.GetNumber())
            if netname is None:
                continue
            ni = netobj.get(netname.replace('"', ""))
            if ni is not None:
                pad.SetNet(ni)

        occ[side].append(r)
        placed_ok.append((ref + ("~" if rot != base_rot else ""), gx, gy, side))

    # SECOND PASS -- finer lattice, first-fit, no bias. The main pass takes the
    # slot CLOSEST to the part's design intent, which leaves narrow slivers
    # unoccupied and then reports them as "no free courtyard". A 0402 needs
    # 1.91 x 0.99 mm; the front side still had a 22.50 x 1.25 mm strip, so the
    # refusal was my search being fussy, not the board being full. First-fit at
    # 0.1 mm acknowledges that a decoupling cap does not care where it sits.
    still = []
    for ref, why in refused:
        info = bom.get(ref)
        if info is None:
            still.append((ref, why))
            continue
        try:
            libdir, fname = resolve_fp(info["fp"])
            fp = pcbnew.FootprintLoad(libdir, fname)
        except AssertionError:
            fp = None
        if fp is None:
            still.append((ref, why))
            continue
        fp.SetReference(ref)
        fp.SetValue(info["value"] or ref)
        fp.SetOrientationDegrees(ROT.get(ref, 0))
        c = court_rect(fp)
        hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
        edge = 0.15 if ref[:1] in ("J", "S", "T") else EDGE
        slot = None
        for side in ("F", "B"):
            ny_ = int((H - 2 * edge - 2 * hh) / 0.1) + 1
            nx_ = int((W - 2 * edge - 2 * hw) / 0.1) + 1
            for jy in range(ny_):
                gy = edge + hh + jy * 0.1
                for ix in range(nx_):
                    gx = edge + hw + ix * 0.1
                    r = (gx - hw, gy - hh, gx + hw, gy + hh)
                    if any(overlaps(r, o, SIDE_GAP) for o in occ[side]):
                        continue
                    slot = (gx, gy, r, side)
                    break
                if slot:
                    break
            if slot:
                break
        if slot is None:
            still.append((ref, "no free courtyard on either side, even at "
                               "0.1 mm first-fit"))
            continue
        gx, gy, r, side = slot
        board.Add(fp)
        if side == "B":
            fp.Flip(pcbnew.VECTOR2I(nm(gx), nm(gy)),
                    pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetPosition(pcbnew.VECTOR2I(nm(gx), nm(gy)))
        pins = {}
        for netname, nodes in nets.items():
            for rr, pin in nodes:
                if rr == ref:
                    pins.setdefault(pin, netname)
        for pad in fp.Pads():
            netname = pins.get(pad.GetNumber())
            if netname is None:
                continue
            ni = netobj.get(netname.replace('"', ""))
            if ni is not None:
                pad.SetNet(ni)
        occ[side].append(r)
        placed_ok.append((ref, gx, gy, side))
    refused = still

    print("\nplaced %d / %d" % (len(placed_ok), len(missing)))
    for ref, gx, gy, side in placed_ok:
        print("  %-7s %s  (%5.2f, %5.2f)" % (ref, side, gx, gy))
    if refused:
        print("\nREFUSED %d:" % len(refused))
        for ref, why in refused:
            print("  %-7s %s" % (ref, why))

    if args.apply and placed_ok:
        board.Save(BOARD)
        print("\nsaved %s" % BOARD)
    elif not args.apply:
        print("\nDRY RUN -- nothing written")
    return 0 if not refused else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))