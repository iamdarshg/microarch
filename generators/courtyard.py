"""Use the COURTYARD, not GetBoundingBox, for placement measurements.

`Footprint.GetBoundingBox()` unions the pads AND the reference/value text
fields, so a part with a long designator reports a box several millimetres
wider than its body. That is what made the first version of this audit claim
U201 was 17.89 mm wide when its courtyard is 14.05, and it is also why
`gap()` returned 0.00 for pairs that are actually 1.65 mm apart.

The courtyard is the footprint's own declared keep-out (F.CrtYd / B.CrtYd) and
is what KiCad's `courtyards_overlap` rule checks, so it is the honest number
for "how far apart are these two parts".
"""
import math

import pcbnew

MM = 1000000.0


def court(fp):
    """Rotated courtyard rectangle of a footprint, in mm."""
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() not in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            continue
        bb = g.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    if xs:
        return (min(xs), min(ys), max(xs), max(ys))
    # No courtyard drawn: fall back to the pad box plus a 0.25 mm ring, which
    # is what KiCad's own autoplacer assumes for a part without one.
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    if not xs:
        return None
    return (min(xs) - 0.25, min(ys) - 0.25, max(xs) + 0.25, max(ys) + 0.25)


def gap(a, b):
    """Edge-to-edge distance between two boxes; 0 only if they truly overlap."""
    dx = max(0.0, max(a[0], b[0]) - min(a[2], b[2]))
    dy = max(0.0, max(a[1], b[1]) - min(a[3], b[3]))
    return math.hypot(dx, dy)


def overlaps(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])