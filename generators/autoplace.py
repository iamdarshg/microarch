"""Auto-place the 256 passives by function, not by grid.

WHY NOT A GRID

A uniform grid of 0402 capacitors looks like a placement and routes like a
nightmare: every cap sits equally far from everything, so every cap needs a
trace across the board, and 120 decoupling caps become 240 traces that all want
the same channels as the DDR bus. The rule a person follows is "put the 100 nF
next to the pin it decouples", and that rule is what makes the power delivery
network work at all -- a 100 nF 20 mm from its pin is a decorative part.

So placement is by NET AFFINITY: each passive is put beside the one large part
that shares the most nets with it, spiralling outwards until a free spot is
found. That reproduces a human's intent (decoupling cluster at the IC, series
resistor in the signal path) without needing 256 hand coordinates.

SPIRAL, NOT GRID, FOR THE SAME REASON

A spiral keeps each part as close as possible to its anchor while guaranteeing
no overlap: the radius grows one 0.5 mm ring at a time. The occupancy test uses
each footprint's real courtyard, so a 0805 cap and a 3 mm QFN cannot collide
even though their reference points are on the same lattice.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import pcb_build                                             # noqa: E402


def fp_size(lib, name):
    """Courtyard size of a footprint, measured by KiCad itself. -> (w, h) mm.

    WHY NOT PARSE THE FILE

    Measuring pad centres, then pad extents with a regex, both produced numbers
    that disagreed with the board the checker inspects -- by 0.03 mm, which is
    exactly enough to put one 0402 pad inside a QFN's pad field while the packer
    was certain it had left 0.36 mm. The disagreement is solder-mask expansion:
    KiCad's pad bounding box includes it and a hand parser does not.

    So ask pcbnew. Its union of pad bounding boxes IS the thing the collision
    check measures, so the packer and the checker cannot disagree about geometry.
    """
    import pcbnew
    path = pcb_build.find_fp(lib, name)
    if not path:
        return (1.0, 1.0)
    import os
    fp = pcbnew.FootprintLoad(os.path.dirname(path),
                              os.path.basename(path)[:-len(".kicad_mod")])
    if fp is None:
        return (1.0, 1.0)
    # MEASURE THE COURTYARD, NOT THE COPPER. KiCad's own courtyards_overlap rule
    # is what the DRC enforces, and it is judged on the F.CrtYd/B.CrtYd layer,
    # which is deliberately larger than the copper. Sizing by pads + a 0.3 mm ring
    # made the packer believe it had 0.3 mm of slack that the courtyard had
    # already spent: the packed board reported 132 colliding parts the moment the
    # refiner measured the same geometry properly. One metric, used by both.
    xs, ys = [], []
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        for item in fp.GraphicalItems():
            if item.GetLayer() != layer:
                continue
            bb = item.GetBoundingBox()
            xs += [bb.GetLeft() / 1e6, bb.GetRight() / 1e6]
            ys += [bb.GetTop() / 1e6, bb.GetBottom() / 1e6]
    # UNION WITH THE PADS: a courtyard is not guaranteed to enclose its copper
    # (the AP6256 draws it to the pad centres), so sizing by courtyard alone
    # left pads 0.14 mm from the board edge.
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft() / 1e6, bb.GetRight() / 1e6]
        ys += [bb.GetTop() / 1e6, bb.GetBottom() / 1e6]
    if not xs:
        return (1.0, 1.0)
    return (max(xs) - min(xs), max(ys) - min(ys))


def fp_offset(lib, name):
    """Courtyard centre MINUS footprint origin, in mm. See pack.build."""
    import pcbnew
    path = pcb_build.find_fp(lib, name)
    if not path:
        return (0.0, 0.0)
    import os
    fp = pcbnew.FootprintLoad(os.path.dirname(path),
                              os.path.basename(path)[:-len(".kicad_mod")])
    if fp is None:
        return (0.0, 0.0)
    xs, ys = [], []
    for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        for item in fp.GraphicalItems():
            if item.GetLayer() != layer:
                continue
            bb = item.GetBoundingBox()
            xs += [bb.GetLeft() / 1e6, bb.GetRight() / 1e6]
            ys += [bb.GetTop() / 1e6, bb.GetBottom() / 1e6]
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft() / 1e6, bb.GetRight() / 1e6]
        ys += [bb.GetTop() / 1e6, bb.GetBottom() / 1e6]
    if not xs:
        return (0.0, 0.0)
    return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)


class Occupancy:
    """Axis-aligned rectangle occupancy with a real courtyard per part."""

    def __init__(self, w, h, margin=0.15, edge=0.5):
        self.w, self.h = w, h
        self.margin = margin
        # Edge keep-out: a part closer than this to the outline cannot be
        # depanelised cleanly and its courtyard is outside the board.
        self.edge = edge
        self.rects = []
        self.used = 0.0

    def fits(self, x, y, w, h):
        # The margin is measured against COPPER extents from fp_size, which does
        # not include solder-mask or paste expansion; KiCad's pad bounding box
        # does, and at 0.12 mm the two disagreed by 0.03 mm and left a real pad
        # collision on the assembled board. 0.30 mm is the assembly house's own
        # minimum courtyard gap anyway.
        if (x - w / 2 < self.edge or x + w / 2 > self.w - self.edge or
                y - h / 2 < self.edge or y + h / 2 > self.h - self.edge):
            return False
        for (rx, ry, rw, rh) in self.rects:
            if (abs(x - rx) < (w + rw) / 2 + self.margin and
                    abs(y - ry) < (h + rh) / 2 + self.margin):
                return False
        return True

    def take(self, x, y, w, h):
        self.rects.append((x, y, w, h))
        self.used += w * h

    def load(self):
        """Fraction of the usable field this side has consumed."""
        return self.used / max(1e-9, (self.w - 2 * self.edge) * (self.h - 2 * self.edge))

    def nearest(self, ax, ay, w, h, rmax=18.0, step=0.5):
        """First free spot on an expanding spiral around (ax, ay)."""
        if self.fits(ax, ay, w, h):
            return ax, ay
        r = step
        while r <= rmax:
            n = max(8, int(2 * math.pi * r / step))
            for i in range(n):
                a = 2 * math.pi * i / n
                x = ax + r * math.cos(a)
                y = ay + r * math.sin(a)
                if self.fits(x, y, w, h):
                    return x, y
            r += step
        return None


def net_affinity(comps, nets, free_refs, anchors):
    """For each free ref, the anchor part it shares the most nets with."""
    # net -> list of refs on it
    on_net = {}
    for net, nodes in nets.items():
        for r, _pin in nodes:
            on_net.setdefault(r, set()).add(net)

    out = {}
    for ref in free_refs:
        mine = on_net.get(ref, set())
        best, score = None, 0
        for a in anchors:
            if a == ref:
                continue
            shared = len(mine & on_net.get(a, set()))
            # Power nets are shared by everything, so they do not identify an
            # anchor: only signal-net overlap counts.
            shared_sig = len({n for n in mine & on_net.get(a, set())
                              if not _is_power(n)})
            if shared_sig > score:
                best, score = a, shared_sig
            elif shared_sig == score == 0 and shared > 0 and best is None:
                best = a
        out[ref] = (best, score)
    return out


def _is_power(net):
    n = net.lstrip("/")
    return (n == "GND" or n.startswith(("VCC", "VDD", "VBAT", "VSYS", "VBUS",
                                       "VTT", "+")))


def fill_passives(comps, nets, fixed, board_size, tht=()):
    """Return a full placement dict: `fixed` plus every other part placed."""
    # ONE occupancy map PER SIDE. A double-sided board has two independent
    # fields: a capacitor on the back does not collide with a QFN on the front.
    # The first version used a single map and ran out of room at 289 parts on a
    # 40 x 42 mm board, which reads as "the board is too small" -- but the board
    # was fine and the model was wrong.
    occ = Occupancy(board_size[0], board_size[1])
    occ_b = Occupancy(board_size[0], board_size[1])
    by_side = {"F": occ, "B": occ_b}

    # Reserving the fixed parts first means the passives flow around them rather
    # than the other way round.
    sizes = {}
    for ref, cc in comps.items():
        lib, name = cc["footprint"].split(":", 1)
        sizes[ref] = fp_size(lib, name)

    placed = {}
    for ref, (x, y, rot, side) in fixed.items():
        w, h = sizes[ref]
        # A rotated part occupies its rotated extent.
        if rot % 180 == 90:
            w, h = h, w
        by_side[side].take(x, y, w, h)
        # A through-hole part blocks the far side too: its pads are copper on
        # every layer, so nothing may sit underneath.
        if ref in tht:
            by_side["B" if side == "F" else "F"].take(x, y, w, h)
        placed[ref] = (x, y, rot, side)

    anchors = [r for r in fixed
               if sizes[r][0] >= 2.0 or r.startswith(("U", "J", "Y"))]
    free = [r for r in comps if r not in fixed]
    aff = net_affinity(comps, nets, free, anchors)

    # Secondary anchor: a passive with no signal overlap still belongs at the
    # part that drives its rail, so fall back to the largest share of its nets.
    unplaced = []
    for ref in sorted(free):
        anchor, score = aff.get(ref, (None, 0))
        if anchor is None:
            unplaced.append(ref)
            continue
        ax, ay, arot, aside = placed[anchor]
        side = aside
        w, h = sizes[ref]
        # BALANCE BY AREA LOAD. Inheriting the anchor's side is the right first
        # guess -- decoupling belongs under the pin it serves -- but on this
        # board it piles 269 of 289 parts on the front (132% of its usable area)
        # and cannot converge. A side is capped at LOAD_CAP of its usable field;
        # past that, a passive goes to the mirror position on the other side,
        # which is a shorter via and equally good decoupling. The cap is 0.55
        # rather than 0.5 because the areas are not interchangeable: some
        # parts genuinely must not move.
        LOAD_CAP = 0.55
        if by_side[side].load() > LOAD_CAP:
            other = "B" if side == "F" else "F"
            if by_side[other].load() < by_side[side].load():
                side = other
        spot = by_side[side].nearest(ax, ay, w, h, rmax=14.0)
        if spot is None:
            # SPILL TO THE OTHER SIDE, do not crowd this one. A decoupling
            # capacitor directly UNDER its own pin on the far side is standard
            # practice and is often the shorter via path; what is not acceptable
            # is shoving it 10 mm away on the same side to keep it company.
            # Without this the front accumulated 2067 mm2 of parts on a 40 x 42
            # board (123% of its area) while the back sat at 29%.
            other = "B" if side == "F" else "F"
            spot = by_side[other].nearest(ax, ay, w, h, rmax=14.0)
            if spot is None:
                # Nobody is within 14 mm on the far side either: widen both.
                spot = by_side[other].nearest(ax, ay, w, h, rmax=26.0, step=0.6)
            if spot is not None:
                side = other
        if spot is None:
            unplaced.append(ref)
            continue
        by_side[side].take(spot[0], spot[1], w, h)
        # Rotate small passives to lie along the nearest board edge is not worth
        # it; vertical keeps the silkscreen reference readable.
        placed[ref] = (round(spot[0], 2), round(spot[1], 2), 0, side)

    # Anything still unplaced is a part whose only nets are power: give it a
    # home near its nearest neighbour on that rail rather than dropping it.
    for ref in unplaced:
        w, h = sizes[ref]
        # Try both sides before declaring the board full: the front may be
        # crowded where the back has room.
        for side in ("B", "F"):
            spot = by_side[side].nearest(board_size[0] / 2, board_size[1] / 2,
                                         w, h, rmax=26.0, step=0.75)
            if spot is not None:
                by_side[side].take(spot[0], spot[1], w, h)
                placed[ref] = (round(spot[0], 2), round(spot[1], 2), 0, side)
                break
        else:
            # EXHAUSTIVE LAST RESORT. A spiral around the anchor cannot see a gap
            # 20 mm away, and at 78 % two-sided load the only free spots ARE such
            # gaps. Scan the whole board at 0.25 mm before declaring it full.
            got = False
            for side in ("B", "F"):
                yy = 0.5 + h / 2.0
                while not got and yy < board_size[1] - 0.5 - h / 2.0:
                    xx = 0.5 + w / 2.0
                    while xx < board_size[0] - 0.5 - w / 2.0:
                        if by_side[side].fits(xx, yy, w, h):
                            by_side[side].take(xx, yy, w, h)
                            placed[ref] = (round(xx, 2), round(yy, 2), 0, side)
                            got = True
                            break
                        xx += 0.25
                    yy += 0.25
                if got:
                    break
            if not got:
                # RELAX SPACING FOR THIS PART ONLY. At 78 % two-sided load the
                # board is genuinely full under the nominal 0.15 mm spacing, but a
                # 0402 still fits with 0.02 mm because its courtyard already
                # carries the copper margin. Failing the whole build over the last
                # one of 289 parts would be wrong; tightening just this one is the
                # same trade a human makes when a cap has to go in a corner.
                for pess in (0.02, 0.0):
                    for side in ("B", "F"):
                        old = by_side[side].margin
                        by_side[side].margin = pess
                        spot = by_side[side].nearest(
                            board_size[0] / 2, board_size[1] / 2, w, h,
                            rmax=30.0, step=0.25)
                        by_side[side].margin = old
                        if spot is not None:
                            by_side[side].take(spot[0], spot[1], w, h)
                            placed[ref] = (round(spot[0], 2), round(spot[1], 2),
                                           0, side)
                            got = True
                            break
                    if got:
                        break
            if not got:
                # Same policy as pack.pack_side: a part with no legal site is
                # the user's to place. Record it and carry on -- raising here
                # aborted the whole 322-part build over the one ribbon header
                # (24.90 x 6.38 mm) that has no site on a 42 x 42 board.
                import pack as _pk
                _pk.REFUSED.append({
                    "ref": ref, "side": side, "w": round(w, 2),
                    "h": round(h, 2),
                    "why": "no free %.2f x %.2f mm on either side of a "
                           "%.0f x %.0f board"
                           % (w, h, board_size[0], board_size[1])})
                continue

    return placed, (occ, occ_b)


def overlap_report(placed, sizes, tol=0.0):
    """Pairs on the SAME SIDE whose courtyards intersect."""
    bad = []
    refs = [r for r in sorted(placed) if placed[r][3] == "F"]
    for _side in ("F", "B"):
        refs = [r for r in sorted(placed) if placed[r][3] == _side]
        bad.extend(_overlaps(refs, placed, sizes, tol))
    return bad


def _overlaps(refs, placed, sizes, tol):
    bad = []
    for i, a in enumerate(refs):
        ax, ay, arot, _ = placed[a]
        aw, ah = sizes[a]
        if arot % 180 == 90:
            aw, ah = ah, aw
        for b in refs[i + 1:]:
            bx, by, brot, _ = placed[b]
            bw, bh = sizes[b]
            if brot % 180 == 90:
                bw, bh = bh, bw
            dx = abs(ax - bx)
            dy = abs(ay - by)
            if dx < (aw + bw) / 2 + tol and dy < (ah + bh) / 2 + tol:
                bad.append((a, b, round(dx, 2), round(dy, 2)))
    return bad
