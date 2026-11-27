"""Sheet 12 -- GPIO expansion, debug UART header, recovery button, backlight PWM.

WHAT THIS PAGE IS FOR

The RK3562's 28-ball parallel RGB bus (`VO_LCDC`) has no display to drive here:
the panel on sheet 09 is MIPI DSI, which shares no balls with it. So the unit
would exist only to be left unconnected -- and an unplaced or unlabelled ball is
exactly what the assembled-netlist check catches. This page places the unit and
gives every ball a job:

1. SIXTEEN BALLS BECOME THE GPIO EXPANSION. The user asked for a small
   form-factor GPIO connector on the daughterboard and kept the main board from
   growing to hold it ("only gpio and pcie for daughter"). So the 16 nets
   `EXP_GPIO_A0..A7` / `EXP_GPIO_B0..B7` are DEFINED HERE, each bound to one
   real SoC ball, and leave the main board on the 40-pin FPC `J1201` on sheet
   08. The header itself lives on the daughter. These are global labels
   because a local label does not cross sheets -- measured, not assumed, in
   `research/io/test_label_mix.py`.

   The 16 are not anonymous GPIOs. They are chosen so the ribbon carries two
   COMPLETE SPI buses (SPI1 and SPI2), one complete 4-wire UART (UART1_M1), a
   2-wire UART (UART9_M0) and two PWMs (PWM12/PWM13) at the same time, and the
   table on the page names every ball's remaining alternate functions so the
   daughter's designer can see "A4..A7 are also I2C2" without opening the TRM.

2. ONE BALL IS REUSED AS THE PANEL BACKLIGHT PWM. `DSI_PWM` on sheet 09 (the
   dim input) needs a PWM source and every PWM ball in unit 11 is already
   spoken for: `AE16/AG17/AE18/AG19/AF17/1R11/AF19/AE19` carry the HaLow SPI and
   its sidebands, `AG21` is the status LED, `AF16/AE15` are the panel reset and
   TE, `1M1/1L1/E1/D3` are the two I2C buses. `N2` is `VO_LCDC_D4/PWM14_M0`,
   i.e. a PWM on a ball whose primary function this design does not use, and
   the pin sits on this page where the substitution is visible.

3. A REAL DEBUG UART HEADER REPLACES THE TEST PADS. `UART0_M0` is the boot
   console and, before Linux enumerates USB, the only way in. It used to exist
   as two 1 mm probe pads `TP101/TP102`; the user asked for a header
   ("Debug UART header Bootloader and kernel debugging Essential"), so `J1301`
   is a 1x4 1.27 mm through-hole part: VCC_3V3 / TX / RX / GND. Through-hole
   and through-soldered on purpose -- a pogo fixture still works on it, and a
   shell can reach it without a connector hanging off a 42 mm board.

   WHY A 1.27 mm THT HEADER AND NOT 0.1 INCH

   A 0.1-inch header is 5 mm of board and needs a housing cut that this
   enclosure does not have. 1.27 mm on 4 pins is one 2.6 x 5.8 mm row, costs
   $0.05, and the pitch is fine enough that the four pads still work as a probe
   target at bring-up. `TP103` (GND) is kept because a UART ground clip needs
   somewhere to land that is not a capacitor can.

4. THE RECOVERY / MASKROM BUTTON. The RK3562 has no MaskROM pin. Recovery is
   the `SARADC0_IN1` boot strap (`RECOVERY_N`, ball F26, sheet 01): sheet 01
   holds it at GND through `R116` 10 kOhm, which IS the normal eMMC-boot
   default, and the boot ROM samples the pin HIGH at power-up to come up in USB
   download mode. So `SW1301` must pull the strap UP, through `R1301` 1 kOhm to
   VCC_1V8. A pull-down button could never change the strap, which is the
   mistake the old note on sheet 01 made.

   The power button is NOT here: `SW401` on sheet 04 is the PMIC's PWRON and is
   not duplicated. A page note points at it.

Every number on this page is either read out of the generator sources or is a
TRM-derived mapping that is labelled as inferred where it is inferred.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from ic_sheet import Part, Res                         # noqa: E402
from sch_idioms import Sheet, snap                     # noqa: E402

PROJECT = "small-board"
SHEET = "12_gpio.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
TP_FP = "TestPoint:TestPoint_Pad_1.0x1.0mm"
HDR = "pz127_1x04:PZ127-1-04-Z"
# The vendored library holds exactly one land pattern and it is called
# HDR-TH_4P-P1.27-V-M. The LCSC listing spells it HDR-TH_4P-P1.27-M-LI-1X4P and
# no CAD file ever existed under that name; `fp_resolve` would have silently
# substituted it, so the real filename is used here instead.
HDR_FP = "pz127_1x04:HDR-TH_4P-P1.27-V-M"
SW = "TS-1187A:TS-1187A-B-A-B"
# Resolved by fp_resolve to TS-1187A:SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5,
# the same land pattern SW401 on sheet 04 uses.
SW_FP = "TS-1187A:SW-4P_L4.5-W4.5"

# ---------------------------------------------------------------------------
# The 16 expansion nets: net -> (ball, GPIO name, remaining alternate functions)
#
# Order is the ribbon order: A0..A7 then B0..B7. Grouped so a daughter can use
# a whole bus without decoding:
#   A0..A3 = SPI1 (CLK, CSN0, MOSI, MISO)
#   A4..A7 = SPI2 (CLK, CSN0, MOSI, MISO)
#   B0..B3 = UART1_M1 (TX, RX, CTS, RTS)
#   B4..B5 = UART9_M0 (TX, RX)
#   B6..B7 = PWM13, PWM12
#
# Every ball is GPIO3_C/D or GPIO4_A/B. `sheet_01_soc.py` sources VCCIO1/5/6
# from VCC_3V3 and only VCCIO3/4 (GPIO1) from VCC_1V8, so none of these can be
# a 1.8 V pin. The ball->VCCIO split inside that set is NOT published by
# Rockchip as a table; it is inferred from the TRM's per-pin spellings and is
# called out as inferred on the page.
# ---------------------------------------------------------------------------
EXPANSION = {
    "EXP_GPIO_A0": ("Y2",  "GPIO3_D6", "SPI1_CLK_M0, I2S2_MCLK_M1, RGMII_TXCLK_M0"),
    "EXP_GPIO_A1": ("W2",  "GPIO3_D7", "SPI1_CSN0_M0, UART8_CTSN_M1, RGMII_RXD2_M0"),
    "EXP_GPIO_A2": ("AA1", "GPIO4_A2", "SPI1_MOSI_M0, UART6_CTSN_M1, RGMII_TXD0_M0"),
    "EXP_GPIO_A3": ("AA2", "GPIO4_A3", "SPI1_MISO_M0, UART6_RTSN_M1, RGMII_TXD1_M0"),
    "EXP_GPIO_A4": ("N3",  "GPIO4_B6", "SPI2_CLK_M0, UART3_CTSN_M0, I2S1_SDO3_M0"),
    "EXP_GPIO_A5": ("M3",  "GPIO4_B5", "SPI2_CSN0_M0, I2C1_SDA_M1, UART9_RTSN_M0"),
    "EXP_GPIO_A6": ("T3",  "GPIO3_D3", "SPI2_MOSI_M0, I2C2_SDA_M1, UART7_RTSN_M0"),
    "EXP_GPIO_A7": ("R2",  "GPIO3_D2", "SPI2_MISO_M0, I2C2_SCL_M1, UART7_CTSN_M0"),
    "EXP_GPIO_B0": ("W3",  "GPIO4_A5", "UART1_TX_M1, I2C3_SCL_M1, PDM_SDI2_M1"),
    "EXP_GPIO_B1": ("W1",  "GPIO4_A6", "UART1_RX_M1, I2C3_SDA_M1, PDM_SDI3_M1"),
    "EXP_GPIO_B2": ("V3",  "GPIO4_B0", "UART1_CTSN_M1, UART6_RX_M1, PDM_SDI1_M1"),
    "EXP_GPIO_B3": ("V2",  "GPIO4_A7", "UART1_RTSN_M1, UART6_TX_M1, PDM_SDI0_M1"),
    "EXP_GPIO_B4": ("AC1", "GPIO4_B2", "UART9_TX_M0, RGMII_MDC_M0"),
    "EXP_GPIO_B5": ("AC2", "GPIO4_B3", "UART9_RX_M0, RGMII_MDIO_M0"),
    "EXP_GPIO_B6": ("AA3", "GPIO4_A4", "PWM13_M0, RGMII_TXEN_M0"),
    "EXP_GPIO_B7": ("U2",  "GPIO4_A1", "PWM12_M0, I2S2_LRCK_M1, RGMII_RXCLK_M0"),
}

# Unit 12 is 28 balls: 16 above + N2 (DSI_PWM) + these 11 no-connected ones.
# Listed exactly so a ball cannot fall off both the netmap and the nc list --
# that is the silent defect the assembled check exists for.
UNUSED = ("U1", "N1", "P2", "R1", "AB3", "AB2", "T2", "Y3", "M2", "P3", "R3")

NOTE = 1.016          # the page's note size, matching sheets 01-13
ROW = 6.35            # pin pitch on the 28-ball unit


def build(sch):
    S = Sheet(sch, PROJECT)

    # -------------------------------------------------------- SoC unit 12
    S.section("RK3562 VO_LCDC parallel RGB bus  -  16 of 28 balls become EXP_GPIO",
              40.0, 52.0, w=230.0)
    soc = Part(S, SOC, "U1", "RK3562", 140.0, 118.0, unit=12,
               footprint=SOC_FP,
               description="RK3562 parallel LCD bus, repurposed as the GPIO "
                           "expansion")
    # These 17 nets are all cross-sheet, so they must be GLOBAL labels.
    soc.global_nets.update(set(EXPANSION) | {"DSI_PWM"})
    netmap = {ball: net for net, (ball, _gpio, _alt) in EXPANSION.items()}
    netmap["N2"] = "DSI_PWM"
    soc.wire(netmap, nc=UNUSED)

    S.text("The display is MIPI DSI (sheet 09) and shares no balls with this bus, so the "
           "bus itself has no", 42.0, 146.0, size=NOTE, italic=True)
    S.text("display to drive. 16 of its balls are ordinary 3.3 V GPIO with useful "
           "alternate functions, so they", 42.0, 149.5, size=NOTE, italic=True)
    S.text("become the daughterboard's EXP_GPIO_A0..A7 / B0..B7 and leave on the 40-pin "
           "FPC J1201 (sheet 08).", 42.0, 153.0, size=NOTE, italic=True)
    S.text("The header is on the DAUGHTER, not here: 'only gpio and pcie for daughter'. "
           "Each EXP net is bound to", 42.0, 158.5, size=NOTE, italic=True)
    S.text("exactly one ball below, so the ribbon has no ambiguity to resolve.",
           42.0, 162.0, size=NOTE, italic=True)
    S.text("SPECIAL CASE - N2 (VO_LCDC_D4 / PWM14_M0) carries DSI_PWM, the panel "
           "backlight dim input.", 42.0, 168.0, size=NOTE, bold=True)
    S.text("Every PWM in unit 11 is already assigned (HaLow SPI, status LED, panel "
           "reset/TE, two I2C buses).", 42.0, 171.5, size=NOTE, italic=True)
    S.text("The other 11 balls are no-connect on purpose: a ball left unlabelled and "
           "unmarked is the defect", 42.0, 176.5, size=NOTE, italic=True)
    S.text("the assembled-netlist check reports.", 42.0, 180.0, size=NOTE,
           italic=True)

    # ------------------------------------------------------ debug UART header
    S.section("Debug UART header J1301  -  PZ127-1-04-Z, 1x4 1.27 mm THT, 3V3",
              40.0, 196.0, w=230.0)
    j1301 = Part(S, HDR, "J1301", "DBG_UART", 90.0, 230.0, footprint=HDR_FP,
                 description="1x4 1.27mm THT debug UART header")
    j1301.global_nets.update({"UART0_TX_M0", "UART0_RX_M0"})
    j1301.wire({"1": "VCC_3V3", "2": "UART0_TX_M0", "3": "UART0_RX_M0",
                "4": "GND"})
    S.text("pin 1 VCC_3V3", 112.0, 224.0, size=NOTE)
    S.text("pin 2 UART0_TX_M0  <- SoC AE20 / GPIO0_D1", 112.0, 227.5,
           size=NOTE)
    S.text("pin 3 UART0_RX_M0  -> SoC AF20 / GPIO0_D0", 112.0, 231.0,
           size=NOTE)
    S.text("pin 4 GND", 112.0, 234.5, size=NOTE)
    S.text("UART0_M0 is the boot console at 1.5 Mbaud and, before Linux enumerates "
           "USB, the only way in.", 42.0, 244.0, size=NOTE, italic=True)
    S.text("It is 3.3 V, not 1.8 V: GPIO0 rides PMUIO0, which sheet 01 ties to "
           "VCC3V3_PMU (nets.py:111),", 42.0, 247.5, size=NOTE, italic=True)
    S.text("and VCCIO1/5/6 to VCC_3V3. So pin 1 carries VCC_3V3 and an ordinary 3.3 V "
           "USB-UART adapter", 42.0, 251.0, size=NOTE, italic=True)
    S.text("(CP2102, CH340, FT232) plugs straight in - no level shifter, no 1.8 V "
           "adapter needed.", 42.0, 254.5, size=NOTE, italic=True)
    S.text("Through-hole 1.27 mm on purpose: the four pads still work as a pogo target "
           "and a wire can be", 42.0, 260.0, size=NOTE, italic=True)
    S.text("soldered to the same holes if the header is left off. Vendor CAD calls the "
           "part HDR-TH_4P-P1.27-V-M;", 42.0, 263.5, size=NOTE, italic=True)
    S.text("the LCSC listing spells it ...-M-LI-1X4P and has no matching file in this "
           "library.", 42.0, 267.0, size=NOTE, italic=True)
    S.text("TP103 below is the ground probe pad, kept because a UART ground clip needs "
           "somewhere to land.", 42.0, 272.5, size=NOTE, italic=True)
    tp_gnd = Part(S, "Connector:TestPoint", "TP103", "GND", 60.0, 281.0,
                  footprint=TP_FP, description="Ground reference pad")
    tp_gnd.wire({"1": "GND"})
    S.text("TP101/TP102 (the old TX/RX pads) are gone - the header replaces them and "
           "no net depended on either.", 78.0, 282.0, size=NOTE, italic=True)

    # --------------------------------------------------- recovery / maskrom
    S.section("Recovery / MaskROM button SW1301  -  this one pulls the strap HIGH",
              40.0, 292.0, w=230.0)
    S.text("The RK3562 has no MaskROM pin. Recovery is the SARADC0_IN1 boot strap "
           "(ball F26, net RECOVERY_N,", 42.0, 306.0, size=NOTE, italic=True)
    S.text("sheet 01): R116 10k to GND is the NORMAL eMMC-boot default, and the boot "
           "ROM samples the pin", 42.0, 309.5, size=NOTE, italic=True)
    S.text("HIGH at power-up to come up in USB download mode. So the button pulls UP, "
           "not down.", 42.0, 313.0, size=NOTE, italic=True)
    # Symbols live in the right half of the section so the explanation column
    # (x=42..115) cannot run into them; the two halves are joined by the
    # RECOVERY_PU / RECOVERY_N net names, not by drawn wires.
    r1301 = Res(S, "R", "R1301", "1k", 170.0, 345.0)
    r1301.both("VCC_1V8", "RECOVERY_PU")
    sw = Part(S, SW, "SW1301", "RECOVERY", 215.0, 368.0, footprint=SW_FP,
              description="tact switch, maskrom recovery / USB download")
    sw.global_nets.update({"RECOVERY_N"})
    sw.wire({"1": "RECOVERY_N", "2": "RECOVERY_PU",
             "3": "RECOVERY_PU", "4": "RECOVERY_N"})
    S.text("SW1301 = TS-1187A-B-A-B (C318884), the same part as the power button. Both "
           "contacts are wired in", 42.0, 324.0, size=NOTE, italic=True)
    S.text("parallel (1+4 = RECOVERY_N, 2+3 = RECOVERY_PU) so either one closing "
           "releases the strap.", 42.0, 327.5, size=NOTE, italic=True)
    S.text("R1301 1k is there for the runtime case, not for the rail: with only R116 the "
           "pin would sink", 42.0, 333.0, size=NOTE, italic=True)
    S.text("1V8/10k = 0.18 mA, which the rail does not care about. It matters if the SoC "
           "drives this pad", 42.0, 336.5, size=NOTE, italic=True)
    S.text("LOW at runtime (it is also a SARADC input): a bare switch would then put the "
           "1V8 rail straight onto", 42.0, 340.0, size=NOTE, italic=True)
    S.text("a driven-low pad. 1k caps that at 1.8 mA. Divider check: 1k + 10k leaves "
           "1.64 V at the pin,", 42.0, 343.5, size=NOTE, italic=True)
    S.text("still above the 1.8 V-domain VIH (~1.26 V), so the strap reads HIGH.",
           42.0, 347.0, size=NOTE, italic=True)
    S.text("VCC_1V8 and not VCC_3V3: F26 is SARADC0_IN1, and the die has a dedicated "
           "SARADC0_AVDD_1V8", 42.0, 372.0, size=NOTE, italic=True)
    S.text("ball (1E14), so the analog pad is a 1.8 V pin - 3.3 V would over-drive it "
           "even though the", 42.0, 375.5, size=NOTE, italic=True)
    S.text("digital level would look the same.", 42.0, 379.0, size=NOTE, italic=True)
    S.text("PROCEDURE: hold SW1301, apply power, release. The boot ROM enumerates the "
           "USB OTG port (sheet 08)", 42.0, 383.0, size=NOTE, bold=True)
    S.text("as the rockusb / MaskROM device. Releasing before power-up returns to "
           "normal eMMC boot.", 42.0, 386.5, size=NOTE, bold=True)
    S.text("[CONSUMERS] RECOVERY_N is global on sheet 01 too, so this button and R116 "
           "are one net; netlist", 42.0, 390.0, size=NOTE, italic=True)
    S.text("shows R116.1 + SW1301.1/4 + U1.F26 = 4 nodes across sheets 01 and 12.",
           42.0, 393.5, size=NOTE, italic=True)

    # -------------------------------------------------- expansion pin table
    S.section("GPIO expansion pinout  -  every EXP net is one real SoC ball",
              310.0, 52.0, w=250.0)
    S.text("Net", 312.0, 66.0, size=NOTE, bold=True)
    S.text("Ball", 352.0, 66.0, size=NOTE, bold=True)
    S.text("GPIO", 372.0, 66.0, size=NOTE, bold=True)
    S.text("Also on this ball (choose one function per ball at a time)",
           410.0, 66.0, size=NOTE, bold=True)
    for i, (net, (ball, gpio, alts)) in enumerate(EXPANSION.items()):
        y = 74.0 + i * ROW
        S.text(net, 312.0, y, size=NOTE)
        S.text(ball, 352.0, y, size=NOTE)
        S.text(gpio, 372.0, y, size=NOTE)
        S.text(alts, 410.0, y, size=NOTE)
    S.text("Two complete SPI buses, one complete 4-wire UART, one 2-wire UART and two "
           "PWMs, simultaneously -", 312.0, 182.0, size=NOTE, italic=True)
    S.text("nothing in the list is shared between two nets.", 312.0, 185.5,
           size=NOTE, italic=True)
    S.text("There is no spare I2C pair: I2C2_M1 sits on A6/A7 and I2C3_M1 on B0/B1, so "
           "an I2C daughter", 312.0, 191.0, size=NOTE, italic=True)
    S.text("trades away SPI2 or UART1. A second SPI2 chip select is available on unused "
           "ball M2, and a", 312.0, 194.5, size=NOTE, italic=True)
    S.text("second SPI1 select on Y3, if a rework ever needs them.",
           312.0, 198.0, size=NOTE, italic=True)
    S.text("ALL SIXTEEN ARE 3.3 V: sheet 01 sources VCCIO1/VCCIO5/VCCIO6 from "
           "VCC_3V3, and every ball", 312.0, 204.0, size=NOTE, italic=True)
    S.text("above is GPIO3_C/D or GPIO4_A/B. Which VCCIO n a given ball belongs to is "
           "NOT published by", 312.0, 207.5, size=NOTE, italic=True)
    S.text("Rockchip as a table - the split used here is [INFERRED from TRM per-pin "
           "spellings], recorded on", 312.0, 211.0, size=NOTE, italic=True)
    S.text("sheet 01 (VCCIO6 = GPIO3_C5..D6 plus GPIO4_A1/B6). Confirm with "
           "poc_vccio<n>_vd at bring-up.", 312.0, 214.5, size=NOTE, italic=True)
    S.text("The '_d' suffix in the RK3562 ball map (GPIO4_B4_d and friends) means that "
           "ball has an INTERNAL", 312.0, 220.0, size=NOTE, italic=True)
    S.text("PULL-DOWN at reset. A daughterboard that needs a defined HIGH before its "
           "driver runs must add its", 312.0, 224.0, size=NOTE, italic=True)
    S.text("own pull-up; do not rely on the SoC.", 312.0, 227.5, size=NOTE,
           italic=True)

    # ------------------------------------------------------- panel backlight
    S.section("Panel backlight PWM  (net DSI_PWM, consumed on sheet 09)",
              310.0, 238.0, w=250.0)
    S.text("PWM14_M0 (ball N2) -> DSI_PWM -> J901 pin 26. 0-3V3 logic, so a simple RC "
           "filter gives an", 312.0, 256.0, size=NOTE, italic=True)
    S.text("analog dim level if the panel does not accept a PWM directly; the filter is "
           "left off the board", 312.0, 259.5, size=NOTE, italic=True)
    S.text("because the panel's own boost decides which it wants.",
           312.0, 263.0, size=NOTE, italic=True)

    # --------------------------------------------- power button / reserved
    S.section("Power button and reserved nets", 310.0, 274.0, w=250.0)
    S.text("The power button is NOT on this page: SW401 on sheet 04 is a "
           "TS-1187A-B-A-B on PMIC_PWRON,", 312.0, 292.0, size=NOTE, italic=True)
    S.text("reachable through a side hole in the shell. It is not duplicated here.",
           312.0, 295.5, size=NOTE, italic=True)
    S.text("Holding PWRON low starts the RK809 power-on sequence; the PMIC has no "
           "separate reset pin, so a", 312.0, 299.0, size=NOTE, italic=True)
    S.text("long hold is the reset path. That is a POWER CYCLE, not maskrom - use "
           "SW1301 for recovery.", 312.0, 302.5, size=NOTE, italic=True)
    S.text("Reserved for the first silicon: PWR_CTRL0/PWR_CTRL1 (AF23/AF22), "
           "TSADC_SHUT (1R13),", 312.0, 310.0, size=NOTE, italic=True)
    S.text("SARADC0_BOOT (D26) and the SARADC1 channel pads are no-connected on sheet 01 "
           "on purpose:", 312.0, 313.5, size=NOTE, italic=True)
    S.text("they are die-level thermal/ADC inputs whose dividers depend on the final "
           "enclosure.", 312.0, 317.0, size=NOTE, italic=True)
    S.text("VTT_EN (U203 pin 7) is driven by R203/R204 straps on sheet 02 because the",
           312.0, 322.5, size=NOTE, italic=True)
    S.text("TPS51200 termination bank is populated as shipped.",
           312.0, 326.0, size=NOTE, italic=True)

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "GPIO - expansion header nets, debug UART header, "
                             "recovery button",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "16 EXP_GPIO nets + DSI_PWM on unit 12; debug "
                                "UART J1301; maskrom SW1301",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("12_gpio")
    out = os.path.join(ROOT, "kicad", PROJECT, SHEET)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())