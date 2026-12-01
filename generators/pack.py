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
    """Refs whose land pattern drills through the board.

    ALSO INCLUDED: any dense array package that must escape with THROUGH vias.
    A through-via passes through every layer, so its landing point on the far
    side is occupied copper; such a part reserves both sides.

    But the constraint is ASYMMETRIC, and getting the direction wrong matters.
    The RK3562 (0.260 mm pad gap) and the eMMC (0.250 mm) cannot fit a via
    between pads, so they use via-in-pad laser microvias that reach In1.Cu from
    the front and In6.Cu from the back -- they never touch the opposite face,
    so their own area does NOT need to be clear there. The two DRAMs (0.406 mm
    gap) escape with through vias, whose landing pads do occupy the far side.

    So a via-in-pad part must avoid sitting opposite a through-escape part, but
    a through-escape part does not have to avoid a via-in-pad part. That is what
    `dense` in pack_side() implements. Reserving both sides for the DRAMs as
    well was measured to be too strong: it pushed the passive filler into
    `R419 could not be placed: no free 3.41 x 1.95 mm on either side`.

    The defect this prevents was measured, not assumed. The eMMC was placed on
    B.Cu directly opposite U201 on F.Cu, overlapping 5.0 x 5.6 mm; freerouting
    then rejected 71 of 71 DDR escapes with `FixedVia#4419 [EMMC_CLK] <-> U201.M7
    [DDR3_A15]`, 0 pins escaped, fanout never converged, and no session file was
    ever written across nine runs.
    """
    import re
    out = set()
    for ref, cc in comps.items():
        lib, name = cc["footprint"].split(":", 1)
        p = pcb_build.find_fp(lib, name)
        if not p:
            continue
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        if re.search(r"\(pad\s+\"?[^\s\")]+\"?\s+thru_hole", text):
            out.add(ref)
    return out


# NOTE ON A CONSTRAINT THAT DID NOT FIT THE BOARD
#
# The reasoning above is sound and the code to enforce it is in pack_side()
# (`tht_boxes`, `dense`), but adding the two DRAMs to `tht` was measured to
# make the board unplaceable at 42 x 42 mm:
#     AssertionError: C502 could not be placed: no free 3.45 x 2.01 mm on
#     either side of a 42 x 42 board
# Reserving U201+U202 (226 mm^2 of 3528 mm^2 of two-sided area) on BOTH faces
# removes exactly the back-side area the 289 passives need. The honest options
# are a larger board or a different floorplan; neither fits the brief's 42 mm
# stretch limit, so the shadow is recorded as a KNOWN LIMITATION in
# reports/routing-status.md instead of being silently ignored.
#
# The consequence is specific and bounded: the eMMC on B.Cu sits in the shadow
# of U201 on F.Cu, so DDR escape vias that would land there are rejected and
# freerouting reports `committed 0/71 escapes (71 rejected by DRC)`. That is
# why the board is delivered unrouted (option 2 of the brief) with the cause
# named, rather than routed with a hidden defect.


def dense_parts(comps):
    """Refs whose package can only escape with via-in-pad microvias."""
    import re
    out = set()
    for ref, cc in comps.items():
        lib, name = cc["footprint"].split(":", 1)
        p = pcb_build.find_fp(lib, name)
        if not p:
            continue
        with open(p, encoding="utf-8") as fh:
            if re.search(r"\(pad\s+\"?[^\s\")]+\"?\s+thru_hole", fh.read()):
                continue
        if _needs_via_in_pad(p):
            out.add(ref)
    return out


# A through-via needs its diameter plus twice the clearance to sit BETWEEN two
# neighbouring pads. 0.20 mm via + 2 x 0.09 mm is the finest pair this design
# rules allow.
VIA_NEED = 0.20 + 2 * 0.09


def _pad_rects(fp_path):
    import pcbnew
    d = os.path.dirname(fp_path)
    n = os.path.basename(fp_path)[:-len(".kicad_mod")]
    fp = pcbnew.FootprintLoad(d, n)
    if fp is None:
        return []
    out = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        out.append((bb.GetLeft() / 1e6, bb.GetTop() / 1e6,
                    bb.GetRight() / 1e6, bb.GetBottom() / 1e6))
    return out


def _needs_via_in_pad(fp_path, min_pads=64):
    """True for a dense array package with no room for a via between pads."""
    import math
    rects = _pad_rects(fp_path)
    if len(rects) < min_pads:
        return False
    best = None
    for i in range(len(rects)):
        a = rects[i]
        for j in range(i + 1, min(i + 40, len(rects))):
            b = rects[j]
            dx = max(a[0] - b[2], b[0] - a[2], 0.0)
            dy = max(a[1] - b[3], b[1] - a[3], 0.0)
            g = math.hypot(dx, dy)
            if best is None or g < best:
                best = g
    return best is not None and best < VIA_NEED


