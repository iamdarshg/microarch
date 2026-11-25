"""Generic "label every pin of one symbol unit" helper for IC sheets.

`soc_pins.py` does this for the RK3562 because the SoC is special (478 balls,
12 units, 20 rails). Every other IC on the board needs the same mechanical
treatment, so this module generalises it:

    part = Part(S, "small-board:AP6256", "U601", "AP6256", 120.0, 80.0)
    part.wire({...pin -> net...})

Rules a reviewer applies to a schematic full of big ICs:

  * no pin is left unlabelled -- an unlabelled pin is an unconnected pin, and
    reviewers rightly stop reading at the first one;
  * a pin whose net is a rail gets a GLOBAL label, because rails cross sheets;
  * a pin whose net is a signal gets a LOCAL label unless the net also leaves
    the sheet, in which case it is listed in `global_nets`;
  * ground pins get a ground symbol, not a label;
  * pins that are genuinely unused get an explicit no-connect marker so ERC and
    the reviewer both see the decision rather than an oversight.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import nets
from sch_idioms import Sheet, snap, STUB, dir_of, pin_angle


SOC_LIB = "small-board:RK3562"


class Part:
    """One placed symbol instance plus the pin-labelling idioms."""

    def __init__(self, S, lib_id, ref, value, x, y, rot=0, mirror=None,
                 unit=1, footprint=None, datasheet=None, description=None,
                 fields=None, field_pos=None):
        self.S = S
        self.lib_id = lib_id
        self.ref = ref
        self.libname, self.name = lib_id.split(":", 1)
        if field_pos is None and lib_id == SOC_LIB:
            # A multi-unit BGA symbol is pin names all the way to its centre,
            # which is exactly where the library parks Reference and Value.
            import soc_pins
            field_pos = soc_pins.field_pos_for(unit)
        self.x, self.y = S.comp(lib_id, ref, value, x, y, rot=rot,
                                mirror=mirror, unit=unit,
                                footprint=footprint, datasheet=datasheet,
                                description=description, fields=fields,
                                field_pos=field_pos)
        self.rot = rot
        self.mirror = mirror
        self.unit = unit
        self._angles = pin_angle(self.libname, self.name) \
            if not lib_id.startswith("power:") else {"1": 0}
        # Vendor symbols (easyeda2kicad) put every pin in the `_0_1` block and
        # are therefore reported as unit 0, which KiCad treats as "common to all
        # units". They are still instantiated as unit 1, so fall back to 0.
        units = K.pin_units(self.libname, self.name)
        self.pins = units.get(unit) or units.get(0) or {}
        self.nets = {}
        # Signals on this part that continue on another sheet and therefore
        # need a GLOBAL label. Populate before calling wire()/label().
        self.global_nets = set()

    # -- geometry ---------------------------------------------------------
    def at(self, number):
        return self.S.pin(self.lib_id, self.x, self.y, self.rot, self.mirror,
                          number)

    def outward(self, number):
        return dir_of(self._angles[number], self.rot, self.mirror)

    # -- one pin ----------------------------------------------------------
    def label(self, number, net, stub=STUB, size=K.FONT, kind=None):
        """Put `net` on one pin. `kind` forces 'gnd' / 'rail' / 'signal'.

        A SIGNAL that also leaves the sheet must be labelled global, or the
        netlist gets a one-node net and nothing fails. `self.global_nets` is the
        declaration of "this signal continues on another page", so it is
        per-Part (`part.global_nets.update({...})`) and checked by
        `wire()` -- a name listed there that never gets used is harmless, a
        cross-sheet signal omitted from it is a silent open circuit.
        """
        px, py = self.at(number)
        dx, dy = self.outward(number)
        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey, net=net)
        self.nets[number] = net
        k = kind or nets.net_kind(net)
        if k == "gnd":
            self.S.pwr("power:GND", ex, ey, rot=0)
        elif k == "rail" or net in self.global_nets:
            self.S.global_label(net, ex, ey,
                                rot=0 if dx > 0 else 180, shape="input",
                                justify="left" if dx > 0 else "right",
                                size=size)
        else:
            self.S.label(net, ex, ey, rot=0 if dx > 0 else 180,
                         justify="left" if dx > 0 else "right", size=size)
        return ex, ey

    def nc(self, number):
        px, py = self.at(number)
        self.S.no_connect(snap(px), snap(py))

    def spine(self, numbers, net, dist=6.35, size=K.FONT, gnd_at_end=None,
              tag=None):
        """Tie a GROUP of same-net pins to one bus and label it once.

        This is how a human draws a BGA power bank: twenty `VCC_DDR` pins do not
        get twenty rail labels, they get short stubs onto a spine with one label
        at the end. It is also the only readable way to handle 26 VSS balls.

        Two rules make it safe, and both were learned from a real short:

        * The spine is a CHAIN of segments with a junction at every tap, never
          one long wire with taps in its middle -- KiCad does not connect a
          junction that lies inside a wire.
        * The label tail points AWAY FROM THE BODY, never along the spine axis.
          Growing the tail along the spine runs it into the stub row of the next
          group on the same edge: on sheet 02 the `VCC_DDR` tail reached
          y=130.81, which is the row of the `GND` ball A9, and shorted the whole
          DDR rail to ground.
        """
        # Normalize the tag exactly like Sch.record() does, or the same net
        # spelled "power:GND" here and "GND" there looks like two nets touching.
        tag = tag or (net or gnd_at_end)
        if tag and tag.startswith("power:"):
            tag = tag.split(":", 1)[1]
        groups = {}
        for n in numbers:
            px, py = self.at(n)
            dx, dy = self.outward(n)
            groups.setdefault((dx, dy), []).append((snap(px), snap(py)))

        out = []
        for (dx, dy), pts in sorted(groups.items()):
            if dx:                                  # pins on a vertical side
                pts.sort(key=lambda p: p[1])
                sx = snap(pts[0][0] + dx * dist)
                taps = [p[1] for p in pts]
                assert len(set(taps)) == len(taps), \
                    f"{self.ref}: two pins on the same row, spine would overlap"
                for (px, py), y in zip(pts, taps):
                    self.S.wire(px, py, sx, y, net=tag)
                    self.S.junction(sx, y)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(sx, a, sx, b, net=tag)
                # label on a short tail pointing away from the body
                ex = snap(sx + dx * 2.54)
                end = None
                for ty in (taps[-1], taps[0]):
                    if not self._foreign(sx, ty, ex, ty, tag):
                        end = ty
                        break
                assert end is not None, (
                    f"{self.ref}: no clear end for spine {tag} at x={sx}; "
                    f"taps {taps[0]}..{taps[-1]}")
                self.S.wire(sx, end, ex, end, net=tag)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, ex, end, rot=0)
                else:
                    self.S.global_label(net, ex, end,
                                        rot=0 if dx > 0 else 180,
                                        shape="input",
                                        justify="left" if dx > 0 else "right",
                                        size=size)
            else:                                   # pins on a horizontal edge
                pts.sort(key=lambda p: p[0])
                sy = snap(pts[0][1] + dy * dist)
                taps = [p[0] for p in pts]
                assert len(set(taps)) == len(taps), \
                    f"{self.ref}: two pins on the same column"
                for (px, py), x in zip(pts, taps):
                    self.S.wire(px, py, x, sy, net=tag)
                    self.S.junction(x, sy)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(a, sy, b, sy, net=tag)
                ey = snap(sy + dy * 2.54)
                end = None
                for tx in (taps[-1], taps[0]):
                    if not self._foreign(tx, sy, tx, ey, tag):
                        end = tx
                        break
                assert end is not None, (
                    f"{self.ref}: no clear end for spine {tag} at y={sy}")
                self.S.wire(end, sy, end, ey, net=tag)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, end, ey, rot=0)
                else:
                    self.S.global_label(net, end, ey,
                                        rot=90 if dy < 0 else 270,
                                        shape="input", justify="left",
                                        size=size)
            out.append((dx, dy, len(pts)))
        return out

    def _foreign(self, x1, y1, x2, y2, tag):
        """Would this segment touch an element of a different net?"""
        for ax1, ay1, ax2, ay2, na in self.S._segs:
            if na == tag:
                continue
            if K.seg_intersect((x1, y1, x2, y2), (ax1, ay1, ax2, ay2)):
                return True
        return False

    def wire(self, netmap, nc=(), gnd_sym="power:GND", skip=()):
        """Label every pin from `netmap`; no-connect the ones in `nc`."""
        missing = [p for p in self.pins
                   if p not in netmap and p not in nc and p not in skip]
        if missing:
            raise AssertionError(
                f"{self.ref}: pins with no net and no no-connect: {missing}")
        for num, net in netmap.items():
            if num not in self.pins:
                raise AssertionError(
                    f"{self.ref}: net for pin {num!r} which does not exist; "
                    f"known pins: {sorted(self.pins)}")
            self.label(num, net)
        for num in nc:
            self.nc(num)
        return self.nets

    def ground_all(self, pins, other):
        """Convenience: label every listed ground pin and everything in `other`."""
        m = {p: "GND" for p in pins}
        m.update(other)
        return self.wire(m)


class Res:
    """Two-pin passive placed with a net on each end."""

    def __init__(self, S, kind, ref, value, x, y, rot=0, mirror=None,
                 footprint=None):
        self.S = S
        self.kind = kind
        self.ref = ref
        self.libid = {"R": "Device:R_Small", "C": "Device:C_Small",
                      "L": "Device:L_Small",
                      "FB": "Device:FerriteBead_Small"}[kind]
        # A vertical two-pin part needs its fields BESIDE the body: the
        # library defines them for horizontal placement, where a vertical
        # instance prints Ref and Value straight through the part.
        fpos = None
        if rot % 180 == 0:
            fpos = {"Reference": (-3.302, 0.0, 0, "right"),
                    "Value": (3.302, 0.0, 0, "left")}
        # A two-pin passive with no land pattern is a part the PCB cannot
        # place, and 78 of them reached the netlist that way. Derive the
        # footprint from the value instead of trusting every caller to pass it.
        if footprint is None:
            import fp_defaults
            footprint = fp_defaults.for_passive(self.libid, value, ref)
            if footprint is None:
                raise AssertionError(
                    "%s: no footprint for %s %r and none derivable from its "
                    "value; pass footprint=" % (ref, self.libid, value))
        self.x, self.y = S.comp(self.libid, ref, value, x, y, rot=rot,
                                mirror=mirror, footprint=footprint,
                                field_pos=fpos)
        self.rot, self.mirror = rot, mirror
        self._angles = pin_angle("Device", self.libid.split(":")[1])

    def label(self, number, net, stub=STUB):
        px, py = self.S.pin(self.libid, self.x, self.y, self.rot, self.mirror,
                            number)
        dx, dy = dir_of(self._angles[number], self.rot, self.mirror)
        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey, net=net)
        k = nets.net_kind(net)
        if k == "gnd":
            self.S.pwr("power:GND", ex, ey, rot=0)
        elif k == "rail":
            self.S.global_label(net, ex, ey, rot=0 if dx > 0 else 180,
                                shape="input",
                                justify="left" if dx > 0 else "right")
        else:
            self.S.label(net, ex, ey, rot=0 if dx > 0 else 180,
                         justify="left" if dx > 0 else "right")
        return ex, ey

    def both(self, net1, net2, stub=STUB):
        self.label("1", net1, stub)
        self.label("2", net2, stub)
        return self


def divider(S, ref_a, ref_b, top_net, mid_net, bot_net, val_a, val_b,
            x, y, pitch=7.62, footprint=None):
    """Two resistors stacked vertically, midpoint labelled. The VREF/VTT idiom."""
    ra = Res(S, "R", ref_a, val_a, x, y, rot=0, footprint=footprint)
    rb = Res(S, "R", ref_b, val_b, x, y + pitch, rot=0, footprint=footprint)
    ra.label("1", top_net)
    ra.label("2", mid_net)
    rb.label("1", mid_net)
    rb.label("2", bot_net)
    return ra, rb
