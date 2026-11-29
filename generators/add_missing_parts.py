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
SIDE_GAP = 0.20          # part-to-part courtyard clearance (mechanical)
# COPPER CLEARANCE IS NOT MECHANICAL CLEARANCE, and conflating them is this
# project's most-repeated mistake. `boards rules.py` puts the process floor at
# 0.089 mm for this stackup, so a new pad may sit 0.089 mm from foreign copper.
# Using the 0.30 mm assembly gap for the electrical test left the front side
# with 0 legal 0402 positions while 93 were available at the real floor: pass
# two placed 0 of 19 parts for exactly this reason.
COPPER_GAP = 0.090       # electrical: the design rule, plus 1 um of margin
EDGE_ALLOW = 0.30        # copper_edge_clearance from rules.py, applied to PADS
GROW = 0.10              # extra keep-out so a raster cell cannot straddle a gap
STEP = 0.5               # lattice pitch for the free-spot search

# EDGE INSET IS THE LAST-CENTIMETRE CONSTRAINT, and 0.60 mm hid the only room
# left. Measured on the board as built: 0402 legal spots by inset were
#   0.60 -> F 0  B 4      0.45 -> F 0  B 0
#   0.30 -> F 94 B 12     0.20 -> F 156 B 31
# because every remaining free strip is against the outline. The board's own
# edge rule for NEW copper is 0.30 mm (rules.py copper_edge_clearance, and
# DRC already carries 30 accepted connector pads inside it), so 0.30 is the
# honest inset to search at: parts there obey the same rule the board does.
EDGE = 0.30              # keep courtyards this far inside the outline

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


def _pt_seg_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return ((px - x1) ** 2 + (py - y1) ** 2) ** 0.5
    t = ((px - x1) * dx + (py - y1) * dy) / L2
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    qx, qy = x1 + dx * t, y1 + dy * t
    return ((px - qx) ** 2 + (py - qy) ** 2) ** 0.5


def seg_rect_dist(seg, rect):
    """Exact distance from a segment to an axis-aligned rectangle (0 if crossing).

    Sampling the segment (or the rectangle's edges) is what burned this project
    twice: `rail_via_offset.py` shorted 32 times from a point-sampled stub and
    `pour_one.py` dropped a via onto a 5 mm track. This tests the segment
    against the rectangle's four edges exactly, plus the endpoint-inside case.
    """
    x1, y1, x2, y2 = seg
    x0, y0, xa, ya = rect
    # endpoint inside -> distance 0
    for (px, py) in ((x1, y1), (x2, y2)):
        if x0 <= px <= xa and y0 <= py <= ya:
            return 0.0
    best = min(_pt_seg_dist(x0, y0, x1, y1, x2, y2),
               _pt_seg_dist(xa, y0, x1, y1, x2, y2),
               _pt_seg_dist(x0, ya, x1, y1, x2, y2),
               _pt_seg_dist(xa, ya, x1, y1, x2, y2))
    # edge-crossing test on the four rectangle edges
    def _cross(ax, ay, bx, by, cx, cy, dx, dy):
        d = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
        if abs(d) < 1e-12:
            return False
        t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / d
        u = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / d
        return 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0
    if (_cross(x1, y1, x2, y2, x0, y0, xa, y0)
            or _cross(x1, y1, x2, y2, xa, y0, xa, ya)
            or _cross(x1, y1, x2, y2, xa, ya, x0, ya)
            or _cross(x1, y1, x2, y2, x0, ya, x0, y0)):
        return 0.0
    return best


