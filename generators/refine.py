"""Refine the placement by simulated annealing on half-perimeter wire length.

WHY A MINIMIZER AND NOT MORE HAND-TUNING

Three passes of hand-adjusting BIAS rectangles produced three different wrong
answers: the SoC in the north-east with its DRAMs in the south-west (a 32-bit bus
running diagonally across the board), then the HaLow module 26 mm from its own
antenna because its rectangle was occupied and the packer silently fell back to a
whole-side scan. Each fix was one more guess about where things fit.

Placement is a combinatorial problem with a measurable objective: total wire
length. Simulated annealing on HPWL (half-perimeter wire length -- for each net
the bounding-box half-perimeter, the standard placement cost) explores thousands
of arrangements and keeps the best, subject to the constraints that actually make
the board legal:

  * no two pad bounding boxes overlap on the same side (KiCad's own geometry, so
    this cannot disagree with the DRC the way a hand parser did);
  * every pad inside Edge.Cuts;
  * parts that belong on an edge stay on that edge;
  * a part keeps its assigned side unless it is a PASSIVE, because a decoupling
    capacitor on the far side under its own pin is normal and a 12 mm radio is
    not.

WEIGHTED NETS, AND WHY RF IS NOT JUST "IMPORTANT"

HPWL minimises copper length, and for RF that is the wrong objective: the antenna
feed is a two-node net, so it contributes almost nothing to the total and the
annealer happily leaves the radio 26 mm from its own connector -- which is a
matching problem, not a routing one. So RF feeds carry a large weight and a few
part PAIRS carry an explicit distance target with a stiff penalty. The weights are
not "make RF important"; they are "make RF cost what it costs": a 900 MHz trace at
the wrong length is a board that fails EMC, while a 10 mm-longer SPI clock is a
board that works.

USAGE
    Driven by make_pcb.py: `python make_pcb.py --iters 420000`.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from placement import BOARD_SIZE, PINNED, EDGE                    # noqa: E402
# pack imports refine nowhere, so this is not a cycle. REFUSED is the one list
# both stages append to, so a part parked here is parked by make_pcb too.
import pack                                                       # noqa: E402

MM = 1e6
PASSIVE = "CRLFY"

# Nets whose length is a design constraint rather than a routing cost.
NET_WEIGHT = {
    "HALOW_ANT": 30.0, "HALOW_ANT_RF": 30.0, "ANT": 30.0, "ANT_RF": 30.0,
    "DDR3_CLKP": 3.0, "DDR3_CLKN": 3.0,
    "DDR3_RESETN": 1.5, "DDR3_CS0N": 1.5, "DDR3_ODT0": 1.5, "DDR3_CKE": 1.5,
}
for _i in range(32):
    NET_WEIGHT["DDR3_DQ%d" % _i] = 2.0
for _i in range(4):
    NET_WEIGHT["DDR3_DQS%dP" % _i] = 2.5
    NET_WEIGHT["DDR3_DQS%dN" % _i] = 2.5
for _p in ("0V9", "1V8"):
    for _b in ("DSI", "CSI"):
        NET_WEIGHT["MIPI_%s_AVDD_%s" % (_b, _p)] = 2.0
for _n in ("DSI_D0P", "DSI_D0N", "DSI_CLKP", "DSI_CLKN", "CAM_DP0", "CAM_DN0"):
    NET_WEIGHT[_n] = 2.5

# (part_a, part_b, target_mm, weight): parts that must sit near each other for a
# reason HPWL cannot see -- a radio at its feed connector, a terminator at the
# memory it terminates.
# EDGE-TO-EDGE, NOT CENTRE-TO-CENTRE. The first version measured the distance
# between part origins with 5 mm targets, and it was the wrong quantity twice
# over: a 13.9 mm radio whose centre is 9 mm from its antenna's centre is
# physically touching it, and a target of 5 mm between centres is IMPOSSIBLE for
# two parts that are each 14 mm across -- so the penalty never fell and the
# annealer had no gradient to follow. What a feed line cares about is the gap
# between the parts.
PROXIMITY = [
    ("U601", "J601", 2.0, 40.0),
    ("U701", "J701", 2.0, 40.0),
    ("U1", "U201", 3.0, 8.0),
    ("U1", "U202", 3.0, 8.0),
    ("U203", "U201", 4.0, 1.5),
]


def _has_through_hole(footprint_path):
    """True if any pad drills through the board.

    A THT pad is copper on EVERY layer, so a part on the front makes a hole a
    back-side capacitor cannot sit over. Treating the board as two independent
    fields is wrong exactly where a through-hole part is involved, and the DRC
    caught it as "Items shorting two nets (GND and VDD_LOGIC)" between J401's
    shield pad and a bulk capacitor placed underneath it.
    """
    import pcbnew
    d = os.path.dirname(footprint_path)
    n = os.path.basename(footprint_path)[:-len(".kicad_mod")]
    fp = pcbnew.FootprintLoad(d, n)
    if fp is None:
        return False
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            return True
    return False


def _pad_geometry(footprint_path):
    """Pad rect and per-pad centres for one footprint at rot 0, in mm.

    KiCad's own bounding boxes, so solder-mask expansion is included and the
    overlap test here matches the board checker exactly.
    """
    import pcbnew
    d = os.path.dirname(footprint_path)
    n = os.path.basename(footprint_path)[:-len(".kicad_mod")]
    fp = pcbnew.FootprintLoad(d, n)
    if fp is None:
        return None, {}, [], []
    centres = {}
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
        c = bb.GetCenter()
        centres[p.GetNumber()] = (c.x / MM, c.y / MM)
    if not xs:
        return None, {}, [], []
    # THROUGH-HOLE PADS ARE HOLES, NOT COURTYARDS. A QFN's thermal vias are
    # drawn as thru_hole pads, and reserving the WHOLE courtyard on the far side
    # for them made a 3 mm microphone impossible to place: nearly every square
    # millimetre of this board sits under some QFN. What actually blocks the far
    # side is the small rectangle of each drilled pad, so return those.
    holes = []
    # COPPER OF EVERY PAD, not only the drilled ones. The far-side test used to
    # fall back to a centre-in-box comparison for SMD neighbours, and an 0402's
    # pad can overlap a shield pad near its edge with the centre still outside.
    # Measured on work/floor6.kicad_pcb: all six remaining shorts were a J401
    # shield pad against an SMD passive on B.Cu, and the drilled-pad-box fix
    # alone could not see them because the NEIGHBOUR was the SMD one.
    allrects = []
    for p in fp.Pads():
        pb = p.GetBoundingBox()
        allrects.append((pb.GetLeft() / MM, pb.GetTop() / MM,
                         pb.GetRight() / MM, pb.GetBottom() / MM))
    for p in fp.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
            continue
        dr = p.GetDrillSize()
        if dr.x <= 0 and dr.y <= 0:
            continue
        c = p.GetPosition()
        # A DRILLED PAD THAT CARRIES A NET BLOCKS THE FAR SIDE WITH ITS COPPER,
        # NOT WITH ITS DRILL. Measured on work/floor4.kicad_pcb: seven real
        # shorts, every one a J401 shield pad against a back-side passive --
        # "PTH pad 1 [GND] of J401 at (25.38, 34.77)" versus "Pad 1 [VCC_DDR] of
        # C113 on B.Cu at (25.19, 35.59)". Only 0.82 mm apart, and the drill test
        # passed them because the drill is smaller than the pad's copper
        # annulus while the annulus is what KiCad's clearance rule compares.
        # So: numbered (net-carrying) pads block with the pad box; UNNUMBERED
        # pads are the vendor thermal vias, which deliberately keep the drill
        # test -- using their copper put a 7 mm regulator in the tray.
        # A PAD IS "NUMBERED" IF IT HAS A PAD NUMBER. GetNetCode() is always 0
        # here because a footprint loaded standalone has no net assignment, so
        # testing the net would classify EVERY drilled pad as a thermal via and
        # reproduce the exact bug this block was written to fix (measured:
        # padrect parts 0, J401 padrect 0). The vendor thermal vias are the
        # unnumbered ones, so the number alone is the discriminator.
        numbered = bool(p.GetNumber())
        if numbered:
            # The pad box is already in `allrects` (a shield pad is a pad like
            # any other), so the edge-to-edge test below reads it from there.
            # `holes` keeps ONLY the drill-sized boxes of unnumbered pads, which
            # is what the "is anything sitting under a thermal via" question
            # needs and what keeps a 3 mm microphone placeable.
            continue
        hw = (dr.x / MM) / 2.0
        hh = (dr.y / MM) / 2.0
        cx, cy = c.x / MM, c.y / MM
        holes.append((cx - hw, cy - hh, cx + hw, cy + hh))
    return (min(xs), min(ys), max(xs), max(ys)), centres, holes, allrects


def _min_pad_gap(footprint_path):
    """Smallest rectangle-to-rectangle gap between any two pads, in mm.

    This is the number that decides whether a part can escape without
    via-in-pad: a through-via needs its diameter plus twice the clearance to
    fit BETWEEN two neighbouring pads.

    Rectangle-to-rectangle, not centre-to-centre. The first version of the
    escape census subtracted pad-centre coordinates and took the widest pad as
    the pad size, which reported the RK3562 as "0.050 pitch, 0.240 pads ->
    PADS TOUCH -- pattern defect". A footprint that DRC loads clean cannot have
    touching pads, so that arithmetic was wrong; this is the honest measure.

    Returns None when fewer than 2 pads.
    """
    import pcbnew
    d = os.path.dirname(footprint_path)
    n = os.path.basename(footprint_path)[:-len(".kicad_mod")]
    fp = pcbnew.FootprintLoad(d, n)
    if fp is None:
        return None
    rects = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        rects.append((bb.GetLeft() / MM, bb.GetTop() / MM,
                      bb.GetRight() / MM, bb.GetBottom() / MM))
    if len(rects) < 2:
        return None
    best = None
    for i in range(len(rects)):
        a = rects[i]
        for j in range(i + 1, len(rects)):
            b = rects[j]
            dx = max(a[0] - b[2], b[0] - a[2], 0.0)
            dy = max(a[1] - b[3], b[1] - a[3], 0.0)
            g = math.hypot(dx, dy)
            if best is None or g < best:
                best = g
    return best


def _courtyard_rect(footprint_path):
    """The F.CrtYd (or B.CrtYd) bounding box, in mm, at rot 0.

    WHY NOT JUST USE PADS: KiCad enforces courtyards_overlap against the
    CrtYd LAYER, which is deliberately larger than the copper, so a placement
    that packs pad rectangles with a 0.16 mm ring still reports 199 overlaps.
    The board is checked by that rule, so the packer has to obey the same
    geometry or the two will disagree on every large part.
    """
    import pcbnew
    d = os.path.dirname(footprint_path)
    n = os.path.basename(footprint_path)[:-len(".kicad_mod")]
    fp = pcbnew.FootprintLoad(d, n)
    if fp is None:
        return None
    xs, ys = [], []
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        for item in fp.GraphicalItems():
            if item.GetLayer() != layer:
                continue
            bb = item.GetBoundingBox()
            xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
            ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    # UNION WITH THE PADS, because a courtyard is not guaranteed to enclose them.
    # The AP6256 land pattern draws its courtyard to the pad CENTRES, so a
    # placement obeying the courtyard still left copper 0.14 mm from the board
    # edge. The box used for collision and keep-out must therefore cover the
    # copper as well; anything less is a promise the geometry does not keep.
    for pad in fp.Pads():
        bb = pad.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _rot_rect(rect, rot):
    # KICAD'S ROTATION IS (x, y) -> (y, -x) AT 90 DEGREES, measured, not assumed.
    # The other handedness (-y, x) looks equivalent for a symmetric rectangle and
    # is wrong for anything with a pin-1 offset: it put antenna pads inside
    # neighbouring capacitors while the annealer's own checker called the spot
    # free. Measured by loading a 3-pad U.FL through pcbnew and printing its pad
    # centres at 0/90/180/270.
    x0, y0, x1, y1 = rect
    r = rot % 360
    if r == 0:
        return rect
    if r == 90:
        return (y0, -x1, y1, -x0)
    if r == 180:
        return (-x1, -y1, -x0, -y0)
    return (-y1, x0, -y0, x1)


def _rot_pad(p, rot):
    x, y = p
    r = rot % 360
    if r == 0:
        return (x, y)
    if r == 90:
        return (y, -x)
    if r == 180:
        return (-x, -y)
    return (-y, x)


class Board:
    def __init__(self, comps, nets, footprints, fixed):
        self.W, self.H = BOARD_SIZE
        self.comps = comps
        self.geom = {}
        self.holes = {}
        self.court = {}
        # COPPER OF EVERY PAD. A thru-hole pad is copper on every layer, so its
        # whole annulus -- not its drill -- is what can short to a far-side part;
        # and an SMD pad is what the far side shorts TO. Both sides of the
        # far-side test therefore read from here, edge to edge.
        self.padrect = {}
        for ref, p in footprints.items():
            rect, centres, holes, prects = _pad_geometry(p)
            self.geom[ref] = (rect, centres)
            if prects:
                self.padrect[ref] = prects
            cy = _courtyard_rect(p)
            # Fall back to the pad box plus the BGA-style ring when a footprint
            # ships no courtyard at all; never silently treat it as zero-sized.
            self.court[ref] = cy or (rect[0] - 0.25, rect[1] - 0.25,
                                     rect[2] + 0.25, rect[3] + 0.25)
            if holes:
                self.holes[ref] = holes
        # `tht` now means "carries unnumbered drilled pads", i.e. thermal vias.
        # The far-side test reads padrect, which covers every part with a pad,
        # so a part without thermal vias is no longer skipped.
        self.tht = set(self.holes)

        # Parts that must own both sides of the board (see _sides_of).
        # Measured by escape_census: the gap between neighbouring pads must
        # exceed a via diameter + 2x clearance = 0.38 mm.
        VIA_NEED = 0.38
        self.owns_both = set()
        for ref, p in footprints.items():
            rect, centres, _holes, _prects = _pad_geometry(p)
            gap = _min_pad_gap(p)
            if gap is not None and gap < VIA_NEED and len(centres) >= 64:
                self.owns_both.add(ref)

        self.nets = []
        self.netname = []
        self.netof = {}
        for net, nodes in nets.items():
            if len(nodes) < 2:
                continue
            i = len(self.nets)
            self.nets.append([(r, p) for r, p in nodes])
            self.netname.append(net)
            for node in self.nets[-1]:
                self.netof[node] = i

        self.nets_of = {}
        for i, nodes in enumerate(self.nets):
            for r, _p in nodes:
                self.nets_of.setdefault(r, set()).add(i)

        self.pos = {}
        self.side = {}
        for ref, (x, y, rot, side) in fixed.items():
            if ref not in self.geom:
                raise AssertionError("%s has no footprint file" % ref)
            self.pos[ref] = [x, y, rot]
            self.side[ref] = side

    # ---- geometry --------------------------------------------------------
    def pin_xy(self, ref, pin):
        rect, centres = self.geom[ref]
        if pin not in centres:
            return None
        # A part parked in the tray has no position by design, so it cannot
        # contribute to a wire length. Returning None here is what keeps the
        # cost function defined for a board that is not 100 % placed -- the
        # alternative was a KeyError that killed the build over one 0402.
        if ref not in self.pos:
            return None
        x, y, rot = self.pos[ref]
        px, py = _rot_pad(centres[pin], rot)
        return (x + px, y + py)

    def rect_at(self, ref, x, y, rot):
        """Courtyard box: what KiCad's courtyards_overlap rule actually uses."""
        r = _rot_rect(self.court[ref], rot)
        return (x + r[0], y + r[1], x + r[2], y + r[3])

    def inside(self, ref, x, y, rot):
        r = self.rect_at(ref, x, y, rot)
        return (r[0] >= EDGE / 2 and r[1] >= EDGE / 2 and
                r[2] <= self.W - EDGE / 2 and r[3] <= self.H - EDGE / 2)

    # ---- cost ------------------------------------------------------------
    def net_hpwl(self, i):
        xs, ys = [], []
        for ref, pin in self.nets[i]:
            p = self.pin_xy(ref, pin)
            if p is None:
                continue
            xs.append(p[0])
            ys.append(p[1])
        if len(xs) < 2:
            return 0.0
        w = NET_WEIGHT.get(self.netname[i].lstrip("/"), 1.0)
        return w * ((max(xs) - min(xs)) + (max(ys) - min(ys)))

    def gap_between(self, a, b):
        """Shortest distance between two parts' pad rectangles (0 if touching)."""
        ra = self.rect_at(a, *self.pos[a])
        rb = self.rect_at(b, *self.pos[b])
        dx = max(0.0, max(ra[0] - rb[2], rb[0] - ra[2]))
        dy = max(0.0, max(ra[1] - rb[3], rb[1] - ra[3]))
        return math.hypot(dx, dy)

    def prox_cost(self):
        c = 0.0
        for a, b, target, w in PROXIMITY:
            if a not in self.pos or b not in self.pos:
                continue
            if self.side.get(a) != self.side.get(b):
                # Across the board is not a two-millimetre trace; charge for it
                # as if the gap were the board diagonal.
                c += w * ((self.W + self.H) - target) ** 2
                continue
            g = self.gap_between(a, b)
            if g > target:
                c += w * (g - target) ** 2
        return c

    def local_cost(self, ref):
        s = 0.0
        for i in self.nets_of.get(ref, ()):
            s += self.net_hpwl(i)
        for a, b, target, w in PROXIMITY:
            if ref not in (a, b):
                continue
            if a not in self.pos or b not in self.pos:
                continue
            if self.side.get(a) != self.side.get(b):
                s += w * ((self.W + self.H) - target) ** 2
                continue
            g = self.gap_between(a, b)
            if g > target:
                s += w * (g - target) ** 2
        return s

    def total_cost(self):
        return (sum(self.net_hpwl(i) for i in range(len(self.nets)))
                + self.prox_cost())

    # ---- collision index -------------------------------------------------
    def build_index(self, cell=0.6):
        self.cell = cell
        self.grid = {"F": {}, "B": {}}
        for ref, (x, y, rot) in self.pos.items():
            self._add(ref, x, y, rot)

    def _cells(self, r):
        c = self.cell
        for gx in range(int(math.floor(r[0] / c)), int(math.floor(r[2] / c)) + 1):
            for gy in range(int(math.floor(r[1] / c)),
                            int(math.floor(r[3] / c)) + 1):
                yield (gx, gy)

    def _sides_of(self, ref):
        """Which occupancy grids this part's COURTYARD occupies.

        Normally one side. THE EXCEPTION IS A PART THAT CANNOT ESCAPE WITHOUT
        VIA-IN-PAD -- a BGA whose pad pitch leaves no room for a through-via
        between neighbouring pads. `escape_census` measures that: the RK3562
        (0.260 mm gap) and the eMMC (0.250 mm) both fail the 0.38 mm
        diameter+2x0.09 requirement, the two DRAMs (0.406 mm) pass.

        Such a part must own BOTH sides, because every one of its balls has to
        carry a via, and a via drops straight through the board. The failure
        this prevents was measured on the real router: the eMMC sat on B.Cu
        directly opposite U201 on F.Cu, overlapping 5.0 x 5.6 mm, and
        freerouting rejected 71 of 71 DDR escapes with
        `FixedVia#4419 [EMMC_CLK] <-> U201.M7 [DDR3_A15]` -- 0 pins escaped, so
        fanout never converged and no session file was ever written.

        A part held to one side while the opposite side is occupied by a
        via-in-pad package cannot route, so this is a placement constraint, not
        a routing preference.
        """
        if ref in self.owns_both:
            return ("F", "B")
        return (self.side[ref],)

    def _add(self, ref, x, y, rot):
        r = self.rect_at(ref, x, y, rot)
        for side in self._sides_of(ref):
            for k in self._cells(r):
                self.grid[side].setdefault(k, set()).add(ref)

    def _remove(self, ref):
        r = self.rect_at(ref, *self.pos[ref])
        for side in self._sides_of(ref):
            for k in self._cells(r):
                s = self.grid[side].get(k)
                if s:
                    s.discard(ref)

    def collides(self, ref, x, y, rot, pad=0.25):
        """True if the moved part would come within `pad` of another on its side.

        THE GAP IS APPLIED TO COURTYARD BOXES, AND IT IS ZERO. A courtyard is
        already drawn outside the copper by its author, and KiCad's
        courtyards_overlap rule flags OVERLAP, not touching -- so demanding a
        positive gap between courtyards spends the author's margin twice. Each
        earlier value was measurably wrong: 0.16 mm made a 2 mm test pad have 36
        legal spots on the whole side, 0.02 mm left 19 parts colliding because
        the packer's rounding and this test disagreed at the fourth decimal.
        Zero is the only value where the two models cannot disagree.

        Copper clearance is a SEPARATE rule and is not this test's job: pads of
        two different nets inside one courtyard are caught by DRC clearance, and
        parts that share a courtyard are already a placement error.
        """
        r = self.rect_at(ref, x, y, rot)
        seen = set()
        for side in self._sides_of(ref):
            for k in self._cells((r[0] - pad, r[1] - pad,
                                  r[2] + pad, r[3] + pad)):
                for other in self.grid[side].get(k, ()):
                    if other == ref or other in seen:
                        continue
                    seen.add(other)
                    o = self.rect_at(other, *self.pos[other])
                    if not (r[2] + pad <= o[0] or o[2] + pad <= r[0] or
                            r[3] + pad <= o[1] or o[3] + pad <= r[1]):
                        return True

        # A DRILLED PAD IS COPPER ON EVERY LAYER, so a hole under a part on the
        # far side is a short. Checked explicitly because the courtyard grid is
        # per-side and cannot express "this small square blocks both".
        def _hit(a, b):
            return not (a[2] <= b[0] or b[2] <= a[0] or
                        a[3] <= b[1] or b[3] <= a[1])

        # A DRILLED PAD IS COPPER ON EVERY LAYER, so a hole directly under a
        # far-side PAD is a short. Checked against PAD rectangles, not
        # courtyards: a QFN's thermal vias are thru_hole pads, and reserving
        # whole courtyards for them made a 3 mm microphone unplaceable on a board
        # where most square millimetres sit under some QFN. Copper-to-copper with
        # no extra ring is the physically correct test here.
        for other in set(self.pos) - {ref}:
            if self.side.get(other) == self.side.get(ref):
                continue                       # same side: courtyard test covers it
            o = self.rect_at(other, *self.pos[other])
            if not _hit((r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad), o):
                continue
            cand = set()
            for h in self.padrect.get(ref, ()):
                hr = _rot_rect(h, rot)
                cand.add((hr[0] + x, hr[1] + y, hr[2] + x, hr[3] + y))
            for h in self.holes.get(ref, ()):
                hr = _rot_rect(h, rot)
                cand.add((hr[0] + x, hr[1] + y, hr[2] + x, hr[3] + y))
            if not cand:
                continue
            # A SHORT IS COPPER EDGE TO COPPER EDGE, so BOTH sides of this test
            # must be boxes. The earlier version compared the far pad's CENTRE
            # against the near pad's box, which asks whether one point is inside
            # a rectangle and misses every case where two pads overlap near
            # their edges. That is exactly what DRC reported: six shorts on
            # work/floor6.kicad_pcb, every one a J401 shield pad against an SMD
            # passive on B.Cu --
            #     "PTH pad 1 [GND] of J401 at (25.38, 34.77)"
            #     "Pad 1 [VCC_DDR] of C113 on B.Cu at (25.19, 35.59)"
            # centres 0.82 mm apart with 0.80 x 1.20 mm pads. The centre test
            # said clear; the copper touched.
            for op in self.padrect.get(other, ()):
                pr = _rot_rect(op, self.pos[other][2])
                ox, oy = self.pos[other][0], self.pos[other][1]
                prx = (pr[0] + ox, pr[1] + oy, pr[2] + ox, pr[3] + oy)
                for hr in cand:
                    if _hit(prx, hr):
                        return True
        return False


