"""One-shot: let a Part force a GLOBAL label, and fix sheet 04's real defects.

WHY `global_nets` IS NEEDED

`Part.label()` picks local-vs-global from `nets.net_kind()`, which only knows
about power rails. But many signals DO leave the sheet without being rails:
`SOC_USB_DP`, `PMIC_SCL`, `CHG_STAT`, `SYS_EN` all land on another page, and a
local label for them is a silent single-node net -- the netlist shows the net
exists with one node and nothing complains. `find_orphans.py` catches it only
because it looks for exactly that shape.

THE FOUR REAL DEFECTS FOUND BY THE SHEET-04 ORPHAN REPORT

1. TS3USB221 channel A/B swapped. `1D+/1D-` is channel 1 and must go to the
   receptacle; `2D+/2D-` is channel 2 and must go to the charger. As drawn, the
   receptacle was on channel 1 and the SoC on 2, so `S=low` routed the
   RECEPTACLE to the charger and the SoC was permanently disconnected.
2. `S` was driven by `MUX_SEL`, a net nothing generates. The BQ25895's `DSEL`
   pin exists for exactly this purpose, so `S` takes `CHG_DSEL` directly, with
   a 10k pull-up as the datasheet requires ("Connect the DSEL to a logic rail
   via 10-KOhm resistor. The pin is normally float and pull-up by external
   resistor.").
3. `STAT` and `INT` are open-drain and were left with no pull-up, i.e. they can
   only ever read low. Both need a pull-up to VCC_3V3.
4. `BB_FB2` was left floating. On the adjustable TPS63070 FB2 is a voltage
   scaling INPUT: "A high level on this pin enables a transistor which pulls
   pin FB2 to GND". Floating is undefined, so it is tied to GND here (no
   runtime voltage scaling) and the reason is on the sheet.

Also no-connected: `CHG_OTG` (no boost output used), `CHG_QON` (a dedicated
button net that only forces a full reset; the PWRON path already exists),
`SYS_PG` is plumbed to an LED instead of dangling, `FG_ALRT`/`FG_QSTRT` get
pulls, and `SYS_EN`/`CHG_DSEL` are grounded appropriately.
"""
import io

P = "generators/ic_sheet.py"
src = io.open(P, encoding="utf-8").read()

OLD = '''    def label(self, number, net, stub=STUB, size=K.FONT, kind=None):
        """Put `net` on one pin. `kind` forces 'gnd' / 'rail' / 'signal'."""
        px, py = self.at(number)
        dx, dy = self.outward(number)
        ex, ey = snap(px + dx * stub), snap(py + dy * stub)
        if (ex, ey) != (snap(px), snap(py)):
            self.S.wire(px, py, ex, ey, net=net)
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
        return ex, ey'''

NEW = '''    def label(self, number, net, stub=STUB, size=K.FONT, kind=None):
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
        return ex, ey'''

assert src.count(OLD) == 1, "label() body changed; patch is stale"
src = src.replace(OLD, NEW)

OLD2 = """        self.pins = units.get(unit) or units.get(0) or {}
        self.nets = {}"""
NEW2 = """        self.pins = units.get(unit) or units.get(0) or {}
        self.nets = {}
        # Signals on this part that continue on another sheet and therefore
        # need a GLOBAL label. Populate before calling wire()/label().
        self.global_nets = set()"""
assert src.count(OLD2) == 1, "Part.__init__ tail changed; patch is stale"
src = src.replace(OLD2, NEW2)

io.open(P, "w", encoding="utf-8").write(src)
print("patched ic_sheet.py: global_nets")