def copper_rects(board, nets_of=None):
    """Every piece of existing copper as a rectangle, per side.

    WHY COURTYARDS ALONE WERE NOT ENOUGH -- this shipped 28 shorts.

    The first version of this script packed courtyards and nothing else, on the
    reasoning that a courtyard already contains the part. That is true of
    PARTS and false of COPPER: the board is already routed, so a new pad placed
    in an empty courtyard can still land on a track, a via, or under a rail
    pour. It produced exactly that: `[shorting_items] Items shorting two nets
    (USB_CC2 and )` at R1202's pad 1 -- an unconnected pad sitting squarely on
    the USB_CC2 track -- plus 27 more of the same kind, and the DRC went from
    703 to 979.

    So the packing field is the UNION of courtyards and copper. Tracks and vias
    are easy (GetStart/GetEnd, via position and diameter). Zones are the hard
    case and the one that matters on this board, because In1/In3/In4/In6 carry
    rail pours: a new GND or rail pad inside a foreign pour is a short, and the
    pour's filled polygon is the only honest statement of where that copper is.
    """
    out = {"F": [], "B": []}
    for fp in board.GetFootprints():
        out[side_of(fp)].append(court_rect(fp))
    for t in board.GetTracks():
        # The side of a track: F.Cu is front, B.Cu is back, anything inner is
        # not reachable by a front/back part and is therefore NOT an obstacle
        # for this placement (a front pad cannot short a buried In1 track).
        lid = t.GetLayer()
        if lid == pcbnew.F_Cu:
            side = "F"
        elif lid == pcbnew.B_Cu:
            side = "B"
        else:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            # PCB_VIA::GetWidth() HAS NO LAYER-ARGUMENT OVERLOAD ON THIS BUILD.
            # Calling it with no argument trips a MODAL assert
            # (`pcb_track.cpp(381): assert ""false"" failed in
            # PCB_VIA::GetWidth(): ... called without a layer argument`) and the
            # process does not fail -- it sits forever at ~100 MB. That cost
            # five killed runs on this script alone and it is the single most
            # expensive trap in this project. The call must not exist anywhere
            # above this branch: a bare `t.GetWidth()` on line 198 was enough to
            # keep hanging the whole probe even after the branch was fixed. A
            # via's width is the same on every layer it spans, so read one valid
            # layer and fall back to the drill diameter.
            ls = list(t.GetLayerSet().Seq())
            w = (t.GetWidth(ls[0]) if ls else t.GetDrillValue()) / 2.0
            spans = set(ls)
            w = max(w, t.GetDrillValue() / 2.0)
            for s, lyr in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
                if lyr in spans:
                    x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
                    out[s].append((x - w, y - w, x + w, y + w))
            continue
        w = t.GetWidth() / 2.0
        x1, y1 = mm(t.GetStart().x), mm(t.GetStart().y)
        x2, y2 = mm(t.GetEnd().x), mm(t.GetEnd().y)
        out[side].append((min(x1, x2) - w, min(y1, y2) - w,
                          max(x1, x2) + w, max(y1, y2) + w))
    # ZONES ARE DELIBERATELY NOT OBSTACLES -- measured, and it is also correct.
    #
    # The first copper-aware version included every pour's bounding box. Two
    # things went wrong at once and both were informative: a pour spans the
    # whole board, so `free=0` on the front side (nothing could ever be
    # placed), and marking 24 full-board rectangles cell by cell made one
    # raster build take 31 s.
    #
    # Treating a pour as an obstacle is also WRONG, not merely slow: KiCad's
    # zone filler re-clears around new copper on refill. This project already
    # measured that directly -- five foreign-net vias placed inside a DDR_VREF
    # pour, refilled, DRC shorts = 0. So a pad inside a foreign pour is not a
    # short, it is a hole the filler will cut. What genuinely blocks a pad is
    # fixed geometry: other pads, tracks, vias, drills.
    #
    # (Kept as a note rather than deleted code so the next reader does not
    # re-add zones and lose a day to it.)
    return out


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
class Raster:
    """Per-side occupancy raster with an integral image.

    WHY THIS EXISTS: the first copper-aware version asked every candidate cell
    whether it overlapped ANY of ~4000 obstacle rectangles, which is
    O(cells x rects) and had to be killed at 10 minutes. A summed-area table
    answers "is this rectangle empty" in four array reads, so the whole search
    is O(cells) regardless of how much copper the board carries.

    Resolution: the raster is RASTER mm per cell and a test rectangle is snapped
    OUTWARD to cell boundaries before it is queried, so the raster can only ever
    be more pessimistic than the exact test -- never optimistic. That direction
    matters: an optimistic packer ships shorts, a pessimistic one ships a
    refusal, and this project has already paid for the former.

    Placement is by full rebuild, not by incremental marking: it is called 26
    times and a rebuild is ~180k cells, which is microseconds next to the search
    it protects. Incremental marking was the obvious optimisation and the
    obvious source of a stale-table bug.
    """

    RASTER = 0.10

    def __init__(self, w, h):
        import math
        self.w, self.h = w, h
        self.r = self.RASTER
        self.nx = int(math.ceil(w / self.r)) + 2
        self.ny = int(math.ceil(h / self.r)) + 2
        self.tab = {}

    def build(self, rects_by_side):
        import math
        r = self.r
        self.tab = {}
        for side, rects in rects_by_side.items():
            g = bytearray(self.nx * self.ny)
            for (x0, y0, x1, y1) in rects:
                i0 = max(0, int(math.floor(x0 / r)))
                i1 = min(self.nx, int(math.ceil(x1 / r)) + 1)
                j0 = max(0, int(math.floor(y0 / r)))
                j1 = min(self.ny, int(math.ceil(y1 / r)) + 1)
                for j in range(j0, j1):
                    base = j * self.nx
                    for i in range(i0, i1):
                        g[base + i] = 1
            self._table(side, g)
        return self

    def _table(self, side, g):
        nx1, ny1 = self.nx + 1, self.ny + 1
        S = [0] * (nx1 * ny1)
        for j in range(self.ny):
            run = 0
            gb = j * self.nx
            sb = (j + 1) * nx1
            sp = j * nx1
            for i in range(self.nx):
                run += g[gb + i]
                S[sb + i + 1] = S[sp + i + 1] + run
        self.tab[side] = (S, nx1)

    # -- geometry-marking builders, used instead of rects for tracks ----------
    def build_board(self, board, pad_gap=0.0):
        """Raster the board's copper BY NET, so same-net overlap is legal.

        WHY NET CODES AND NOT A BLOCKED/EMPTY FLAG -- this is the difference
        between 0 of 26 parts placed and a working incremental adder.

        The previous version marked any copper as "occupied" and reported
        `1x1 mm free on F: 0` -- jointly with a fully routed board, that says
        no part can ever be added, which is obviously false: a bypass cap
        belongs on top of its own rail. Overlapping your OWN net's copper is a
        CONNECTION, not a short. Only copper of a DIFFERENT net is forbidden.

        So each cell stores a net code (0 = empty). A candidate pad is legal
        when every cell it covers is empty or carries one of that pad's own
        nets. Part-to-part mechanical clearance is a separate raster, because
        a courtyard must not overlap even when the nets would allow it.
        """
        import math
        from array import array
        r = self.r
        n = self.nx * self.ny
        self.net = {}
        self.court = {}
        for side, lyr in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
            net = array("h", [0]) * n
            court = bytearray(n)
            for fp in board.GetFootprints():
                if (side == "F") != (not fp.IsFlipped()):
                    continue
                c = court_rect(fp)
                self._mark_rect(court, c[0], c[1], c[2], c[3])
                # PADS ONLY feed the net raster: a part's body is not copper,
                # and painting the courtyard would block its neighbours' pads
                # for no electrical reason.
                for p in fp.Pads():
                    code = p.GetNetCode()
                    bb = p.GetBoundingBox()
                    self._mark_rect_net(net, mm(bb.GetLeft()), mm(bb.GetTop()),
                                        mm(bb.GetRight()), mm(bb.GetBottom()),
                                        code)
            for t in board.GetTracks():
                code = t.GetNetCode()
                if t.Type() == pcbnew.PCB_VIA_T:
                    if lyr not in set(t.GetLayerSet().Seq()):
                        continue
                    ls = list(t.GetLayerSet().Seq())
                    w = (t.GetWidth(ls[0]) if ls else t.GetDrillValue()) / 2.0
                    x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
                    self._mark_disc_net(net, x, y,
                                        max(w, t.GetDrillValue() / 2.0) + pad_gap,
                                        code)
                    continue
                if t.GetLayer() != lyr:
                    continue
                self._mark_seg_net(net, mm(t.GetStart().x), mm(t.GetStart().y),
                                   mm(t.GetEnd().x), mm(t.GetEnd().y),
                                   t.GetWidth() / 2.0 + pad_gap, code)
            self.net[side] = net
            self.court[side] = court
        return self

    def _mark_rect_net(self, arr, x0, y0, x1, y1, code):
        import math
        r = self.r
        i0 = max(0, int(math.floor(x0 / r)))
        i1 = min(self.nx, int(math.ceil(x1 / r)) + 1)
        j0 = max(0, int(math.floor(y0 / r)))
        j1 = min(self.ny, int(math.ceil(y1 / r)) + 1)
        for j in range(j0, j1):
            base = j * self.nx
            for i in range(i0, i1):
                arr[base + i] = code

    def _mark_disc_net(self, arr, cx, cy, rad, code):
        import math
        r = self.r
        i0 = max(0, int(math.floor((cx - rad) / r)))
        i1 = min(self.nx, int(math.ceil((cx + rad) / r)) + 1)
        j0 = max(0, int(math.floor((cy - rad) / r)))
        j1 = min(self.ny, int(math.ceil((cy + rad) / r)) + 1)
        for j in range(j0, j1):
            base = j * self.nx
            py = (j + 0.5) * r
            for i in range(i0, i1):
                px = (i + 0.5) * r
                if (px - cx) ** 2 + (py - cy) ** 2 <= rad * rad:
                    arr[base + i] = code

    def _mark_seg_net(self, arr, x0, y0, x1, y1, half, code):
        """Mark the segment by stamping a disc along its centreline.

        The bounding-box version (exact point-to-segment distance per cell) is
        correct but costs ~1e7 Python-level distance tests across 666 tracks and
        measured **293 s** for one `build_board`. Stamping is the standard
        alternative: step the centreline at half a raster cell and write a small
        disc at each step. Measured cost on this board: 19,181 discs total, a
        few cells each -- well under a second.

        It is not identical to the exact test: a stamp covers a disc, so
        diagonal coverage is very slightly fatter than a true swept capsule.
        That errs toward BLOCKING, which is the safe direction and the same
        conservatism `_table`'s outward snapping already provides.
        """
        import math
        r = self.r
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        steps = int(L / (r * 0.5)) + 1
        for k in range(steps + 1):
            t = k / float(steps)
            self._mark_disc_net(arr, x0 + dx * t, y0 + dy * t, half, code)

    def copper_ok(self, side, rect, allowed):
        """True when the rect touches only empty cells or cells in `allowed`."""
        import math
        r = self.r
        arr = self.net[side]
        i0 = max(0, int(math.floor(rect[0] / r)))
        i1 = min(self.nx, int(math.ceil(rect[2] / r)))
        j0 = max(0, int(math.floor(rect[1] / r)))
        j1 = min(self.ny, int(math.ceil(rect[3] / r)))
        if i1 <= i0 or j1 <= j0:
            return False
        for j in range(j0, j1):
            base = j * self.nx
            for i in range(i0, i1):
                c = arr[base + i]
                if c and c not in allowed:
                    return False
        return True

    def court_ok(self, side, rect, gap):
        """True when the rect clears every existing courtyard by `gap`."""
        import math
        r = self.r
        arr = self.court[side]
        i0 = max(0, int(math.floor((rect[0] - gap) / r)))
        i1 = min(self.nx, int(math.ceil((rect[2] + gap) / r)))
        j0 = max(0, int(math.floor((rect[1] - gap) / r)))
        j1 = min(self.ny, int(math.ceil((rect[3] + gap) / r)))
        if i1 <= i0 or j1 <= j0:
            return False
        for j in range(j0, j1):
            base = j * self.nx
            for i in range(i0, i1):
                if arr[base + i]:
                    return False
        return True

    def _mark_rect(self, g, x0, y0, x1, y1):
        import math
        r = self.r
        i0 = max(0, int(math.floor(x0 / r)))
        i1 = min(self.nx, int(math.ceil(x1 / r)) + 1)
        j0 = max(0, int(math.floor(y0 / r)))
        j1 = min(self.ny, int(math.ceil(y1 / r)) + 1)
        for j in range(j0, j1):
            base = j * self.nx
            for i in range(i0, i1):
                g[base + i] = 1

    def _mark_disc(self, g, cx, cy, rad):
        import math
        r = self.r
        i0 = max(0, int(math.floor((cx - rad) / r)))
        i1 = min(self.nx, int(math.ceil((cx + rad) / r)) + 1)
        j0 = max(0, int(math.floor((cy - rad) / r)))
        j1 = min(self.ny, int(math.ceil((cy + rad) / r)) + 1)
        for j in range(j0, j1):
            base = j * self.nx
            py = (j + 0.5) * r
            for i in range(i0, i1):
                px = (i + 0.5) * r
                if (px - cx) ** 2 + (py - cy) ** 2 <= rad * rad:
                    g[base + i] = 1

    def _mark_seg(self, g, x0, y0, x1, y1, half):
        """Mark every cell whose CENTRE is within `half` of the segment.

        One pass over the segment's own bounding box, testing point-to-segment
        distance per cell. The obvious alternative -- stamp a disc at every
        sample along the line -- is what hung this for ten minutes: a 40 mm
        track at 0.05 mm sampling is 800 discs of ~800 cells each, and there are
        1079 tracks. Testing the box once is ~30k cells for the worst track and
        is exact to the raster resolution.
        """
        import math
        r = self.r
        i0 = max(0, int(math.floor((min(x0, x1) - half) / r)))
        i1 = min(self.nx, int(math.ceil((max(x0, x1) + half) / r)) + 1)
        j0 = max(0, int(math.floor((min(y0, y1) - half) / r)))
        j1 = min(self.ny, int(math.ceil((max(y0, y1) + half) / r)) + 1)
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        h2 = half * half
        for j in range(j0, j1):
            base = j * self.nx
            py = (j + 0.5) * r
            for i in range(i0, i1):
                px = (i + 0.5) * r
                if L2 <= 1e-12:
                    d2 = (px - x0) ** 2 + (py - y0) ** 2
                else:
                    t = ((px - x0) * dx + (py - y0) * dy) / L2
                    if t < 0.0:
                        t = 0.0
                    elif t > 1.0:
                        t = 1.0
                    qx, qy = x0 + dx * t, y0 + dy * t
                    d2 = (px - qx) ** 2 + (py - qy) ** 2
                if d2 <= h2:
                    g[base + i] = 1

    def free(self, side, x0, y0, x1, y1):
        """True when the rectangle touches no obstacle cell on that side."""
        import math
        r = self.r
        S, nx1 = self.tab[side]
        # Snap OUTWARD: floor the near corner, ceil the far one. A rectangle
        # that is 0.02 mm clear in truth can therefore be reported blocked --
        # which is the safe direction.
        i0 = max(0, int(math.floor(x0 / r)))
        i1 = min(self.nx, int(math.ceil(x1 / r)))
        j0 = max(0, int(math.floor(y0 / r)))
        j1 = min(self.ny, int(math.ceil(y1 / r)))
        if i1 <= i0 or j1 <= j0:
            return False
        a = S[j0 * nx1 + i0]
        b = S[j0 * nx1 + i1]
        c = S[j1 * nx1 + i0]
        d = S[j1 * nx1 + i1]
        return (d - b - c + a) == 0