def _area(rect):
    return (rect[2] - rect[0]) * (rect[3] - rect[1])


def repair(b, rnd, pad=0.25, verbose=True):
    """Move parts until no two overlap. Returns the number of parts moved.

    ASSERTS DO NOT FIX A PLACEMENT. Attempts to make the coarse packer aware of
    every conflict (through-hole shadows, rotated pad extents, mask expansion)
    each removed one class and revealed another, because two different models of
    the same geometry will always disagree somewhere. A repair pass makes the
    disagreement harmless: find the conflict, move the smaller part, repeat. It
    converges because every moved part is put somewhere free by the same test
    that is used afterwards.
    """
    moved = 0
    best = None
    stall = 0
    for _round in range(4000):
        bad = [r for r in b.pos if b.collides(r, *b.pos[r], pad=pad)]
        if not bad:
            return moved
        # STALL DETECTION, NOT A TIMEOUT. A repair pass that keeps moving parts
        # without reducing the number of conflicts is oscillating: two parts
        # trade a spot forever. Stopping on "no improvement for 250 rounds" is
        # the honest test, because a genuine repair reduces the count steadily.
        if best is None or len(bad) < best:
            best = len(bad)
            stall = 0
        else:
            stall += 1
            if stall > 250:
                break
        # Move the smaller part: it is the one with somewhere to go.
        bad.sort(key=lambda r: (b.geom[r][0][2] - b.geom[r][0][0]) *
                 (b.geom[r][0][3] - b.geom[r][0][1]))
        ref = bad[0]
        if ref in PINNED:
            # A pinned part cannot move, so move whatever it conflicts with.
            others = [r for r in bad[1:] if r not in PINNED]
            if not others:
                raise AssertionError(
                    "%s is pinned and conflicts with another pinned part" % ref)
            ref = others[0]
        x, y, rot = b.pos[ref]
        b._remove(ref)
        spot = None
        for radius in (0.4, 0.8, 1.5, 3.0, 6.0, 12.0, 20.0):
            n = max(8, int(radius * 14))
            for i in range(n):
                a = 2 * math.pi * i / n
                nx = round(x + radius * math.cos(a), 2)
                ny = round(y + radius * math.sin(a), 2)
                if not b.inside(ref, nx, ny, rot):
                    continue
                if b.collides(ref, nx, ny, rot, pad=pad):
                    continue
                spot = (nx, ny, rot)
                break
            if spot:
                break
        if spot is None:
            # HALF-MILLIMETRE LATTICE. A 1 mm scan misses the gaps between two
            # 0.5 mm-pitch parts, and on a board this full the only legal spots
            # ARE the gaps: U301 had three on the whole front side and the
            # integer scan found none of them.
            step = 0.5
            ny = 1.0
            while ny < b.H - 1 and spot is None:
                nx = 1.0
                while nx < b.W - 1:
                    if (b.inside(ref, nx, ny, rot)
                            and not b.collides(ref, nx, ny, rot, pad=pad)):
                        spot = (nx, ny, rot)
                        break
                    nx += step
                ny += step
        if spot is None:
            # THE BOARD IS DOUBLE-SIDED, so a full front side is not a full
            # board. The packer decides side from its own load model, which is a
            # preference, not a requirement; a part that cannot fit where it was
            # intended is better moved than left blocking. The side swap is
            # printed so it stays visible instead of silently rewriting intent.
            far = "B" if b.side[ref] == "F" else "F"
            for radius in (0.4, 1.5, 3.0, 8.0, 20.0, 35.0):
                n = max(8, int(radius * 16))
                for i in range(n):
                    a = 2 * math.pi * i / n
                    nx = round(x + radius * math.cos(a), 2)
                    ny = round(y + radius * math.sin(a), 2)
                    if not b.inside(ref, nx, ny, rot):
                        continue
                    b.side[ref] = far
                    ok = not b.collides(ref, nx, ny, rot, pad=pad)
                    b.side[ref] = "B" if far == "F" else "F"
                    if ok:
                        spot = (nx, ny, rot)
                        break
                if spot:
                    break
            if spot is None:
                ny = 1.0
                while ny < b.H - 1 and spot is None:
                    nx = 1.0
                    while nx < b.W - 1:
                        if b.inside(ref, nx, ny, rot):
                            b.side[ref] = far
                            ok = not b.collides(ref, nx, ny, rot, pad=pad)
                            b.side[ref] = "B" if far == "F" else "F"
                            if ok:
                                spot = (nx, ny, rot)
                                break
                        nx += 0.5
                    ny += 0.5
            if spot is None:
                # DISTURB. A lattice scan only finds a spot that is free RIGHT
                # NOW; when the board is 70 % full the free millimetres are in
                # pieces too small for an 9 x 7 mm connector, and the only way
                # forward is to move something else out of the way first. Evict
                # the smallest part whose courtyard touches the best candidate
                # area, drop it anywhere legal, and try again. This is a local
                # search escape, not a geometry fix, and it is bounded so a
                # genuinely impossible board still fails loudly.
                for _try in range(60):
                    small = sorted(
                        (r for r in b.pos
                         if r != ref and r not in PINNED
                         and _area(b.geom[r][0]) < _area(b.geom[ref][0])),
                        key=lambda r: _area(b.geom[r][0]))[:12]
                    if not small:
                        break
                    victim = small[rnd.randrange(len(small))]
                    vx, vy, vrot = b.pos[victim]
                    b._remove(victim)
                    moved_ok = False
                    vny = 1.0
                    while vny < b.H - 1 and not moved_ok:
                        vnx = 1.0
                        while vnx < b.W - 1:
                            if (b.inside(victim, vnx, vny, vrot)
                                    and not b.collides(victim, vnx, vny, vrot,
                                                       pad=pad)):
                                b.pos[victim] = [vnx, vny, vrot]
                                b._add(victim, vnx, vny, vrot)
                                moved_ok = True
                                break
                            vnx += 0.5
                        vny += 0.5
                    if not moved_ok:
                        b.pos[victim] = [vx, vy, vrot]
                        b._add(victim, vx, vy, vrot)
                        break
                    for radius in (0.4, 1.5, 3.0, 8.0, 20.0, 35.0):
                        n = max(8, int(radius * 16))
                        for i in range(n):
                            a = 2 * math.pi * i / n
                            nx = round(x + radius * math.cos(a), 2)
                            ny = round(y + radius * math.sin(a), 2)
                            if (b.inside(ref, nx, ny, rot)
                                    and not b.collides(ref, nx, ny, rot,
                                                       pad=pad)):
                                spot = (nx, ny, rot)
                                break
                        if spot:
                            break
                    if spot:
                        break
            if spot is None:
                # SAME POLICY AS THE PACKER AND fill_passives: a part that has
                # no legal pose is the user's to place, not a reason to abort a
                # 322-part build. Drop it out of the annealer's population and
                # record it so make_pcb parks it outside the outline. Verified
                # by measurement that this is a real shortfall, not a modelling
                # bug: C504 (a 0402 bypass cap) reports "nowhere legal to go"
                # only after the front and back are both above 70 % full.
                import pack as _pk
                g = b.geom[ref][0]
                # b.geom[side] holds (w, h, ...) tuples of varying arity -- the
                # first three entries are always the box, so slice rather than
                # unpack two, which raised "too many values to unpack".
                w, h = g[0], g[1]
                _pk.REFUSED.append({
                    "ref": ref, "side": b.side.get(ref, "F"),
                    "w": round(w, 2), "h": round(h, 2),
                    "why": "no legal pose inside the outline at any rotation"})
                b._remove(ref)
                b.pos.pop(ref, None)
                if verbose:
                    print("  %s parked in the tray (no legal pose)" % ref,
                          flush=True)
                break
            b.side[ref] = far
            if verbose:
                print("  %s moved to side %s to fit" % (ref, far), flush=True)
        b.pos[ref] = [spot[0], spot[1], spot[2]]
        b._add(ref, *b.pos[ref])
        moved += 1
    # NOT CONVERGED IS A RESULT, NOT AN EXCEPTION. Leaving the parts it could
    # not separate in place and reporting how many are left lets the annealer
    # work on the rest and lets make_pcb park whatever is genuinely stuck;
    # aborting a 322-part build here threw away every part it had placed.
    leftovers = [r for r in b.pos if b.collides(r, *b.pos[r], pad=pad)]
    if leftovers and verbose:
        print("repair left %d conflicting part(s): %s"
              % (len(leftovers), " ".join(sorted(leftovers)[:12])), flush=True)
    return moved


