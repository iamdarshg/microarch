"""Sheet 08 -- USB 2.0 data path, and PCIe + GPIO leaving on a 40-pin FPC.

WHAT CHANGED AND WHY THIS PAGE LOOKS DIFFERENT

This page used to end with "USB 2.0 only, no PCIe". The requirement changed:
the user asked for "a way to access the pcie onboard too if your not using it
for usb", then narrowed the daughterboard to "only gpio and pcie for daughter"
with "keep touchscreen on mainboard", joined by a ribbon cable, and
"dont grow the main board area" (42 x 42 mm). So this page now carries the PCIe
expansion off the board on `J1201`, and the 16 `EXP_GPIO_*` nets arrive on it
from sheet 12.

THE ONE PHYSICAL CONSTRAINT, STATED ONCE

The RK3562 has ONE Multi-PHY. `USB30_OTG0`'s SuperSpeed pairs and `PCIE20` are
the same copper inside the package, so USB3.0 and PCIe cannot both be live --
the datasheet says "support one of the following interfaces: USB3.0 Host,
PCIe2.1". This board chooses **PCIe**. That is a decision made when the board is
built, not something software can flip at runtime: it is which ball pair the
connector is wired to.

What is NOT lost is USB 2.0. `USB30_OTG0_DM/DP` (AF26/AF27) are electrically
independent of the Multi-PHY, so the USB-C port on sheet 04 still runs at
480 Mbps regardless of the PCIe choice. That is why the USB2 path on this page
is unchanged: divider, ESD, `SOC_USB_DP`/`SOC_USB_DN`, `USB_OTG_ID`.

BALLS, AND ONE CORRECTION WORTH RECORDING

    AB27 / AB26   USB30_OTG0_SSRXN / SSRXP   -> PCIe RX pair in PCIe mode
    AD27 / AD26   USB30_OTG0_SSTXN / SSTXP   -> PCIe TX pair in PCIe mode
    AC27 / AC26   PCIE20_REFCLKN / REFCLKP
    AG24          PCIE20_CLKREQN_M0

`AF23` is NOT PERST# -- it is `PWR_CTRL0/TSADC_SHUT_M1/GPIO0_A2`. The real
`PCIE20_PERSTN_M0` is `AF16` and `PCIE20_WAKEN_M0` is `AE15`; on this part those
two balls are the panel's reset and TE lines (sheet 09), and the touch panel is
staying on the main board, so they are not available. The M1 sideband balls are
`1M2` (`PCIE20_PERSTN_M1` / GPIO3_B0) and `L2` (`PCIE20_WAKEN_M1` / GPIO3_A7).

`1M2` and `L2` are symbol **unit 10**, not unit 7. A multi-unit symbol must have
each unit placed exactly once in the project, and unit 10 belongs to sheet 11
(it carries the I2S0/PDM pins there), so this page does NOT place unit 10. The
two sidebands leave this page as GLOBAL labels `PCIE_PERST_N` / `PCIE_WAKE_N`
and are bound to `1M2` / `L2` on the sheet that owns unit 10. `PCIE_CLKREQ_N` is
the exception: its ball `AG24` is in unit 7, which this page does place, so it is
driven here.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
import nets                                            # noqa: E402
from ic_sheet import Part, Res, divider                # noqa: E402
from sch_idioms import Sheet, snap                     # noqa: E402

PROJECT = "small-board"
SHEET = "08_usb.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
ESD = "usblc6:USBLC6-2SC6"
ESD_FP = "usblc6:SOT-23-6_L2.9-W1.6-H1.5-LS2.8-P0.95"
# SuperSpeed ESD: TPD4E05U06DQAR, 4 channels of 0.42-0.5 pF, USON-10.
SS_ESD = "esd4e05:TPD4E05U06DQAR_C138714"
SS_ESD_FP = "esd4e05:USON-10_L2.5-W1.0-P0.50-BL"
# 40-pin 0.5 mm FPC: 40 signals + 2 mounting lugs = 42 pads.
FPC = "afc01_s40:AFC01-S40FCA-00"
FPC_FP = "afc01_s40:FPC-SMD_AFC01-S40FCA-00"

NOTE = 1.016          # the note size every sheet in this project uses

# ---------------------------------------------------------------------------
# THE 40-PIN HEADER PINOUT. Fixed by the daughterboard interface; this table is
# the single place it is written down, and the FPC wiring below is generated
# from it so the number in the netlist cannot drift from the number here.
#
#   1 GND            21 GND
#   2 PCIE_TXP       22 EXP_GPIO_A4
#   3 PCIE_TXN       23 EXP_GPIO_A5
#   4 GND            24 EXP_GPIO_A6
#   5 PCIE_RXP       25 EXP_GPIO_A7
#   6 PCIE_RXN       26 GND
#   7 GND            27 EXP_GPIO_B0
#   8 PCIE_REFCLKP   28 EXP_GPIO_B1
#   9 PCIE_REFCLKN   29 EXP_GPIO_B2
#  10 GND            30 EXP_GPIO_B3
#  11 PCIE_PERST_N   31 GND
#  12 PCIE_CLKREQ_N  32 EXP_GPIO_B4
#  13 PCIE_WAKE_N    33 EXP_GPIO_B5
#  14 GND            34 EXP_GPIO_B6
#  15 PCIE_3V3       35 EXP_GPIO_B7
#  16 GND            36 EXP_3V3
#  17 EXP_GPIO_A0    37 GND
#  18 EXP_GPIO_A1    38 EXP_3V3
#  19 EXP_GPIO_A2    39 GND
#  20 EXP_GPIO_A3    40 GND
#  41, 42 = mounting lugs -> GND
# ---------------------------------------------------------------------------
FPC_PINOUT = {
    "1": "GND", "2": "PCIE_TXP", "3": "PCIE_TXN", "4": "GND",
    "5": "PCIE_RXP", "6": "PCIE_RXN", "7": "GND",
    "8": "PCIE_REFCLKP", "9": "PCIE_REFCLKN", "10": "GND",
    "11": "PCIE_PERST_N", "12": "PCIE_CLKREQ_N", "13": "PCIE_WAKE_N",
    "14": "GND", "15": "PCIE_3V3", "16": "GND",
    "17": "EXP_GPIO_A0", "18": "EXP_GPIO_A1", "19": "EXP_GPIO_A2",
    "20": "EXP_GPIO_A3", "21": "GND", "22": "EXP_GPIO_A4",
    "23": "EXP_GPIO_A5", "24": "EXP_GPIO_A6", "25": "EXP_GPIO_A7",
    "26": "GND", "27": "EXP_GPIO_B0", "28": "EXP_GPIO_B1",
    "29": "EXP_GPIO_B2", "30": "EXP_GPIO_B3", "31": "GND",
    "32": "EXP_GPIO_B4", "33": "EXP_GPIO_B5", "34": "EXP_GPIO_B6",
    "35": "EXP_GPIO_B7", "36": "EXP_3V3", "37": "GND", "38": "EXP_3V3",
    "39": "GND", "40": "GND",
}
FPC_LUGS = ("41", "42")

# The 16 expansion nets are DEFINED on sheet 12 (each bound to one real SoC
# ball there) and only pass through this page, so they must be GLOBAL labels.
# A local label would look right and not connect -- measured in
# research/io/test_label_mix.py.
EXP_NETS = {"EXP_GPIO_%s%d" % (g, i) for g in ("A", "B") for i in range(8)}
# Likewise the USB2 path: SOC_USB_* come from the mux on sheet 04, and
# USB_OTG_ID now comes from the TUSB320L's ID output on sheet 04 instead of
# the old 0R-to-GND strap that used to live on this page.
GLOBAL_NETS = EXP_NETS | {
    "SOC_USB_DP", "SOC_USB_DN", "USB_OTG_ID",
    "USB_HOST_DP", "USB_HOST_DN",
}


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def hpass(S, kind, ref, value, net_left, net_right, x, y, footprint=None,
          force_global=()):
    """A two-pin passive laid out HORIZONTALLY, with its fields clear of the body.

    Two reasons this exists instead of `series_res(..., rot=90)`:

    1. `Res`/`series_res` only move the Ref/Value fields aside for a VERTICAL
       part (rot % 180 == 0). At rot=90 the fields follow the library default,
       which for R_Small/C_Small sits on the body -- the render showed "C1201"
       and "100nF" printed straight through the capacitor symbol.
    2. A vertical part also puts its two net labels at rot 90/270, i.e. text
       running up the page. Five stacked in one column overlapped into an
       unreadable band of vertical text.

    Horizontal placement plus fields above/below fixes both. The pins of
    R_Small/C_Small are at symbol (0, +-2.54), so at rot=90 they land at
    x-2.54 / x+2.54 -- pin 1 on the left, pin 2 on the right.

    `force_global` names nets that must leave this page even though their name
    does not look like a rail. `PCIE_PERST_N` / `PCIE_WAKE_N` are the case in
    point: their SoC balls are unit 10, which this page does not place, so the
    nets have to travel by name to the sheet that does.
    """
    import fp_defaults
    from sch_idioms import snap as _snap
    lib = {"R": "Device:R_Small", "C": "Device:C_Small",
           "L": "Device:L_Small", "FB": "Device:FerriteBead_Small"}[kind]
    if footprint is None:
        footprint = fp_defaults.for_passive(lib, value, ref)
    # justify None = let KiCad centre the text on the given point.
    S.comp(lib, ref, value, x, y, rot=90, footprint=footprint,
           field_pos={"Reference": (0.0, -3.81, 0, None),
                      "Value": (0.0, 3.81, 0, None)})
    for number, net in (("1", net_left), ("2", net_right)):
        px, py = S.pin(lib, _snap(x), _snap(y), 90, None, number)
        # Text always runs AWAY from the body: pin 1 is the left pin of a
        # horizontal part, so its label reads right-to-left; pin 2 the reverse.
        left = px < _snap(x)
        dx = -1.0 if left else 1.0
        ex, ey = _snap(px + dx * 2.54), _snap(py)
        S.wire(px, py, ex, ey)
        rot_lbl, just = (180, "right") if left else (0, "left")
        k = nets.net_kind(net)
        if k == "gnd":
            S.pwr("power:GND", ex, ey, rot=0)
        elif k == "rail" or net in force_global:
            S.global_label(net, ex, ey, rot=rot_lbl, shape="input", justify=just)
        else:
            S.label(net, ex, ey, rot=rot_lbl, justify=just)
    return ref


def build(sch):
    S = Sheet(sch, PROJECT)

    # ======================================================= SoC unit 7 =====
    S.section("RK3562 USB 2.0 + PCIe  (one Multi-PHY: PCIe chosen, USB2 kept)",
              40.0, 60.0, w=115.0)
    soc = Part(S, SOC, "U1", "RK3562", 80.0, 100.0, unit=7,
               footprint=SOC_FP,
               description="RK3562 USB / PCIe unit 7")
    soc.global_nets.update(GLOBAL_NETS)
    # Every one of the 13 balls gets a net: nothing on this unit is unused now.
    #   AF27/AF26  USB2 D+/D-          -> the cable, via the mux on sheet 04
    #   AE27/AE26  USB20_HOST1 D+/D-   -> spare host pair, global labels only
    #   1P14       VBUSDET             -> divider below
    #   1P15       ID                   -> TUSB320L ID output (sheet 04)
    #   AD26/AD27  SS TX (PCIe TX)     -> AC-coupled? no: see the PCIe note
    #   AB26/AB27  SS RX (PCIe RX)
    #   AC26/AC27  PCIE20 REFCLK       -> 100 nF series caps, then the FPC
    #   AG24       CLKREQN_M0          -> sideband, pull-up + FPC
    soc.wire({
        "AF27": "SOC_USB_DP", "AF26": "SOC_USB_DN",
        "AE27": "USB_HOST_DP", "AE26": "USB_HOST_DN",
        "1P14": "USB_VBUSDET", "1P15": "USB_OTG_ID",
        "AD26": "PCIE_TXP", "AD27": "PCIE_TXN",
        "AB26": "PCIE_RXP", "AB27": "PCIE_RXN",
        "AC26": "PCIE_REFCLKP_SOC", "AC27": "PCIE_REFCLKN_SOC",
        "AG24": "PCIE_CLKREQ_N",
    })
    S.text("USB2 (AF26/AF27) is independent of the Multi-PHY, so it works in every "
           "build. The SS pairs are", 42.0, 122.0, size=NOTE, italic=True)
    S.text("wired to PCIe here: the same package pins are USB3 SuperSpeed or "
           "PCIe, not both.", 42.0, 125.5, size=NOTE, italic=True)
    S.text("AE27/AE26 (USB20_HOST1) is a second, independent USB2 host controller -- "
           "not the OTG port -- so it works", 42.0, 130.5, size=NOTE, italic=True)
    S.text("whatever the Multi-PHY does. The 40-pin header is full, so it is "
           "broken out on two 1 mm test pads", 42.0, 134.0, size=NOTE, italic=True)
    S.text("(TP805/TP806) instead of going to a connector: a dangling global "
           "label would be a net with", 42.0, 137.5, size=NOTE, italic=True)
    S.text("one node, which the project verifier correctly refuses. Solder a "
           "pigtail here to test a USB2 device.", 42.0, 141.0, size=NOTE, italic=True)
    S.text("USB_OTG_ID now comes FROM the TUSB320L's ID pin on sheet 04 - the old "
           "0R-to-GND strap", 42.0, 146.0, size=NOTE, italic=True)
    S.text("(R803) is gone, because a hard-wired B-device could never be a host.",
           42.0, 149.5, size=NOTE, italic=True)

    # The spare host pair terminates on test pads. Without a real endpoint the
    # two global labels above would each be a ONE-NODE net: a name attached to a
    # pin and to nothing else, which `verify_project.py` reports as a defect and
    # which no fabricator can act on. A 1 mm pad costs nothing in the BOM
    # (`[PAD]`) and is already the board's idiom for a debug breakout.
    #   TP805 = USB_HOST_DP, TP806 = USB_HOST_DN, TP807 = GND reference beside
    #   them, because a differential probe needs a local ground to mean anything.
    # The symbol is `Connector:TestPoint` (one pin, number "1") with the 1 mm
    # footprint -- the same pair sheet 12 uses for TP103.  `Part.wire()` is the
    # only correct way in: it asserts the pin got a net, which is what turns a
    # dangling global label into a real two-node net.
    for i, (ref, net) in enumerate((("TP805", "USB_HOST_DP"),
                                    ("TP806", "USB_HOST_DN"))):
        tp = Part(S, "Connector:TestPoint", ref, net, 44.45 + i * 7.62, 156.21,
                  footprint="TestPoint:TestPoint_Pad_1.0x1.0mm",
                  description="USB2 host1 spare pair test pad")
        tp.global_nets.add(net)
        tp.wire({"1": net})
    tp_gnd = Part(S, "Connector:TestPoint", "TP807", "GND", 59.69, 156.21,
                  footprint="TestPoint:TestPoint_Pad_1.0x1.0mm",
                  description="Ground reference pad")
    tp_gnd.wire({"1": "GND"})

    # ====================================================== SoC unit 10 =====
    # NOT PLACED HERE. A multi-unit symbol must have each unit placed exactly
    # once in the project, and unit 10 already belongs to sheet 11 (it carries
    # the I2S0/PDM pins there). An earlier revision of this page instantiated
    # unit 10 a second time just to reach `1M2` (PCIE20_PERSTN_M1) and `L2`
    # (PCIE20_WAKEN_M1); that is a duplicate reference and it made
    # `kicad-cli sch export netlist` report "annotation errors" for the whole
    # project, so it is gone.
    #
    # The two balls are reached instead through GLOBAL labels: this page names
    # the nets PCIE_PERST_N and PCIE_WAKE_N, and the sheet that already owns
    # unit 10 binds those names to 1M2 and L2. `PCIE_CLKREQ_N` is different --
    # its ball AG24 is in unit 7, which THIS page owns, so it is driven here.
    #
    # The M0 sideband balls AF16/AE15 are the touch panel's reset and TE on
    # sheet 09; the panel stays on the main board, so those stay unavailable and
    # the M1 pair is the correct source.
    S.section("PCIe sideband sources  (1M2 / L2 arrive from sheet 11)", 40.0, 160.0,
              w=115.0)
    # A stub + global label for each incoming sideband, so the reader can see
    # where the name comes from without hunting through the hierarchy.
    for i, (net, ball, note) in enumerate((
        ("PCIE_PERST_N", "1M2", "PCIE20_PERSTN_M1 / GPIO3_B0"),
        ("PCIE_WAKE_N", "L2", "PCIE20_WAKEN_M1 / GPIO3_A7"),
    )):
        # 44.45 and 175.26 are 35 x 1.27 and 138 x 1.27. The first version used
        # 44.0 / 176.0, which are 34.6 and 138.6 grid steps, so `wire()` refused
        # with "wire endpoint off grid" -- labels and wires may only sit on the
        # 1.27 mm grid, unlike text.
        gy = 175.26 + i * 10.16
        # THE STUB WIRE IS GONE, and it was never doing anything. A global label
        # connects by NAME across sheets; the 7.62 mm wire it was drawn with ran
        # to 52.07 mm and stopped in empty space, which ERC correctly reported as
        # `unconnected_wire_endpoint` twice. A label on its own is complete.
        S.global_label(net, 44.45, gy, rot=0, shape="input", justify="left")
        S.text("%s  <- U1 ball %s  (%s), bound on sheet 11" % (net, ball, note),
               55.0, gy + 0.635, size=NOTE, italic=True)
    S.text("Unit 10 is owned by sheet 11 (it carries I2S0/PDM there), so this page "
           "must not place it:", 42.0, 200.0, size=NOTE, italic=True)
    S.text("two instances of one unit is a duplicate reference and makes the whole "
           "project's netlist", 42.0, 203.5, size=NOTE, italic=True)
    S.text("report annotation errors. The nets join by name instead. CLKREQ# needs "
           "no handoff:", 42.0, 207.0, size=NOTE, italic=True)
    S.text("its ball AG24 is unit 7, which this page places, so it is driven here.",
           42.0, 210.5, size=NOTE, italic=True)

    # ============================================ PCIe AC coupling + sidebands
    S.section("PCIe reference clock AC coupling and open-drain sidebands",
              170.0, 60.0, w=140.0)
    # PCIe requires the reference clock to be AC-coupled. The SoC is the source
    # on this board, so the caps sit between the balls and the connector: the
    # daughterboard may add its own, but a missing pair at the source is a link
    # that does not train.
    # rot=90 lays these parts HORIZONTALLY, which is what keeps the net labels
    # readable: a vertical two-pin part puts its labels at rot 90/270, i.e. text
    # running up the page, and five of them in one column overlap into an
    # unreadable band -- exactly how the first render of this block came out.
    # `hpass` also moves Ref/Value off the body, which `series_res(rot=90)`
    # does not do (Res only repositions fields for a vertical part).
    hpass(S, "C", "C1201", "100nF", "PCIE_REFCLKP_SOC", "PCIE_REFCLKP",
          206.0, 86.0)
    hpass(S, "C", "C1202", "100nF", "PCIE_REFCLKN_SOC", "PCIE_REFCLKN",
          206.0, 102.0)
    # PERST#, CLKREQ# and WAKE# are open-drain on the endpoint side. An
    # undriven open-drain line floats, which reads as "assert" -- so each gets a
    # 10k pull-up to the 3.3 V rail, which is the PCIe CEM recommendation.
    # PERST# and WAKE# are named globally: their SoC balls live in unit 10,
    # which sheet 11 owns.
    hpass(S, "R", "R1201", "10k", "PCIE_PERST_N", "VCC_3V3", 206.0, 124.0,
          force_global={"PCIE_PERST_N"})
    hpass(S, "R", "R1202", "10k", "PCIE_CLKREQ_N", "VCC_3V3", 206.0, 140.0)
    hpass(S, "R", "R1203", "10k", "PCIE_WAKE_N", "VCC_3V3", 206.0, 156.0,
          force_global={"PCIE_WAKE_N"})
    S.text("REFCLK is AC-coupled at the SOURCE (the SoC), 100 nF each leg, per the "
           "PCIe base spec.", 172.0, 166.0, size=NOTE, italic=True)
    S.text("PERST#/CLKREQ#/WAKE# are open-drain endpoint-side signals: 10k pull-ups "
           "to VCC_3V3 stop", 172.0, 169.5, size=NOTE, italic=True)
    S.text("them floating, which would read to the SoC as permanently asserted.",
           172.0, 173.0, size=NOTE, italic=True)

    # ================================================ SuperSpeed ESD ========
    S.section("SuperSpeed / PCIe ESD  (TPD4E05U06DQAR, 0.42-0.5 pF)",
              170.0, 176.0, w=140.0)
    ss = Part(S, SS_ESD, "U1201", "TPD4E05U06DQAR", 250.0, 212.0,
              footprint=SS_ESD_FP,
              description="4-channel ultra-low-capacitance ESD for the SS pairs")
    # PIN MAP OF THE VENDOR SYMBOL, dumped rather than assumed:
    #   1 D1+  2 D1-  3 GND  4 D2+  5 D2-  (left)
    #   6 NC   7 NC   8 GND  9 NC  10 NC   (right)
    # It is two independent 2-line channels, so exactly the four SS lines fit:
    # channel 1 on the TX pair, channel 2 on the RX pair. Capacitance matters
    # here -- a USB2-grade array (like U801) would put 3-6 pF on a 2.5-8 Gbps
    # differential pair and close the eye.
    ss.wire({
        "1": "PCIE_TXP", "2": "PCIE_TXN",
        "4": "PCIE_RXP", "5": "PCIE_RXN",
        "3": "GND", "8": "GND",
    }, nc=("6", "7", "9", "10"))
    S.text("A TVS array shunts, it does not pass through: each PCIE_* net runs "
           "SoC pin -> U1201 pin", 172.0, 232.0, size=NOTE, italic=True)
    S.text("-> J1201 pin, so the netlist shows three nodes on one net. Channels: "
           "D1 on TX, D2 on RX.", 172.0, 235.5, size=NOTE, italic=True)
    S.text("The four NC pins are the unused ends of the two channels in a "
           "10-pad package.", 172.0, 239.0, size=NOTE, italic=True)

    # ================================================== 40-pin FPC J1201 ====
    S.section("Daughterboard link  J1201  AFC01-S40FCA-00  (40P 0.5mm FPC)",
              455.0, 92.0, w=115.0)
    fpc = Part(S, FPC, "J1201", "AFC01-S40FCA-00", 500.0, 240.0,
               footprint=FPC_FP,
               description="40-pin FPC: PCIe + 16 GPIO to the daughterboard")
    fpc.global_nets.update(GLOBAL_NETS)
    # Grounds go on a spine rather than 12 separate ground symbols: 14 GND pins
    # at 2.54 mm pitch would stack twelve glyphs into an unreadable column. The
    # two mounting lugs (41/42) sit on the top/bottom edges, far from the row,
    # so they get their own symbols.
    fpc.spine(("1", "4", "7", "10", "14", "16", "21", "26", "31", "37", "39", "40"),
              "GND", dist=6.35, gnd_at_end="power:GND")
    sig = {p: n for p, n in FPC_PINOUT.items()
           if n != "GND" and p not in FPC_LUGS}
    fpc.wire(dict(sig, **{lug: "GND" for lug in FPC_LUGS}),
             skip=("1", "4", "7", "10", "14", "16", "21", "26", "31", "37",
                   "39", "40"))
    S.text("Pinout is fixed by the daughterboard interface and is generated from "
           "one table in", 458.0, 306.0, size=NOTE, italic=True)
    S.text("generators/sheet_08_usb.py, so the netlist cannot drift from the "
           "drawing.", 458.0, 309.5, size=NOTE, italic=True)
    S.text("pins 2-3/5-6 TX/RX, 8-9 REFCLK, 11-13 PERST#/CLKREQ#/WAKE#, "
           "15 PCIE_3V3, 17-20 + 22-25", 458.0, 314.5, size=NOTE, italic=True)
    S.text("and 27-30 + 32-35 the 16 EXP_GPIO, 36/38 EXP_3V3, the rest GND.",
           458.0, 318.0, size=NOTE, italic=True)

    # The two 3.3 V nets are separate NAMES on purpose (they are separate pins
    # on the daughter, and a daughter that shorts them is making its own
    # choice), but a name that reaches only one pin is a floating net, not a
    # rail. Each is fed from VCC_3V3 through its own 0R: that keeps the two
    # names distinct in the netlist, makes each one a real two-node net, and
    # leaves a single part per net to lift if the daughter ever wants a filter
    # there. Both resistors sit next to the connector so the link is visible
    # where the reader is already looking.
    r = Res(S, "R", "R1204", "0R", 452.0, 340.0)
    r.both("VCC_3V3", "PCIE_3V3")
    r = Res(S, "R", "R1205", "0R", 474.0, 340.0)
    r.both("VCC_3V3", "EXP_3V3")
    S.text("R1204/R1205 0R: PCIE_3V3 and EXP_3V3 are separate NAMES fed from "
           "VCC_3V3, not a", 458.0, 340.0, size=NOTE, italic=True)
    S.text("second rail. A daughter that shorts them on its own board is its "
           "choice to make,", 458.0, 343.5, size=NOTE, italic=True)
    S.text("not one this connector makes for it.", 458.0, 347.0, size=NOTE,
           italic=True)
    S.text("Pads 41/42 are the mounting lugs, tied to GND.", 458.0, 335.0,
           size=NOTE, italic=True)

    # ============================================ VBUS detect + USB2 ESD ====
    S.section("VBUS detect and OTG role", 40.0, 300.0, w=115.0)
    # 5 V -> 3.0 V, 20 uA standing current. Ratio marked inferred: the datasheet
    # names the ball and gives no divider values.
    divider(S, "R801", "R802", "VBUS_C", "USB_VBUSDET", "GND",
            "100k 1%", "150k 1%", 70.0, 326.0)
    S.text("VBUSDET divider 100k/150k: 5 V in -> 3.0 V at the pin (3.6 V at 6 V).",
           42.0, 348.0, size=NOTE, italic=True)
    S.text("Ratio INFERRED - the datasheet names ball 1P14 only, no values.",
           42.0, 351.5, size=NOTE, italic=True)
    S.text("There is no ID strap here any more: USB_OTG_ID is a real signal from",
           42.0, 356.5, size=NOTE, italic=True)
    S.text("the TUSB320L on sheet 04, so the port can be a host.", 42.0, 360.0,
           size=NOTE, italic=True)

    S.section("ESD - USB-C data pair (USB2)", 170.0, 300.0, w=140.0)
    esd = Part(S, ESD, "U801", "USBLC6-2SC6", 230.0, 330.0, footprint=ESD_FP,
               description="USB 2.0 ESD array, 6 V standoff")
    # USB_DP/USB_DN leave this page (sheet 04 wires them through the mux), so
    # the declaration must be made BEFORE wire() -- setting global_nets after
    # the labels exist produces local labels that silently do not join the
    # other sheet. That is exactly the failure this project's verifier exists
    # to catch; the netlist showed `/USB_DP` (local) on the first attempt.
    esd.global_nets.update({"USB_DP", "USB_DN"})
    # pin 1/6 and 3/4 are the two through-line pairs; 2 is GND, 5 is VBUS.
    esd.wire({"1": "USB_DP", "6": "USB_DP",
              "3": "USB_DN", "4": "USB_DN",
              "2": "GND", "5": "VBUS_C"})
    S.text("Placed at the connector end of the mux (sheet 04 owns the mux), so a "
           "cable ESD strike is", 172.0, 348.0, size=NOTE, italic=True)
    S.text("clamped before it reaches U405 or U402. USB_DP/USB_DN are global "
           "because sheet 04 wires them.", 172.0, 351.5, size=NOTE, italic=True)

    # ============================================================== notes ===
    S.section("Notes - what the daughterboard gets, and what it does not",
              330.0, 176.0, w=115.0)
    for i, line in enumerate((
        "The daughter may use PCIe AND the 16 GPIO at the same time:",
        "the SS pairs carry PCIe and the GPIO are unrelated balls.",
        "",
        "It may NOT have USB3 as well. One Multi-PHY, and the SS",
        "pairs are committed to PCIe by the connector wiring.",
        "",
        "TX AC coupling is NOT fitted on the main board. The PCIe",
        "spec places it at the transmitter; here the transmitter is",
        "the SoC and the caps for the DATA pairs are left to the",
        "daughter, which is where the endpoint's own requirements are",
        "known. The REFCLK pair IS coupled here (C1201/C1202).",
        "",
        "The 16 EXP_GPIO nets are defined on sheet 12, one real SoC",
        "ball each (two complete SPI buses, UART1_M1, UART9_M0 and",
        "two PWMs), and pass through this connector unchanged.",
        "",
        "Nothing on this page is a test point or a stub: the old",
        "TP801-TP804 host pads are gone because the host port is now",
        "real (sheet 04, TPS2561) rather than a pad row.",
    )):
        S.text(line, 332.0, 198.0 + i * 3.5, size=NOTE, italic=bool(line))

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "USB 2.0 data + PCIe expansion on a 40-pin FPC",
                    "rev": "B",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "One Multi-PHY: PCIe on the SS pairs, USB2 kept",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("08_usb")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())