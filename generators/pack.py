"""Resolve placement intent into coordinates, then pack the rest.

TWO PASSES, IN THIS ORDER

1. `EDGE_STACKS` -- parts that belong on a particular edge, in a particular
   order along it. They are laid out sequentially from a start offset using their
   real courtyard extents, so "U601 then J401 then SW401 then J402 down the west
   edge" becomes arithmetic instead of four guessed numbers. This is the pass
   that would have prevented both earlier collisions.

2. Lattice packing for everything else, largest first, trying both orientations.
   The SoC and the two DRAMs come first because their adjacency is the one
   constraint that decides whether the DDR bus routes.

`autoplace` then puts the passives beside the part they serve, by net affinity.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from placement import (BOARD_SIZE, EDGE, GAP, PINNED, SIDE_OF, ROT, ORDER,  # noqa
                       SIDES, BIAS)
import autoplace                                                     # noqa: E402

STEP = 0.25


def _dims(sizes, ref, rot):
    w, h = sizes[ref]
    return (h, w) if rot % 180 == 90 else (w, h)


def _clear(rects, x, y, w, h, gap):
    for (rx, ry, rw, rh) in rects:
        if (abs(x - rx) < (w + rw) / 2 + gap and
                abs(y - ry) < (h + rh) / 2 + gap):
            return False
    return True


def place_stack(stack, sizes, occupied):
    """Walk an edge stack: each part is put as close to the edge as it fits and
    after the previous one along the edge."""
    edge = stack["edge"]
    side = stack["side"]
    cursor = stack["start"]
    out = {}
    for ref in stack["order"]:
        w, h = _dims(sizes, ref, ROT.get(ref, 0) % 180)
        # Rotate a part 90 degrees when that makes it lie along the edge, which
        # is what a connector wants: its long axis parallel to the board edge.
        rot = ROT.get(ref, 0)
        if edge in ("west", "east") and w > h:
            w, h = h, w
            rot = (rot + 90) % 360
        for _attempt in range(200):
            if edge == "west":
                x = EDGE + w / 2
            elif edge == "east":
                x = BOARD_SIZE[0] - EDGE - w / 2
            else:
                raise AssertionError("edge %r not handled" % edge)
            y = cursor + h / 2
            if y + h / 2 > BOARD_SIZE[1] - EDGE:
                raise AssertionError(
                    "edge stack %r overflows the board at %s (y=%.1f)"
                    % (stack["order"], ref, cursor))
            if _clear(occupied, x, y, w, h, GAP):
                break
            cursor += STEP
        else:
            raise AssertionError("edge stack could not place %s" % ref)
        occupied.append((x, y, w, h))
        out[ref] = (round(x, 2), round(y, 2), rot)
        cursor = y + h / 2 + GAP
    return out


def _scan(rect, ref, sizes, rots, taken):
    """First free spot for `ref` inside `rect`, both orientations tried."""
    lo_x, lo_y = rect[0] + EDGE, rect[1] + EDGE
    hi_x, hi_y = rect[2] - EDGE, rect[3] - EDGE
    for rot in rots:
        w, h = _dims(sizes, ref, rot % 180)
        y = round(lo_y + h / 2, 2)
        while y + h / 2 <= hi_y + 1e-9:
            x = round(lo_x + w / 2, 2)
            while x + w / 2 <= hi_x + 1e-9:
                if _clear(taken, x, y, w, h, GAP):
                    return (x, y, rot, w, h)
                x = round(x + STEP, 2)
            y = round(y + STEP, 2)
    return None


def pack_side(refs, sizes, rot_map, occupied):
    out = {}
    taken = list(occupied)
    whole = (0.0, 0.0, BOARD_SIZE[0], BOARD_SIZE[1])
    for ref in refs:
        want = rot_map.get(ref, 0)
        rots = (want, (want + 90) % 360)
        # Bias rectangle first: that is where the design wants the part. Only if
        # it genuinely does not fit there does it fall back to the whole side.
        best = None
        if ref in BIAS:
            best = _scan(BIAS[ref], ref, sizes, rots, taken)
        if best is None:
            best = _scan(whole, ref, sizes, rots, taken)
        if best is None:
            raise AssertionError(
                "%s (%.2f x %.2f mm) does not fit on this side; "
                "%d rectangles already placed"
                % (ref, sizes[ref][0], sizes[ref][1], len(taken)))
        x, y, rot, w, h = best
        taken.append((x, y, w, h))
        out[ref] = (x, y, rot)
    return out, taken


def build(comps, nets, sizes):
    fixed = {}
    occupied = {"F": [], "B": []}

    for ref, (x, y, rot, side) in PINNED.items():
        if ref not in comps:
            raise AssertionError("PINNED names %s, absent from the netlist" % ref)
        w, h = _dims(sizes, ref, rot % 180)
        if (x - w / 2 < 0 or x + w / 2 > BOARD_SIZE[0] or
                y - h / 2 < 0 or y + h / 2 > BOARD_SIZE[1]):
            raise AssertionError(
                "%s pinned at (%.2f, %.2f) with %.2f x %.2f mm runs off the "
                "%.0f x %.0f board" % (ref, x, y, w, h,
                                       BOARD_SIZE[0], BOARD_SIZE[1]))
        if not _clear(occupied[side], x, y, w, h, GAP):
            raise AssertionError(
                "%s pinned at (%.2f, %.2f) overlaps another pinned part on %s"
                % (ref, x, y, side))
        occupied[side].append((x, y, w, h))
        fixed[ref] = (x, y, rot, side)

    for side in ("F", "B"):
        todo = [r for r in ORDER
                if r in comps and r not in fixed
                and (SIDE_OF.get(r) or SIDES.get(r, "F")) == side]
        got, occupied[side] = pack_side(todo, sizes,
                                       {r: ROT.get(r, 0) for r in todo},
                                       occupied[side])
        for ref, (x, y, rot) in got.items():
            fixed[ref] = (x, y, rot, side)

    loose = [r for r in comps if r not in fixed and r[0] not in "CRLFY"]
    if loose:
        raise AssertionError(
            "%d parts have no side assigned: %s" % (len(loose), loose[:10]))

    placed, occ = autoplace.fill_passives(comps, nets, fixed, BOARD_SIZE)
    return placed, len(PINNED)