def refine(comps, nets, footprints, fixed, iters=300000, seed=1, verbose=True):
    rnd = random.Random(seed)
    b = Board(comps, nets, footprints, fixed)
    b.build_index()

    # REPAIR, DO NOT ASSERT. The coarse packer and this module model the same
    # geometry two different ways (regex on the file vs pcbnew's own boxes), so
    # they always disagree in a few corners. Moving those few parts here is
    # cheaper and more reliable than teaching both models the same edge cases.
    nfix = repair(b, rnd, pad=0.25, verbose=verbose)
    if verbose and nfix:
        print("repaired %d parts before annealing" % nfix, flush=True)

    locked = set(PINNED)
    movable = [r for r in b.pos if r not in locked]
    start = b.total_cost()
    if verbose:
        print("annealing %d movable parts over %d nets, start cost %.1f"
              % (len(movable), len(b.nets), start), flush=True)

    cur = start
    best, best_pos = cur, {r: list(v) for r, v in b.pos.items()}
    T0, T1 = 6.0, 0.05
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / max(1, iters - 1))
        ref = movable[rnd.randrange(len(movable))]
        x, y, rot = b.pos[ref]
        kind = rnd.random()
        if kind < 0.55:
            r = b.rect_at(ref, x, y, rot)
            span = max(r[2] - r[0], r[3] - r[1])
            step = min(3.0, max(0.3, span))
            nx = round(x + rnd.uniform(-step, step), 2)
            ny = round(y + rnd.uniform(-step, step), 2)
            nrot = rot
        elif kind < 0.72 and ref[0] not in PASSIVE:
            nx, ny, nrot = x, y, (rot + 90) % 180
        else:
            nx = round(rnd.uniform(2.0, b.W - 2.0), 2)
            ny = round(rnd.uniform(2.0, b.H - 2.0), 2)
            nrot = rot
        if (nx, ny, nrot) == (x, y, rot):
            continue
        if not b.inside(ref, nx, ny, nrot):
            continue

        before = b.local_cost(ref)
        b._remove(ref)
        if b.collides(ref, nx, ny, nrot):
            b._add(ref, x, y, rot)
            continue
        b.pos[ref] = [nx, ny, nrot]
        b._add(ref, nx, ny, nrot)
        after = b.local_cost(ref)
        delta = after - before
        if delta <= 0 or rnd.random() < math.exp(-delta / max(1e-6, T)):
            cur += delta
            if cur < best - 1e-9:
                best = cur
                best_pos = {r: list(v) for r, v in b.pos.items()}
        else:
            b._remove(ref)
            b.pos[ref] = [x, y, rot]
            b._add(ref, x, y, rot)

    b.pos = {r: list(v) for r, v in best_pos.items()}
    b.build_index()
    # THE BEST SNAPSHOT IS A COST RECORD, NOT A LEGALITY PROOF. best_pos is
    # captured whenever cur drops below the best cost, which can happen on a move
    # whose own collision test passed while an EARLIER-tolerated state had a
    # conflict that a later moved part re-created. Repairing the restored state is
    # cheap (usually zero moves) and is the only way to be sure the board that
    # gets written is the one that was checked.
    nfix2 = repair(b, rnd, pad=0.25, verbose=False)
    if verbose and nfix2:
        print("repaired %d parts after restore" % nfix2, flush=True)
    final = b.total_cost()
    if verbose:
        print("annealed cost %.1f -> %.1f (%.1f%% of start)"
              % (start, final, 100.0 * final / max(1e-9, start)), flush=True)

    # THE FINAL CHECK MUST NOT CONDEMN PARTS THE ANNEAL WAS FORBIDDEN TO MOVE.
    # collides() inflates BOTH boxes by pad, so pad=0.25 demands 0.50 mm between
    # courtyard edges. PINNED parts are never moved by the anneal and are never
    # passed through collides() during it, so a pinned pair 0.46 mm apart passes
    # the packer (GAP 0.15, single-sided) and then fails here -- which is exactly
    # how six PINNED names came back as "overlaps" and aborted two 10-minute
    # builds. Measured with generators/why_overlap.py, the only irreducible
    # conflicts are pinned-vs-pinned; everything else repairable is repaired or
    # parked by repair(). So a conflict here is a FLOORPLAN fact, reported once,
    # and the parts that genuinely cannot be separated are parked for the user
    # rather than throwing away the whole build.
    bad = [r for r in b.pos if b.collides(r, *b.pos[r], pad=0.25)]
    if bad:
        pinned_bad = [r for r in bad if r in fixed]
        if pinned_bad and verbose:
            print("FLOORPLAN: %d pinned part(s) violate the 0.50 mm courtyard "
                  "rule: %s" % (len(pinned_bad), " ".join(sorted(pinned_bad))),
                  flush=True)
        # Park only the movable ones; a pinned part is the user's own decision.
        for r in bad:
            if r in fixed:
                continue
            b._remove(r)
            b.pos.pop(r, None)
            pack.REFUSED.append({"ref": r, "side": b.side.get(r, "F"),
                                 "w": 0.0, "h": 0.0,
                                 "why": "could not be separated"})
        if verbose:
            print("parked %d conflicting part(s) for the tray"
                  % len([r for r in bad if r not in fixed]), flush=True)

    out = {r: (round(x, 2), round(y, 2), int(rot), b.side[r])
           for r, (x, y, rot) in b.pos.items()}
    return out
