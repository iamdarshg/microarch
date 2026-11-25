"""Resolve placement intent into coordinates, then pack the rest.

TWO PASSES, IN THIS ORDER

1. `PINNED` -- parts whose place is a mechanical point (an edge cut-out, a cable
   exit). They are placed first so everything else flows around them.

2. Lattice packing for everything else, largest first, trying both orientations.
   The SoC and its two DRAMs come first because their adjacency is the one
   constraint that decides whether the DDR bus routes at all.

THROUGH-HOLE PARTS OCCUPY BOTH SIDES

A `thru_hole` pad is copper on every layer, so a part on the front makes a hole
that a back-side capacitor cannot sit over. That is not a theoretical concern
here: the vendor QFN footprints draw their thermal vias as unnumbered
`thru_hole` pads, and the RK809-5, the TPS51200 and the PDM microphone all have
them. Treating the board as two independent fields put a 100 nF capacitor
directly over the USB-C shield and the DRC reported it as
"Items shorting two nets (GND and VDD_LOGIC)".

So a part with any through-hole pad is reserved on BOTH fields, both when it is
pinned and when it is packed.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from placement import (BOARD_SIZE, EDGE, GAP, PINNED, SIDE_OF, ROT, ORDER,
                       SIDES, BIAS)
import autoplace                                                     # noqa: E402
import pcb_build                                                     # noqa: E402

STEP = 0.25


def tht_parts(comps):
    """Refs whose land pattern drills through the board."""
    import re
    out = set()
    for ref, cc in comps.items():
        lib, name = cc["footprint"].split(":", 1)
        p = pcb_build.find_fp(lib, name)
        if not p:
            continue
        with open(p, encoding="utf-8") as fh:
            if re.search(r"\(pad\s+\"?[^\s\")]+\"?\s+thru_hole", fh.read()):
                out.add(ref)
    return out


def _dims(sizes, ref, rot):
    w, h = sizes[ref]
    return (h, w) if rot % 180 == 90 else (w, h)


def _clear(rects, x, y, w, h, gap):
    for (rx, ry, rw, rh) in rects:
        if (abs(x - rx) < (w + rw) / 2 + gap and
                abs(y - ry) < (h + rh) / 2 + gap):
            return False
    return True


def _other(side):
    return "B" if side == "F" else "F"


def _reserve(occupied, side, box, both):
    occupied[side].append(box)
    if both:
        occupied[_other(side)].append(box)


def _scan(rect, ref, sizes, rots, taken_here, taken_other=None):
    """First free spot for `ref` inside `rect`, both orientations tried.

    `taken_other` is supplied only for a through-hole part, whose pads exist on
    the far side as well.
    """
    lo_x, lo_y = rect[0] + EDGE, rect[1] + EDGE
    hi_x, hi_y = rect[2] - EDGE, rect[3] - EDGE
    for rot in rots:
        w, h = _dims(sizes, ref, rot % 180)
        y = round(lo_y + h / 2, 2)
        while y + h / 2 <= hi_y + 1e-9:
            x = round(lo_x + w / 2, 2)
            while x + w / 2 <= hi_x + 1e-9:
                if (_clear(taken_here, x, y, w, h, GAP) and
                        (taken_other is None or
                         _clear(taken_other, x, y, w, h, GAP))):
                    return (x, y, rot, w, h)
                x = round(x + STEP, 2)
            y = round(y + STEP, 2)
    return None


def pack_side(refs, sizes, rot_map, occupied, side, tht=()):
    out = {}
    taken = list(occupied[side])
    other = list(occupied[_other(side)])
    whole = (0.0, 0.0, BOARD_SIZE[0], BOARD_SIZE[1])
    for ref in refs:
        want = rot_map.get(ref, 0)
        rots = (want, (want + 90) % 360)
        both = ref in tht
        best = None
        if ref in BIAS:
            best = _scan(BIAS[ref], ref, sizes, rots, taken,
                         other if both else None)
        if best is None:
            best = _scan(whole, ref, sizes, rots, taken,
                         other if both else None)
        if best is None:
            raise AssertionError(
                "%s (%.2f x %.2f mm) does not fit on side %s; "
                "%d rectangles already placed there"
                % (ref, sizes[ref][0], sizes[ref][1], side, len(taken)))
        x, y, rot, w, h = best
        taken.append((x, y, w, h))
        if both:
            other.append((x, y, w, h))
        out[ref] = (x, y, rot)
    return out, taken


def build(comps, nets, sizes, offs=None):
    """Place every part. `offs` is each courtyard's CENTRE OFFSET from the
    footprint origin.

    WHY THIS EXISTS: a courtyard is not centred on the footprint origin. The
    USB-C shield (J901) has its courtyard from y = 2.48 to 7.88 while the
    footprint origin sits at y = 3.50, so treating the placement point as the
    courtyard centre put every such part about 1.7 mm away from where the packer
    believed it was. Nineteen parts then collided the moment the refiner measured
    the real geometry, and no amount of clearance tuning could fix a systematic
    offset. The packer now works in courtyard-centre space and converts back.
    """
    offs = offs or {}
    fixed = {}
    occupied = {"F": [], "B": []}
    tht = tht_parts(comps)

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
        _reserve(occupied, side, (x, y, w, h), ref in tht)
        fixed[ref] = (x, y, rot, side)

    for side in ("F", "B"):
        todo = [r for r in ORDER
                if r in comps and r not in fixed
                and (SIDE_OF.get(r) or SIDES.get(r, "F")) == side]
        got, occupied[side] = pack_side(todo, sizes,
                                        {r: ROT.get(r, 0) for r in todo},
                                        occupied, side, tht)
        for ref, (x, y, rot) in got.items():
            fixed[ref] = (x, y, rot, side)

    loose = [r for r in comps if r not in fixed and r[0] not in "CRLFY"]
    if loose:
        raise AssertionError(
            "%d parts have no side assigned: %s" % (len(loose), loose[:10]))

    placed, _occ = autoplace.fill_passives(comps, nets, fixed, BOARD_SIZE, tht)
    # Courtyard-centre space -> footprint origins.
    out = {}
    for ref, (x, y, rot, side) in placed.items():
        ox, oy = offs.get(ref, (0.0, 0.0))
        out[ref] = (x - ox, y - oy, rot, side)
    return out, len(PINNED)