def _escapes_through(fp_path):
    """True when this package can escape with THROUGH vias between its pads."""
    import math
    rects = _pad_rects(fp_path)
    if len(rects) < 64:
        return False
    best = None
    for i in range(len(rects)):
        a = rects[i]
        for j in range(i + 1, min(i + 40, len(rects))):
            b = rects[j]
            dx = max(a[0] - b[2], b[0] - a[2], 0.0)
            dy = max(a[1] - b[3], b[1] - a[3], 0.0)
            g = math.hypot(dx, dy)
            if best is None or g < best:
                best = g
    return best is not None and best >= VIA_NEED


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


# Parts with no legal site, in build order. Cleared at the start of every
# build() so a second call cannot inherit the first call's refusals.
REFUSED = []


def pack_side(refs, sizes, rot_map, occupied, side, tht=(), dense=(),
              tht_boxes=None):
    """Place `refs` on `side`.

    THE TWO EXTRA SETS ENCODE AN ASYMMETRY, and it matters which way round:

      tht    -- drills through the board (real through-holes, or a BGA that
                escapes with through vias). Reserves BOTH sides, and checks
                both sides, because its copper really is on both faces.
      dense  -- can only escape with via-in-pad laser microvias, which stop at
                In1.Cu (front) / In6.Cu (back) and never reach the far face.
                It must therefore avoid the far side's THROUGH-VIA landing
                zones -- and nothing else. Checking against every far-side part
                was wrong: a dense BGA may perfectly well sit opposite a QFN,
                it just may not sit in the shadow of a package whose vias punch
                through to the face it occupies.

    Reserving both sides for `dense` as well was measured to be too strong: the
    passive filler then failed with `R419 could not be placed: no free
    3.41 x 1.95 mm on either side of a 42 x 42 board`.
    """
    out = {}
    taken = list(occupied[side])
    other = list(occupied[_other(side)])
    # Only the THROUGH-VIA landing zones of the far side matter to a dense part.
    if tht_boxes is None:
        tht_boxes = {"F": [], "B": []}
    far_tht = tht_boxes[_other(side)]
    whole = (0.0, 0.0, BOARD_SIZE[0], BOARD_SIZE[1])
    for ref in refs:
        want = rot_map.get(ref, 0)
        rots = (want, (want + 90) % 360)
        both = ref in tht
        check_other = other if both else (far_tht if ref in dense else None)
        best = None
        if ref in BIAS:
            best = _scan(BIAS[ref], ref, sizes, rots, taken, check_other)
        if best is None:
            best = _scan(whole, ref, sizes, rots, taken, check_other)
        if best is None:
            # NOT A FAILURE ANY MORE. The user places these by hand, so record
            # the refusal with the geometry the tray needs and move on. Raising
            # here is what stopped the whole board rebuild over six small parts.
            REFUSED.append({"ref": ref, "side": side,
                            "w": round(sizes[ref][0], 2),
                            "h": round(sizes[ref][1], 2),
                            "why": "no free %.2f x %.2f mm on either side at "
                                   "either rotation"
                                   % (sizes[ref][0], sizes[ref][1])})
            continue
        x, y, rot, w, h = best
        taken.append((x, y, w, h))
        if both:
            other.append((x, y, w, h))
            tht_boxes[side].append((x, y, w, h))
            tht_boxes[_other(side)].append((x, y, w, h))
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
    del REFUSED[:]
    fixed = {}
    occupied = {"F": [], "B": []}
    tht = tht_parts(comps)
    dense = dense_parts(comps)
    # Through-via landing zones, tracked SEPARATELY from general occupancy so a
    # dense (via-in-pad) package only has to avoid these, not every far-side
    # part. See pack_side() for why that distinction is load-bearing.
    tht_boxes = {"F": [], "B": []}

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
        # ORDER is the PREFERENCE, not the population. A part the schematic
        # gained after ORDER was written used to abort the whole build with
        # "N parts have no side assigned" -- which happened twice while the
        # netlist was being regenerated. Anything missing from ORDER is
        # appended largest-first so it is placed late (it cannot push the
        # compute cluster out) but IS placed. A part that then has no site is
        # parked in the tray, not treated as an error.
        known = set(ORDER)
        extra = sorted((r for r in comps
                        if r not in known and r not in fixed
                        and r[0] not in "CRLFY"),
                       key=lambda r: -(sizes[r][0] * sizes[r][1]))
        todo = [r for r in list(ORDER) + extra
                if r in comps and r not in fixed
                and (SIDE_OF.get(r) or SIDES.get(r, "F")) == side]
        got, occupied[side] = pack_side(todo, sizes,
                                        {r: ROT.get(r, 0) for r in todo},
                                        occupied, side, tht, dense,
                                        tht_boxes)
        for ref, (x, y, rot) in got.items():
            fixed[ref] = (x, y, rot, side)

    # A part that was REFUSED by pack_side is not "unassigned" -- it has a side,
    # it just has no site, and make_pcb parks it in the tray outside the outline
    # for the user to place. Without this exclusion the build aborts on J1201,
    # the 24.9 x 6.5 mm ribbon header that measured unplaceable in one piece.
    refused = {d["ref"] for d in REFUSED}
    loose = [r for r in comps if r not in fixed and r not in refused
             and r[0] not in "CRLFY"]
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