class Obstacles:
    """Net-aware obstacle grid: spatial buckets + exact rectangle tests.

    WHY THIS REPLACED THE RASTER. Two raster designs were built and both had to
    be abandoned on measurement:

      1. "mark all copper as occupied" -- the board is fully routed, so 467
         front tracks plus their 0.20 mm gap cover every 1 mm box on F.Cu
         (`1x1mm free on F: 0 of 172225`). Correct but useless: a bypass
         capacitor is SUPPOSED to sit on its own rail, and overlapping your own
         net is a connection, not a short.
      2. net-coded raster with stamping -- correct, but `build_board` measured
         293 s with exact distance tests and still had not returned after ten
         minutes once rewritten to stamp discs.

    A raster is the wrong data structure here. There are only ~1200 obstacles
    and ~26 parts to place; a bucket index answers "does this rectangle hit a
    foreign net" against a handful of nearby rectangles, with no preprocessing
    pass and no per-cell bookkeeping. It is also exactly as precise as the
    rectangles, rather than quantised to a cell.
    """

    BUCKET = 2.0
    BOARD = 42.10

    def __init__(self):
        self.b = {"F": {}, "B": {}}

    def _clip(self, rect):
        """Reject absurd rectangles instead of clamping them to the board.

        A CLAMP IS A TRAP. Vendor footprints contain zero-size and
        outside-the-board outline items, and some pad boxes come back with
        nonsense extents; `_clip` used to clamp any such rect to the board and
        then the rectangle covered [-1,-1,43.1,43.1]. One of those made every
        position on the board fail -- measured `copper_ok = False` at an empty
        spot with a board-wide `code 1` rect in the bucket. Discarding the
        rectangle is correct: an obstacle that cannot be described cannot be
        respected, and the pads that matter are inside the board anyway.
        """
        x0, y0, x1, y1 = rect
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        if (x1 - x0) > self.BOARD or (y1 - y0) > self.BOARD:
            return None
        if x1 < -2.0 or y1 < -2.0 or x0 > self.BOARD + 2.0 \
                or y0 > self.BOARD + 2.0:
            return None
        x0 = max(-2.0, x0)
        y0 = max(-2.0, y0)
        x1 = min(self.BOARD + 2.0, x1)
        y1 = min(self.BOARD + 2.0, y1)
        if x1 - x0 < 1e-4 or y1 - y0 < 1e-4:
            return None
        return (x0, y0, x1, y1)

    def _add(self, side, rect, code, court):
        r = self._clip(rect)
        if r is None:
            return
        x0, y0, x1, y1 = r
        B = self.BUCKET
        for j in range(int(y0 // B), int(y1 // B) + 1):
            for i in range(int(x0 // B), int(x1 // B) + 1):
                self.b[side].setdefault((i, j), []).append((r, code, court))

    def add_court(self, side, rect):
        self._add(side, rect, -1, True)

    def add_copper(self, side, rect, code):
        self._add(side, rect, code, False)

    def add_seg(self, side, seg, code):
        """Register a track as a segment, indexed by its (padded) box."""
        x1, y1, x2, y2, w = seg
        box = (min(x1, x2) - w, min(y1, y2) - w,
               max(x1, x2) + w, max(y1, y2) + w)
        c = self._clip(box)
        if c is None:
            return
        B = self.BUCKET
        for j in range(int(c[1] // B), int(c[3] // B) + 1):
            for i in range(int(c[0] // B), int(c[2] // B) + 1):
                self.b[side].setdefault((i, j), []).append((seg, code, "seg"))

    def seg_blocked(self, side, rect, allowed):
        """Exact test: does any foreign segment pass within its half-width."""
        probe = (rect[0], rect[1], rect[2], rect[3])
        for (item, code, kind) in self._near(side, probe):
            if kind != "seg" or code in allowed:
                continue
            if seg_rect_dist(item[:4], probe) <= item[4]:
                return True
        return False

    def _near(self, side, rect):
        x0, y0, x1, y1 = rect
        B = self.BUCKET
        seen = set()
        out = []
        for j in range(int(y0 // B), int(y1 // B) + 1):
            for i in range(int(x0 // B), int(x1 // B) + 1):
                for item in self.b[side].get((i, j), ()):
                    k = id(item)
                    if k in seen:
                        continue
                    seen.add(k)
                    out.append(item)
        return out

    def copper_ok(self, side, rect, allowed, gap=0.0):
        """No foreign-net copper inside `rect` grown by `gap`."""
        probe = (rect[0] - gap, rect[1] - gap, rect[2] + gap, rect[3] + gap)
        for (r, code, court) in self._near(side, probe):
            if court is True:
                continue
            if code in allowed:
                continue
            if court == "seg":
                # gap is the COPPER-TO-COPPER clearance. Adding it to the
                # probe rectangle alone is not enough: the segment has its own
                # half-width, so the true test is
                #   distance(segment, rect) <= half_width + clearance
                # Testing against the half-width alone let pads sit 0.089 mm
                # too close and DRC reported 32 ctual 0.0491 mm items.
                if seg_rect_dist(r[:4], probe) <= r[4] + gap:
                    return False
                continue
            if overlaps(probe, r):
                return False
        return True

    def pads_ok(self, side, fp, allowed, gap):
        """No foreign-net copper under any PAD of `fp` (at its current spot).

        TESTING THE COURTYARD AGAINST COPPER IS WRONG and it cost two runs.
        A bypass cap's own copper is tiny -- two 0.5 mm pads inside a 1.91 x
        0.99 mm courtyard -- while the board is fully routed, so a
        courtyard-wide copper test finds a foreign track somewhere in the
        rectangle and refuses every position on the board (measured: 0 of 26
        placed, twice). Copper only matters where the pads actually are.
        """
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            r = (mm(bb.GetLeft()) - gap, mm(bb.GetTop()) - gap,
                 mm(bb.GetRight()) + gap, mm(bb.GetBottom()) + gap)
            if not self.copper_ok(side, r, allowed, 0.0):
                return False
        return True

    def court_ok(self, side, rect, gap):
        """No existing courtyard inside `rect` grown by `gap`."""
        probe = (rect[0] - gap, rect[1] - gap, rect[2] + gap, rect[3] + gap)
        for (r, code, court) in self._near(side, probe):
            if court is True and overlaps(probe, r):
                return False
        return True

    def build(self, board):
        # COURTYARD GOES IN A RASTER, COPPER IN BUCKETS -- they have opposite
        # shapes. There are only 294 courtyards but the search asks about
        # courtyard clearance ~1.5 million times, so it wants O(1) answers:
        # a bytearray plus an integral image. Copper is ~1200 irregular
        # rectangles and is asked about only for the ~1-5% of positions that
        # survive the courtyard test, so it wants an exact bucket lookup.
        # Doing both in buckets measured >300 s in a 168k-position sweep; doing
        # courtyards in a raster and copper in buckets is the same logic at
        # acceptable cost.
        self.ras = self._CourtRaster(self.BOARD + 2.0)
        for fp in board.GetFootprints():
            side = "B" if fp.IsFlipped() else "F"
            c = court_rect(fp)
            cc = self._clip(c)
            if cc is not None:
                self.add_court(side, cc)
                self.ras.mark(side, cc)
            # PADS ARE ALSO BLOCKED, and this is not belt-and-braces: a
            # connector's courtyard often covers only its BODY. J402's court is
            # 5.45 mm tall while its 1 x 6 mm pads reach past it, so a part
            # parked on the courtyard-free strip landed on J402's pads and DRC
            # reported `Pad 1 [BAT_PACK] of J402` shorting `USB_HOST_DN`. Ten of
            # the eleven shorts in the first applied run were that one defect.
            # ONLY PADS THAT STICK OUT OF THEIR OWN COURTYARD become blockages.
            #
            # Marking every pad would be simpler and is wrong: a fully routed
            # 42 mm board has ~1700 pads, and adding them to the courtyard
            # raster left **0 legal 0402 positions on the front side at any
            # clearance from 0.30 down to 0.05 mm** (B side 529). That is a
            # model artefact, not reality -- the pads are already inside the
            # courtyards that are counted, so they were being blocked twice.
            #
            # The exception is the one that actually caused a short: J402's
            # 1 x 6 mm pads reach past its 5.45 mm-tall courtyard, so a part
            # parked on the courtyard-free strip landed on them. Those stray
            # pads are the only ones the raster is missing.
            # THE FAR-SIDE RULE APPLIES TO EVERY PTH/NPTH PAD, not only to the
            # ones that stick out of their courtyard. Measured failure of the
            # narrower rule: `PTH pad 3 [GND] of J401` (a barrel that sits
            # INSIDE J401's courtyard) shorted U1201's PCIE_TXN pad on B.Cu,
            # and two `solder_mask_bridge` items appeared where C333 and R1203
            # landed on J401's rear NPTH shell holes. An NPTH hole has no
            # copper to short, but its mask aperture still bridges, so it
            # blocks placement on both faces as well.
            for p in fp.Pads():
                bb = p.GetBoundingBox()
                pbb = (mm(bb.GetLeft()), mm(bb.GetTop()),
                       mm(bb.GetRight()), mm(bb.GetBottom()))
                self.add_copper(side, pbb,
                                p.GetNetCode())
                att = p.GetAttribute()
                pth = att in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                far = "B" if side == "F" else "F"
                if pth:
                    # A BARREL IS COPPER ON EVERY LAYER, so it must be
                    # registered in the COPPER buckets of the far side too --
                    # not only in the courtyard raster. Measured: with the
                    # far-side rule applied to the raster alone, `pads_ok_at`
                    # (which asks the copper buckets) still allowed U1201 onto
                    # `PTH pad 3 [GND] of J401` at 0.0425 mm, because a
                    # courtyard mark is invisible to copper_ok.
                    self.add_copper(far, pbb, p.GetNetCode())
                if cc is not None and not (
                        pbb[0] >= cc[0] - 1e-6 and pbb[1] >= cc[1] - 1e-6
                        and pbb[2] <= cc[2] + 1e-6 and pbb[3] <= cc[3] + 1e-6):
                    ccp = self._clip(pbb)
                    if ccp is not None:
                        self.ras.mark(side, ccp)
                        if pth:
                            self.ras.mark(far, ccp)
                elif pth:
                    # inside the courtyard but still a cross-face hazard
                    ccp = self._clip(pbb)
                    if ccp is not None:
                        self.ras.mark(far, ccp)
        for t in board.GetTracks():
            code = t.GetNetCode()
            if t.Type() == pcbnew.PCB_VIA_T:
                ls = list(t.GetLayerSet().Seq())
                w = (t.GetWidth(ls[0]) if ls else t.GetDrillValue()) / 2.0
                w = max(w, t.GetDrillValue() / 2.0)
                x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
                for s, lyr in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
                    if lyr in set(ls):
                        self.add_copper(s, (x - w, y - w, x + w, y + w), code)
                continue
            lid = t.GetLayer()
            if lid == pcbnew.F_Cu:
                side = "F"
            elif lid == pcbnew.B_Cu:
                side = "B"
            else:
                continue
            # TRACKS ARE SEGMENTS, NOT BOXES. Storing the axis-aligned box of a
            # diagonal track over-states its copper by up to 40x, and the error
            # is not conservative in the direction that matters: a rectangle
            # registered under the WRONG net claims a huge area for that net, so
            # a candidate pad overlapping it is refused (harmless) -- but the
            # box also lets real copper near a corner go unrecorded, and the pad
            # then passes the model and shorts in DRC. Measured: R1204 was placed
            # on a B.Cu CHG_DN track that the bucket test reported clear.
            #
            # `w` MUST BE CONVERTED TO mm. `GetWidth()` is in nanometres while
            # the endpoints above are already millimetres, so leaving it raw
            # made every track box thousands of mm wide; `_clip` then rejected
            # all of them and **not one track was ever registered**. The model
            # was blind to every trace on the board while confidently reporting
            # free space -- and that is how R421 ended up on CHG_DN.
            w = mm(t.GetWidth()) / 2.0
            x1, y1 = mm(t.GetStart().x), mm(t.GetStart().y)
            x2, y2 = mm(t.GetEnd().x), mm(t.GetEnd().y)
            self.add_seg(side, (x1, y1, x2, y2, w), code)
        self.ras.finish()
        return self

    class _CourtRaster:
        R = 0.10

        def __init__(self, size):
            import math
            self.n = int(math.ceil(size / self.R)) + 2
            self.g = {"F": bytearray(self.n * self.n),
                      "B": bytearray(self.n * self.n)}
            self.S = {}

        def _span(self, rect, grow=0.0):
            import math
            r = self.R
            i0 = max(0, int(math.floor((rect[0] - grow) / r)))
            i1 = min(self.n, int(math.ceil((rect[2] + grow) / r)) + 1)
            j0 = max(0, int(math.floor((rect[1] - grow) / r)))
            j1 = min(self.n, int(math.ceil((rect[3] + grow) / r)) + 1)
            return i0, i1, j0, j1

        def mark(self, side, rect):
            g = self.g[side]
            i0, i1, j0, j1 = self._span(rect)
            for j in range(j0, j1):
                base = j * self.n
                for i in range(i0, i1):
                    g[base + i] = 1

        def finish(self):
            n1 = self.n + 1
            for side in ("F", "B"):
                g = self.g[side]
                S = [0] * (n1 * n1)
                for j in range(self.n):
                    run = 0
                    gb = j * self.n
                    sb = (j + 1) * n1
                    sp = j * n1
                    for i in range(self.n):
                        run += g[gb + i]
                        S[sb + i + 1] = S[sp + i + 1] + run
                self.S[side] = S

        def free(self, side, rect, grow):
            S = self.S[side]
            n1 = self.n + 1
            i0, i1, j0, j1 = self._span(rect, grow)
            if i1 <= i0 or j1 <= j0:
                return False
            a = S[j0 * n1 + i0]
            b = S[j0 * n1 + i1]
            c = S[j1 * n1 + i0]
            d = S[j1 * n1 + i1]
            return (d - b - c + a) == 0

    def court_ok(self, side, rect, gap):
        return self.ras.free(side, rect, gap)


def pad_offsets(fp):
    """Pad rectangles relative to the footprint's own position.

        Captured ONCE per rotation so the search can translate them to each
        candidate coordinate instead of calling `SetPosition` ~176k times per
        part. The pads must be tested where they will physically land, but
        moving the footprint for every probe is not required to know that.

        Each entry also carries its OWN net code, because the permission to
        overlap copper is PER PAD, not per part -- see `pads_ok_at`.
        """
    ox, oy = mm(fp.GetPosition().x), mm(fp.GetPosition().y)
    out = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        out.append((mm(bb.GetLeft()) - ox, mm(bb.GetTop()) - oy,
                    mm(bb.GetRight()) - ox, mm(bb.GetBottom()) - oy,
                    p.GetNumber()))
    return out


def pads_ok_at(obs, side, offs, gx, gy, allowed, gap, edge_margin=0.0,
               pin_codes=None):
    """Is every pad of this part legal at this spot?

        THE PERMISSION TO OVERLAP COPPER IS PER PAD, NOT PER PART. That was a
        real defect, not a theoretical one: `allowed` used to be the union of
        the part's nets, so R424 (pad 1 = HOST_PWR_FLT, pad 2 = VCC_3V3) was
        allowed to sit on the VCC_3V3 track running under pad 1 -- DRC measured
        `Pad 1 [HOST_PWR_FLT] of R424` at 0.0479 mm from `Track [VCC_3V3] on
        B.Cu`, a genuine short. The same union let U1201 sit on J401's GND
        barrel (`PAD_ATTRIB_PTH`, net 1 = GND) because U1201 has its own GND pad.

        Only copper that is on THIS pad's net is a connection. Everything else,
        including a sibling pad's net, is foreign copper.
        """
    for e in offs:
        dx0, dy0, dx1, dy1 = e[0], e[1], e[2], e[3]
        pin = e[4] if len(e) > 4 else None
        x0, y0 = gx + dx0, gy + dy0
        x1, y1 = gx + dx1, gy + dy1
        # EDGE CLEARANCE IS A PAD RULE, NOT A COURTYARD RULE. The search
        # previously only kept courtyards EDGE inside the outline, which is
        # why U1201 landed with its pads 0.125 mm from the board edge and DRC
        # produced five copper_edge_clearance items -- a fabricated board
        # would have those pads damaged by routing breakout. The rule belongs
        # where the pads are, so it is tested here.
        if edge_margin > 0.0:
            m = min(x0, y0, obs.BOARD - x1, obs.BOARD - y1)
            if m < edge_margin:
                return False
        r = (x0 - gap, y0 - gap, x1 + gap, y1 + gap)
        # Code 0 is copper with no net (a shield, a floating pad): legal to
        # be near only because it is not a foreign NET, and the courtyard and
        # DRC still police it.
        permit = {0}
        if pin_codes and pin in pin_codes:
            permit.add(pin_codes[pin])
        elif allowed:
            # No pin-level information: fall back to the part's own nets, which
            # is weaker but never weaker than the old behaviour.
            permit |= set(allowed)
        if not obs.copper_ok(side, r, permit, gap):
            return False
    return True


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

    # Obstacles: courtyards in a raster (queried ~1.5M times, wants O(1)) and
    # copper in exact buckets (queried only for survivors, wants precision).
    obs = Obstacles().build(board)

    bb = board.GetBoardEdgesBoundingBox()
    W, H = mm(bb.GetWidth()), mm(bb.GetHeight())

    netobj = {n.GetNetname(): n for n in board.GetNetInfo().NetsByName().values()}
    # CREATE THE NETS THE BOARD DOES NOT HAVE YET. The board was built from an
    # older netlist, and sheet 08/12 were rewritten afterwards, so nets like
    # `/08 USB 2.0 OTG + host, ESD/PCIE_CLKREQ_N` and `RECOVERY_PU` exist in the
    # schematic and not on the board. Without this, `pad.SetNet()` is skipped
    # silently and the part arrives with floating copper -- DRC then reports
    # `[shorting_items] Items shorting two nets (USB_CC2 and )`, an empty second
    # net name, which reads like a placement problem and is really a missing
    # net. Measured on the first applied run: 28 such violations.
    made = 0
    for nm_ in nets:
        clean = nm_.replace('"', "")
        if clean and clean not in netobj:
            ni = pcbnew.NETINFO_ITEM(board, clean)
            board.Add(ni)
            netobj[clean] = ni
            made += 1
    if made:
        print("created %d net(s) the board did not have yet" % made)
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
        # The nets this part will carry, resolved BEFORE placement so the copper
        # test can allow them. A bypass cap must be allowed to sit on its own
        # rail; that is the whole reason it exists.
        own = {}
        for netname, nodes in nets.items():
            for rr, pin in nodes:
                if rr == ref:
                    own.setdefault(pin, netname)
        # PIN-LEVEL map, because the overlap permission belongs to each pad.
        pin_codes = {}
        allowed = {0}
        for pin, netname in own.items():
            ni = netobj.get(netname.replace('"', ""))
            if ni is not None:
                pin_codes[pin] = ni.GetNetCode()
                allowed.add(ni.GetNetCode())

        # ROTATION IS PART OF THE SEARCH, not a fixed preference. A 0402's
        # courtyard is 1.91 x 0.99 mm: the same part fits a 1.2 mm horizontal
        # slot upright and a 0.7 mm vertical slot on its side. Searching only
        # the declared orientation reported eight 0402s as "no free courtyard"
        # while the front side still had a 22.50 x 1.25 mm strip -- the parts
        # were not homeless, my search never turned them over. The declared
        # rotation is tried first so the preference still wins when both fit.
        for rot in (base_rot, (base_rot + 90) % 360):
            if best is not None:
                break
            fp.SetOrientationDegrees(rot)
            c = court_rect(fp)
            hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
            offs = pad_offsets(fp)          # measured at the footprint's origin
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
                    gp = SIDE_GAP + GROW
                    for jy in range(ny_):
                        gy = gy0 + jy * step
                        for ix in range(nx_):
                            gx = gx0 + ix * step
                            r = (gx - hw, gy - hh, gx + hw, gy + hh)
                            # Cheap test first: courtyards, O(1) via raster.
                            if not obs.court_ok(side, r, gp):
                                continue
                            # Copper IS consulted, but PER PAD, never over the whole courtyard.
                            #
                            # Two failures taught this. Passing `{0}` as
                            # `allowed` made every candidate collide with the
                            # part's OWN future nets, which are knowable from
                            # the netlist before placement -- that is why
                            # `allowed` is now built from `own`. Then testing
                            # copper across the full 1.91 x 0.99 mm courtyard
                            # found a foreign track somewhere in that rectangle
                            # on every position of this fully routed board, so
                            # nothing was ever placed (0 of 26, twice). A part's
                            # copper is its pads, so that is what gets tested.
                            if not pads_ok_at(obs, side, offs, gx, gy,
                                              allowed, COPPER_GAP,
                                              EDGE_ALLOW,
                                              pin_codes=pin_codes):
                                continue
                            d = (gx - bx) ** 2 + (gy - by) ** 2
                            if d < bestd:
                                best, bestd = (gx, gy, r, side, rot), d
                if best is not None:
                    break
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

        # Rebuild the obstacle model FROM THE BOARD rather than registering the
        # part by hand. The hand registration used the courtyard measured BEFORE
        # `Flip()` and `SetPosition`, so on the back side it marked a rectangle
        # the part no longer occupied -- measured as C1201 and C1202 landing on
        # SW1301's pads after the model said the space was clear. Rebuilding
        # costs ~1.3 s per part and cannot disagree with the board, which is the
        # only property that matters here.
        obs = Obstacles().build(board)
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
        # THE COURTYARD GAP IS A PREFERENCE, NOT A RULE. DRC's
        # courtyards_overlap tests zero gap; the 0.20 mm here is assembly
        # clearance. Pass one insists on SIDE_GAP+GROW and rightly refuses,
        # but measured afterwards, six of the eleven refusals fit at 0.20 and
        # one at 0.10 -- so pass two escalates down a ladder instead of
        # giving up on the stricter number. GROW is only needed where a raster
        # cell could straddle a gap, i.e. at the top of the ladder.
        gp = SIDE_GAP + GROW
        own2 = {}
        for netname, nodes in nets.items():
            for rr, pin in nodes:
                if rr == ref:
                    own2.setdefault(pin, netname)
        allowed2 = {0}
        pin_codes2 = {}
        for pin, netname in own2.items():
            ni = netobj.get(netname.replace('"', ""))
            if ni is not None:
                pin_codes2[pin] = ni.GetNetCode()
                allowed2.add(ni.GetNetCode())
        for gp in (SIDE_GAP + GROW, SIDE_GAP, SIDE_GAP / 2.0, 0.0):
            if slot:
                break
            for rot in (ROT.get(ref, 0), (ROT.get(ref, 0) + 90) % 360):
                if slot:
                    break
                fp.SetOrientationDegrees(rot)
                # THE BODY MUST STAY INSIDE THE ROTATION LOOP. It was dedented
                # when first written, so pass two only ever searched the SECOND
                # rotation -- `court_rect`/`pad_offsets` were computed after the
                # loop had already run to completion. That silently disabled the
                # rotation search that had taken pass one from 18 to 24 parts.
                c = court_rect(fp)
                hw, hh = (c[2] - c[0]) / 2.0, (c[3] - c[1]) / 2.0
                offs2 = pad_offsets(fp)
                for side in ("F", "B"):
                    ny_ = int((H - 2 * edge - 2 * hh) / 0.1) + 1
                    nx_ = int((W - 2 * edge - 2 * hw) / 0.1) + 1
                    for jy in range(ny_):
                        gy = edge + hh + jy * 0.1
                        for ix in range(nx_):
                            gx = edge + hw + ix * 0.1
                            r = (gx - hw, gy - hh, gx + hw, gy + hh)
                            if not obs.court_ok(side, r, gp):
                                continue
                            if not pads_ok_at(obs, side, offs2, gx, gy,
                                              allowed2, COPPER_GAP,
                                              EDGE_ALLOW,
                                              pin_codes=pin_codes2):
                                continue
                            slot = (gx, gy, r, side, rot)
                            break
                        if slot:
                            break
                    if slot:
                        break
        if slot is None:
            still.append((ref, "no free space on either side, either "
                               "rotation, down to 0.1 mm, with copper counted"))
            continue
        gx, gy, r, side, rot = slot
        fp.SetOrientationDegrees(rot)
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
        obs = Obstacles().build(board)      # same rule as the main pass
        placed_ok.append((ref + ("~" if rot != ROT.get(ref, 0) else ""),
                          gx, gy, side))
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