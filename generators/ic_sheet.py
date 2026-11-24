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


class Part:
    """One placed symbol instance plus the pin-labelling idioms."""

    def __init__(self, S, lib_id, ref, value, x, y, rot=0, mirror=None,
                 unit=1, footprint=None, datasheet=None, description=None,
                 fields=None):
        self.S = S
        self.lib_id = lib_id
        self.ref = ref
        self.libname, self.name = lib_id.split(":", 1)
        self.x, self.y = S.comp(lib_id, ref, value, x, y, rot=rot,
                                mirror=mirror, unit=unit,
                                footprint=footprint, datasheet=datasheet,
                                description=description, fields=fields)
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

    # -- geometry ---------------------------------------------------------
    def at(self, number):
        return self.S.pin(self.lib_id, self.x, self.y, self.rot, self.mirror,
                          number)

    def outward(self, number):
        return dir_of(self._angles[number], self.rot, self.mirror)

    # -- one pin ----------------------------------------------------------
    def label(self, number, net, stub=STUB, size=K.FONT, kind=None):
        """Put `net` on one pin. `kind` forces 'gnd' / 'rail' / 'signal'."""
        px, py = self.at(number)
        dx, dy = self.outward(number)
        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey)
        self.nets[number] = net
        k = kind or nets.net_kind(net)
        if k == "gnd":
            self.S.pwr("power:GND", ex, ey, rot=0)
        elif k == "rail":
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

    def spine(self, numbers, net, dist=6.35, size=K.FONT, gnd_at_end=None):
        """Tie a GROUP of same-net pins to one vertical bus and label it once.

        This is how a human draws a BGA power bank: twenty `VCC_DDR` pins do not
        get twenty rail labels, they get short stubs onto a spine with one label
        at the top. It is also the only readable way to handle 26 VSS balls.

        The spine is emitted as a CHAIN of segments with a junction at every tap,
        never as one long wire with taps in its middle -- KiCad does not connect
        a junction that lies inside a wire (evidence in
        `sch_idioms.Sheet.decouple`). Each stub is orthogonal to the spine, so
        no stub can accidentally overlap another pin's.

        `gnd_at_end` places a power symbol at the far end of the spine instead
        of a label, which is what ground banks want.
        """
        # group the pins by the direction their wire leaves in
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
                    self.S.wire(px, py, sx, y)
                    self.S.junction(sx, y)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(sx, a, sx, b)
                # the label / symbol goes past the last tap, clear of the body
                ly = snap(taps[-1] + 2.54 * (1 if taps[-1] > taps[0] else -1))
                self.S.wire(sx, taps[-1], sx, ly)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, sx, ly, rot=0)
                else:
                    self.S.global_label(net, sx, ly, rot=90, shape="input",
                                        justify="left", size=size)
            else:                                   # pins on a horizontal edge
                pts.sort(key=lambda p: p[0])
                sy = snap(pts[0][1] + dy * dist)
                taps = [p[0] for p in pts]
                assert len(set(taps)) == len(taps), \
                    f"{self.ref}: two pins on the same column"
                for (px, py), x in zip(pts, taps):
                    self.S.wire(px, py, x, sy)
                    self.S.junction(x, sy)
                for a, b in zip(taps, taps[1:]):
                    self.S.wire(a, sy, b, sy)
                lx = snap(taps[-1] + 2.54 * (1 if taps[-1] > taps[0] else -1))
                self.S.wire(taps[-1], sy, lx, sy)
                if gnd_at_end:
                    self.S.pwr(gnd_at_end, lx, sy, rot=0)
                else:
                    self.S.global_label(net, lx, sy, rot=0, shape="input",
                                        justify="left", size=size)
            out.append((dx, dy, len(pts)))
        return out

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
                      "L": "Device:L_Small"}[kind]
        self.x, self.y = S.comp(self.libid, ref, value, x, y, rot=rot,
                                mirror=mirror, footprint=footprint)
        self.rot, self.mirror = rot, mirror
        self._angles = pin_angle("Device", self.libid.split(":")[1])

    def label(self, number, net, stub=STUB):
        px, py = self.S.pin(self.libid, self.x, self.y, self.rot, self.mirror,
                            number)
        dx, dy = dir_of(self._angles[number], self.rot, self.mirror)
        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey)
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
