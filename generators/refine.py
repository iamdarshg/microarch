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
        return None, {}
    centres = {}
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
        c = bb.GetCenter()
        centres[p.GetNumber()] = (c.x / MM, c.y / MM)
    if not xs:
        return None, {}
    return (min(xs), min(ys), max(xs), max(ys)), centres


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
        self.geom = {ref: _pad_geometry(p) for ref, p in footprints.items()}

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
        x, y, rot = self.pos[ref]
        px, py = _rot_pad(centres[pin], rot)
        return (x + px, y + py)

    def rect_at(self, ref, x, y, rot):
        r = _rot_rect(self.geom[ref][0], rot)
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

    def _add(self, ref, x, y, rot):
        r = self.rect_at(ref, x, y, rot)
        for k in self._cells(r):
            self.grid[self.side[ref]].setdefault(k, set()).add(ref)

    def _remove(self, ref):
        r = self.rect_at(ref, *self.pos[ref])
        for k in self._cells(r):
            s = self.grid[self.side[ref]].get(k)
            if s:
                s.discard(ref)

    def collides(self, ref, x, y, rot, pad=0.0):
        """True if the moved part would touch any OTHER part on the same side."""
        r = self.rect_at(ref, x, y, rot)
        seen = set()
        for k in self._cells((r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad)):
            for other in self.grid[self.side[ref]].get(k, ()):
                if other == ref or other in seen:
                    continue
                seen.add(other)
                o = self.rect_at(other, *self.pos[other])
                if not (r[2] + pad <= o[0] or o[2] + pad <= r[0] or
                        r[3] + pad <= o[1] or o[3] + pad <= r[1]):
                    return True
        return False


def refine(comps, nets, footprints, fixed, iters=300000, seed=1, verbose=True):
    rnd = random.Random(seed)
    b = Board(comps, nets, footprints, fixed)
    b.build_index()

    # Sanity-check the INPUT at zero pad: the packer guarantees non-touching pad
    # rectangles using its own 0.15 mm ring, which can leave two BOUNDING boxes
    # overlapping in a corner without any pad touching anything. That is legal,
    # and rejecting it would fail on a board the checker accepts.
    bad = [r for r in b.pos if b.collides(r, *b.pos[r], pad=0.0)]
    if bad:
        raise AssertionError("input placement already has overlaps: %s" % bad[:6])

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
    final = b.total_cost()
    if verbose:
        print("annealed cost %.1f -> %.1f (%.1f%% of start)"
              % (start, final, 100.0 * final / max(1e-9, start)), flush=True)

    out = {r: (round(x, 2), round(y, 2), int(rot), b.side[r])
           for r, (x, y, rot) in b.pos.items()}
    bad = [r for r in b.pos if b.collides(r, *b.pos[r], pad=0.0)]
    if bad:
        raise AssertionError("refined placement has overlaps: %s" % bad[:6])
    return out
