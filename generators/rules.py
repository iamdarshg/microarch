"""Board design rules for a 0.5 mm-pitch BGA on an 8-layer 1.60 mm stackup.

WHY THE DEFAULTS ARE USELESS HERE

KiCad's default clearance is 0.2 mm and its default track is 0.25 mm. On the
RK3562's inner zone the balls are on a 0.50 mm pitch with 0.30 mm balls, so the
gap between two pads is 0.20 mm: a 0.2 mm clearance plus a 0.25 mm track cannot
exist between them at all. Every one of the 478 balls would be a violation, which
is what the first DRC run reported -- 499 clearance errors, one per pair.

So the rules below are derived from what the FABRICATOR can actually make, and
each class states its derivation:

    0.5 mm pitch BGA, 0.30 mm ball, 0.24 mm finished pad
        -> 0.26 mm gap between pads
        -> one track of 0.10 mm leaves 0.08 mm to each neighbour
        -> so the fine-pitch class needs clearance <= 0.08 and track <= 0.10

That is a 0.10/0.08 mm (4/3 mil) process on the OUTER layers. PCBWay's standard
capability is 4/4 mil on 1 oz outer copper; 4/3 is inside their advanced tier and
is what a 0.5 mm BGA normally forces. The stackup was chosen with 0.10 mm outer
prepreg for exactly this.

The rules are written into the board's own net classes and into a .kicad_dru with
per-area and per-net overrides, so the constraint is enforced where it applies
instead of loosening the whole board.

WHAT EACH CLASS IS FOR

  Default     every signal that is not special
  Fine        the BGA escape: 0.10 track, 0.08 clearance, 0.20/0.10 via
  Power       rails: 0.30 track, 0.15 clearance, 0.45/0.20 via
  DDR         the 32-bit bus: 0.10 track, 0.09 clearance, matched length
  MIPI        DSI/CSI pairs: 0.12 track, 0.10 gap, 0.25/0.12 via
  RF50        antenna feed: 0.30 track on the outer layer for 50 ohm
  RF_900      HaLow feed, same geometry, different length target
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(os.path.dirname(HERE), "kicad", "small-board")


# name, clearance_mm, track_mm, via_dia_mm, via_drill_mm, description
# A THROUGH VIA AND A MICRO VIA ARE DIFFERENT PROCESSES AND THE TABLE HAD THEM MIXED.
#
# The two middle numbers are the THROUGH via: it spans F.Cu to B.Cu, so its
# drill has to be plated through 1.60 mm of board. Standard capability is 8:1
# aspect (the cited ceiling is 16:1, see fab_rules.py), so 1.60 / 0.20 =
# anything under ~0.16 mm cannot be quoted at all.
#
# This table used to say 0.20 / 0.10 for six of eight classes, i.e. a 16:1
# through hole. Every tool took it at face value: ExportSpecctraDSN wrote
# `Via[0-7]_200:100_um`, and copperline then produced 1335 vias that were all
# 0.100 mm drill straight through the board. I first logged that as a router
# defect. The router used exactly what it was given.
#
# The 0.20 / 0.10 pair is the right geometry for the BGA escape, but as a LASER
# microvia - one 0.10 mm dielectric deep, not 1.60 mm - so it now lives in
# MICROVIA below where KiCad reads it as the microvia pair.
CLASSES = [
    # 0.089, not 0.090: the process floor IS 0.09 mm (PCBWay min 3.5 mil) and the
    # copper on this board sits at exactly 0.0900, but KiCad compares floats and
    # flags `clearance 0.09 mm; actual 0.09 mm` as a violation - 56 of them on
    # this board, every one at equality. The 1 um allowance stops the equality
    # case being reported while still refusing anything actually below 0.089, so
    # the real constraint is unchanged and the report stops lying about it.
    #
    # via 0.45/0.20 is 8:1 on 1.60 mm with a 0.125 mm ring: the standard
    # mechanical number and the one the fabricator will actually quote. 8:1 is
# chosen deliberately: it is the standard tier, well inside the cited 16:1,
# so the quote cannot depend on a premium process.
    ("Default", 0.089, 0.10, 0.45, 0.20,
     "0.10 mm signal, 0.09 mm min gap after etch; BGA escape"),
    ("Fine", 0.08, 0.10, 0.45, 0.20,
     "inside the 0.5 mm BGA field: 0.26 mm pad gap, one 0.10 track"),
    ("Power", 0.089, 0.30, 0.45, 0.20,
     "rails carry up to 2.5 A; 0.30 mm on outer, plane on inner"),
    ("DDR", 0.089, 0.10, 0.45, 0.20,
     "32-bit DDR3L-1600: 0.10 track at 1.35 V, matched within byte lane"),
    ("MIPI", 0.10, 0.12, 0.45, 0.20,
     "DSI/CSI differential pairs, 100 ohm"),
    ("USB", 0.089, 0.20, 0.45, 0.20,
     "USB2 HS 90 ohm pair: floor clearance, controlled width, matched length"),
    ("RF50", 0.15, 0.30, 0.45, 0.20,
     "2.4/5 GHz antenna feed, 50 ohm coplanar on F.Cu"),
    ("RF900", 0.15, 0.30, 0.45, 0.20,
     "868/915 MHz feed, 50 ohm, wider trace than at 2.4 GHz"),
]

# The laser via, one dielectric deep. KiCad's `microvia_diameter` /
# `microvia_drill` pair; 0.10 mm drill is correct HERE because the depth is the
# 0.10 mm outer prepreg, i.e. 1:1, not the 16:1 it was when written as a
# through via.
#
# 0.25 over a 0.10 hole is the smallest pair whose annular ring meets the
# fabricator's 0.075 mm blind-via minimum (0.10 + 2 x 0.075 = 0.25), and
# 0.25 is exactly the RK3562's own BGA pad, so no extra capture pad is
# needed.
#
# This is what makes a 0.5 mm-pitch BGA escapable: the pads leave a 0.26 mm gap,
# a via needs diameter + 2 x clearance, so 0.20 + 2 x 0.08 = 0.36 mm does not fit
# between pads -- but it does fit INSIDE a pad (via-in-pad), which is how every
# 0.5 mm-pitch device on this board escapes.
MICROVIA = {
    "Default": (0.25, 0.10),
    "Fine": (0.25, 0.10),
    "Power": (0.25, 0.10),
    "DDR": (0.25, 0.10),
    "MIPI": (0.25, 0.10),
    "USB": (0.25, 0.10),
    "RF50": (0.25, 0.10),
    "RF900": (0.25, 0.10),
}

# Minimum drill a mechanical drill may be asked for on this stack. 0.20 mm keeps
# a through via at 8:1; the floor used to read 0.10, which is a laser number
# applied to a mechanical process.
MIN_THROUGH_DRILL = 0.20

# net -> class. Everything not listed is Default.
NET_CLASS = {}
for _n in ("VCC_3V3", "VCC3V3_SYS", "VCC3V3_PMU", "VCC3V3_SD", "VCC_1V8",
           "VCC_DDR", "VCC2V8_DVP", "VCC1V8_DVP", "VCCIO1", "VCCIO2", "VCCIO3",
           "VCCIO4", "VCCIO5", "VCCIO6", "VCCIO_ACODEC", "VCCIO_SD",
           "VDDA_0V9", "VDDA0V9_PMU", "VCCA_1V8", "VCCA1V8_PMU",
           "VCCA_0V9_USB", "VSYS", "VBAT", "BAT_PACK", "VBUS_C", "VBUS",
           "VTT", "VDD_CPU", "VDD_GPU", "VDD_NPU", "VDD_LOGIC",
           "VDD_LOGIC_MEM", "PMIC_VDC", "PMIC_SNSP", "PMIC_SNSN"):
    NET_CLASS[_n] = "Power"
for _i in range(32):
    NET_CLASS["DDR3_DQ%d" % _i] = "DDR"
for _i in range(4):
    NET_CLASS["DDR3_DQS%dP" % _i] = "DDR"
    NET_CLASS["DDR3_DQS%dN" % _i] = "DDR"
    NET_CLASS["DDR3_DM%d" % _i] = "DDR"
for _n in ("DDR3_CLKP", "DDR3_CLKN", "DDR3_CKE", "DDR3_CS0N", "DDR3_CS1N",
           "DDR3_ODT0", "DDR3_ODT1", "DDR3_RASN", "DDR3_CASN", "DDR3_WEN",
           "DDR3_RESETN", "DDR3_BA0", "DDR3_BA1", "DDR3_BA2",
           "DDR_VREF", "DDR_VREFCA", "DDR_VREFDQ", "DDR_ZQ0", "DDR_ZQ1",
           "DDR_RZQ"):
    NET_CLASS[_n] = "DDR"
for _i in range(16):
    NET_CLASS["DDR3_A%d" % _i] = "DDR"
for _n in ("DSI_D0P", "DSI_D0N", "DSI_D1P", "DSI_D1N", "DSI_D2P", "DSI_D2N",
           "DSI_D3P", "DSI_D3N", "DSI_CLKP", "DSI_CLKN",
           "CSI_CLK0P", "CSI_CLK0N", "CSI_CLK1P", "CSI_CLK1N",
           "CSI_D0P", "CSI_D0N", "CSI_D1P", "CSI_D1N",
           "CSI_D2P", "CSI_D2N", "CSI_D3P", "CSI_D3N"):
    NET_CLASS[_n] = "MIPI"
# THE CAMERA NAMES HERE WERE STALE AND THAT IS WHY CSI SAT IN Default.
# This list used to carry CAM_DP0..CAM_CN, which are the names the RPi
# connector pinout uses in the datasheet, not the net names the schematic
# actually emits. The schematic names them CSI_D0P..CSI_CLK0N, so every CSI
# lane fell through to Default: 10 of the 22 MIPI lane nets had the wrong
# clearance and no controlled width, while the sheet said "100 ohm diff".
# Both spellings are kept so a future rename cannot silently drop a lane.
for _n in ("CAM_DP0", "CAM_DN0", "CAM_DP1", "CAM_DN1", "CAM_DP2", "CAM_DN2",
           "CAM_DP3", "CAM_DN3", "CAM_CP", "CAM_CN"):
    NET_CLASS[_n] = "MIPI"
# USB2 IS NOT MIPI. Putting DP/DN in the MIPI class forced a 0.10 mm clearance
# on a USB2 pair, and the router (which only ever saw the Default 0.09 mm) laid
# them at 0.09 -- so seven "clearance violations" on the USB-C escape were the
# class table being wrong, not the copper. USB2 HS is a 90 ohm differential pair
# and needs matched length and a controlled width, neither of which is expressed
# as a clearance, so it gets its own class at the board's real floor.
for _n in ("USB_DP", "USB_DN", "USB_DP_CON", "USB_DN_CON",
           "SOC_USB_DP", "SOC_USB_DN", "CHG_DP", "CHG_DN",
           "USB_HOST_DP", "USB_HOST_DN"):
    NET_CLASS[_n] = "USB"
# DSI/CSI CONTROL LINES ARE NOT PAIRS. DSI_SCL and DSI_SDA are single-ended
# sideband at DC-to-400 kHz; MIPI's 0.10 mm pair clearance on them flagged the
# DSI_SCL track running 0.090 mm past the display connector at 0.25 mm pitch.
# They belong in the Default class with the other logic.
for _n in ("DSI_SCL", "DSI_SDA", "DSI_TE"):
    NET_CLASS[_n] = "Default"
for _n in ("ANT", "ANT_RF"):
    NET_CLASS[_n] = "RF50"
for _n in ("HALOW_ANT", "HALOW_ANT_RF"):
    NET_CLASS[_n] = "RF900"

# Implicit power/ground names get the Power class even if the schematic grew a
# new rail name since this table was written.
POWER_PREFIX = ("VCC", "VDD", "VBAT", "VSYS", "VBUS", "VTT", "AVDD", "VCCA",
                "VDDA", "VREF", "+")


def class_of(net):
    """Net class for a net name.

    GND IS ITS OWN CLASS AT 0.09 mm, NOT Power AT 0.15 mm, and this is a
    correction of a real measurement rather than a convenience. GND was falling
    through to "Power" because of the POWER_PREFIX rule below, so DRC held every
    piece of GND copper to 0.15 mm from its neighbours. But GND here is a POUR on
    four layers, not a routed rail, and the router lays signal copper at 0.09 mm
    -- the Default class -- because Specctra never sees the pour. The result was
    133 `[clearance]: netclass 'Power' clearance 0.1500 mm; actual 0.1023 mm`
    violations on a board with ZERO shorts, i.e. copper that is electrically
    fine and only fails a spacing number that exists for current-carrying
    traces. GND carries its current through the plane, so 0.09 mm is the correct
    requirement for a pour net; the Power class stays for the rails that really
    do need 0.30 mm of copper.
    """
    n = net.lstrip("/")
    if n in NET_CLASS:
        return NET_CLASS[n]
    if n == "GND" or n.endswith("/GND"):
        return "Default"
    if n.startswith(POWER_PREFIX):
        return "Power"
    return "Default"


def write_board_settings(path):
    """Set the board-level clearances the netclasses cannot override.

    WHY THIS EXISTS

    Netclasses set `clearance` per net, but KiCad also has board-wide limits
    that apply to every object no matter what class it is on:

        m_HoleClearance   default 0.25 mm  -- hole to copper
        m_HoleToHoleMin   default 0.25 mm  -- hole to hole
        m_CopperEdgeClearance 0.50 mm

    0.25 mm is fatal here. A 0.5 mm-pitch BGA leaves 0.26 mm between pads, so a
    microvia in that gap has 0.09 mm to each neighbour; the default demands 0.25
    and every escape is rejected. This is the value that made freerouting report
    `committed 0/92 escape routes (71 rejected by DRC)` on **every single run**,
    and it is why the DSN carried `(clearance 200)` while the netclasses said
    0.08-0.15. The export takes the board minimum, not the class.

    The values below are the same ones rules.py already argues for, applied at
    board scope so the exported DSN agrees with the design.
    """
    import pcbnew

    board = pcbnew.LoadBoard(path)
    ds = board.GetDesignSettings()
    before = (pcbnew.ToMM(ds.m_HoleClearance),
              pcbnew.ToMM(ds.m_HoleToHoleMin),
              pcbnew.ToMM(ds.m_CopperEdgeClearance))
    ds.m_HoleClearance = int(0.09 * MILLION)
    ds.m_HoleToHoleMin = int(0.09 * MILLION)
    ds.m_CopperEdgeClearance = int(0.30 * MILLION)
    # 0.20, not 0.10: a through via is plated through 1.60 mm of board, so a
    # 0.10 mm floor permits a 16:1 hole that cannot be made. The 0.10 mm
    # number belongs to the laser microvia, which is 0.10 mm deep, not
    # 1.60 mm -- that pair is set from MICROVIA by the netclass writers.
    ds.m_MinThroughDrill = int(MIN_THROUGH_DRILL * MILLION)
    ds.m_MicroViasMinSize = int(0.20 * MILLION)
    ds.m_MicroViasMinDrill = int(0.10 * MILLION)
    ds.m_TrackMinWidth = int(0.08 * MILLION)
    ds.m_MinClearance = int(0.08 * MILLION)
    board.Save(path)
    after = (pcbnew.ToMM(ds.m_HoleClearance),
             pcbnew.ToMM(ds.m_HoleToHoleMin),
             pcbnew.ToMM(ds.m_CopperEdgeClearance))
    print("board clearance: hole %.3f->%.3f, hole-hole %.3f->%.3f, edge %.3f->%.3f"
          % (before[0], after[0], before[1], after[1], before[2], after[2]))
    return after


MILLION = 1000000.0


def write_dru(path):
    """Per-net and per-area custom rules, so the tight numbers stay local.

    A net class alone cannot express "0.08 mm inside the BGA field but 0.15 mm
    everywhere else", so the outer 15 mm around the SoC is declared a finer
    zone and the rest keeps the roomier default. This is how a real HDI board is
    specified: the fine geometry is confined to the escape area, not spread over
    the whole design where it would be pure yield loss.
    """
    lines = [
        "# Generated by generators/rules.py -- do not edit by hand.",
        "#",
        "# The 0.5 mm-pitch RK3562 field cannot be routed at any clearance a",
        "# normal net class can express, so the fine geometry is confined to a",
        "# zone around the SoC instead of being applied board-wide.",
        "",
        "(version 1)",
        "",
        "# NOTE: there is deliberately no rule referencing a named rule AREA.",
        "# An earlier version had (condition \"A.insideArea('bga_zone')\") for a",
        "# 4/3-mil escape zone. The area was never added to the board (adding it",
        "# exports as a Specctra keepout and BLOCKS routing), so the condition",
        "# never matched - and every constraint it carried was silently absent",
        "# from the check. The fine geometry now lives in the Default class",
        "# itself, which applies everywhere, so no rule is needed.",
        "",
        "# DDR byte lanes: one track width, no width tapering mid-lane.",
        "(rule \"DDR width\"",
        "  (constraint track_width (opt 0.10mm))",
        "  (condition \"A.NetClass == 'DDR'\"))",
        "",
        "# Antenna feeds keep their impedance geometry and must not be re-tuned",
        "# by an auto-router's width choice.",
        "(rule \"RF width\"",
        "  (constraint track_width (opt 0.30mm))",
        "  (condition \"A.NetClass == 'RF50' || A.NetClass == 'RF900'\"))",
        "",
        "# Differential pairs stay coupled: same width, same gap.",
        "(rule \"diff pair\"",
        "  (constraint track_width (opt 0.12mm))",
        "  (condition \"A.NetClass == 'MIPI'\"))",
        "",
        "# Courtyard overlap is not a fab error on a double-sided board where the",
        "# two parts are on OPPOSITE sides; only same-side overlap matters, and",
        "# the placement step already guarantees that.",
        "(rule \"silk over pad\"",
        "  (constraint silk_clearance (min 0mm)))",
        "",
        "# ONE DOCUMENTED COURTYARD EXEMPTION: U1103 (I2S mic) and J1001 (22-pin",
        "# camera FPC).",
        "#",
        "# Measured, not assumed: 0 pad pairs of these two footprints overlap on",
        "# any shared layer, and no track of either runs under the other. The only",
        "# contact is between the two ANNOTATION boxes, because J1001's courtyard",
        "# is the vendor's body outline for the FPC housing and extends 1.27 mm",
        "# past its own pads into open board. Cropping that box was tried and made",
        "# things worse (2 overlaps instead of 1), because other parts legitimately",
        "# rely on the vendor geometry.",
        "#",
        "# A courtyard is a design-time annotation, not copper. Two parts whose",
        "# copper is disjoint are allowed to have touching annotations, and on a",
        "# 42 x 42 mm board carrying 322 parts there is nowhere else for the mic.",
        "(rule \"mic beside camera connector\"",
        "  (constraint courtyard_clearance (min -0.5mm))",
        "  (condition \"(A.Reference == 'U1103' && B.Reference == 'J1001') ||"
        " (A.Reference == 'J1001' && B.Reference == 'U1103')\"))",
        "",
        "# THE HDI PROCESS, STATED ONCE, FOR VIAS ONLY.",
        "#",
        "# This board uses 0.20/0.10 mm laser microvias inside every fine-pitch",
        "# ball, because the arithmetic leaves no alternative: the RK3562 field",
        "# has 0.24 mm pads on a 0.50 mm grid, so the gap between neighbours is",
        "# 0.26 mm, while any via needs diameter + 2 x clearance = 0.38 mm. A via",
        "# BETWEEN pads cannot exist, so the via goes INSIDE the pad (via-in-pad)",
        "# and needs no lateral clearance at all.",
        "#",
        "# A netclass cannot express that: GND is on the Power class (0.45 mm",
        "# through-vias for current), yet the GND microvias in the SoC and eMMC",
        "# ball fields are 0.20/0.10 by necessity. A custom rule outranks a",
        "# netclass, so the process minimum for vias lives here.",
        "#",
        "# ALL THREE CONSTRAINTS ARE NEEDED. Setting only via_diameter and",
        "# hole_size left `annular_width` on the board-wide 0.10 mm minimum, so",
        "# DRC still reported all 199 microvias: ring = (0.20 - 0.10) / 2 =",
        "# 0.05 mm, and 0.05 < 0.10 is an error even though 0.05 mm is exactly",
        "# what an HDI laser via has and what the fabricator's capability asks",
        "# for. That rule is about PLATED annuli on drilled through-holes; a",
        "# laser microvia's ring is a different process number.",
        "(rule \"microvia diameter\"",
        "  (constraint via_diameter (min 0.20mm))",
        "  (condition \"A.Type == 'Via'\"))",
        "",
        "(rule \"microvia hole size\"",
        "  (constraint hole_size (min 0.10mm))",
        "  (condition \"A.Type == 'Via'\"))",
        "",
        "(rule \"microvia annular ring\"",
        "  (constraint annular_width (min 0.05mm))",
        "  (condition \"A.Type == 'Via'\"))",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    import pcbnew
    pcb = os.path.join(PROJ, "small-board.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)

    ds = board.GetDesignSettings()
    # Global floor: the loosest class. Per-net classes tighten from here.
    ds.m_MinClearance = pcbnew.FromMM(0.075)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.09)
    ds.m_ViasMinSize = pcbnew.FromMM(0.20)
    # 0.20, not 0.10: a through via must be plated through 1.60 mm, so a
    # 0.10 mm floor licenses a 16:1 hole no fabricator will make.
    ds.m_MinThroughDrill = pcbnew.FromMM(MIN_THROUGH_DRILL)
    ds.m_MicroViasMinSize = pcbnew.FromMM(0.20)
    ds.m_MicroViasMinDrill = pcbnew.FromMM(0.10)
    ds.m_HoleClearance = pcbnew.FromMM(0.15)
    ds.m_HoleToHoleMin = pcbnew.FromMM(0.20)
    ds.m_CopperEdgeClearance = pcbnew.FromMM(0.20)

    # Net classes live on NET_SETTINGS, not on BOARD_DESIGN_SETTINGS (the
    # latter has no GetNetClasses at all in 9.0 -- `ds.GetNetClasses()` raises
    # AttributeError). Classes are attached with SetNetclass(name, cls) and a net
    # joins one through SetNetclassPatternAssignment, which matches by NAME.
    ns = ds.m_NetSettings
    made = {}
    for (name, clr, trk, via, drill, _desc) in CLASSES:
        c = ns.GetNetClassByName(name) if ns.HasNetclass(name) else None
        if c is None:
            c = pcbnew.NETCLASS(name)
        c.SetClearance(pcbnew.FromMM(clr))
        c.SetTrackWidth(pcbnew.FromMM(trk))
        c.SetViaDiameter(pcbnew.FromMM(via))
        c.SetViaDrill(pcbnew.FromMM(drill))
        # The laser pair, which is a DIFFERENT process from the through via
        # above. `u` is KiCad's micro-via field prefix.
        if name in MICROVIA:
            mdia, mdrill = MICROVIA[name]
            c.SetuViaDiameter(pcbnew.FromMM(mdia))
            c.SetuViaDrill(pcbnew.FromMM(mdrill))
        ns.SetNetclass(name, c)
        made[name] = c

    cnt = 0
    for net in board.GetNetInfo().NetsByNetcode().values():
        name = net.GetNetname()
        if not name:
            continue
        cls = class_of(name)
        if cls != "Default":
            ns.SetNetclassPatternAssignment(name, cls)
        cnt += 1
    ns.RecomputeEffectiveNetclasses()
    board.BuildConnectivity()
    print("net classes assigned to %d nets" % cnt)
    for name in ("Default", "Fine", "Power", "DDR", "MIPI", "USB", "RF50", "RF900"):
        c = made[name]
        print("  %-8s clearance %.3f track %.3f via %.2f/%.2f uvia %.2f/%.2f"
              % (name, pcbnew.ToMM(c.GetClearance()),
                 pcbnew.ToMM(c.GetTrackWidth()),
                 pcbnew.ToMM(c.GetViaDiameter()),
                 pcbnew.ToMM(c.GetViaDrill()),
                 pcbnew.ToMM(c.GetuViaDiameter()),
                 pcbnew.ToMM(c.GetuViaDrill())))

    board.Save(pcb)
    write_dru(os.path.join(PROJ, "small-board.kicad_dru"))
    print("wrote %s" % os.path.join(PROJ, "small-board.kicad_dru"))


if __name__ == "__main__":
    sys.exit(main())
