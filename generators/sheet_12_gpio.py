"""Sheet 12 -- GPIO, debug access, test points and the unused video bus.

Three jobs on one page, and each one exists because leaving it out leaves a
symbol unit unplaced:

1. SYMBOL UNIT 12 (28 balls) IS THE PARALLEL RGB / LCD BUS. The display is MIPI
   DSI (sheet 09), so this unit has no function -- but a unit that is never
   placed leaves 28 unconnected balls, and that is what the assembled-netlist
   check caught. So it is placed here with almost every pin no-connected.

2. ONE BALL OF UNIT 12 IS REUSED. `DSI_PWM` on sheet 09 (the panel's backlight
   dim input) needs a PWM source and every PWM ball in unit 11 is already spoken
   for: `AE16/AG17/AE18/AG19/AF17/1R11/AF19/AE19` carry the HaLow SPI and its
   sidebands, `AG21` is the status LED, `AF16/AE15` are the panel reset and TE,
   `1M1/1L1/E1/D3` are the two I2C buses. `N2` is `VO_LCDC_D4/PWM14_M0`, i.e. a
   PWM on a ball whose primary function this design does not use. That is the
   cheapest PWM available: no extra part, no extra net, and the pin is on this
   page where the reader can see the substitution.

3. DEBUG AND TEST PADS. `UART0_M0` is the maskrom console; without pads it exists
   only as a label on sheet 01. `TP101/TP102` give it a physical place to clip a
   probe, and the recovery strap, the reset line and the PMIC's PWRON button are
   already on sheets 01/04, so this page only adds the ones that were missing.

WHY TEST PADS AND NOT A HEADER

A 0.1-inch header on a 42x42 mm board costs more area than four 1 mm pads and
invites a cable that can rip a BGA pad off. The pads are for a pogo fixture or a
hand-held probe during bring-up.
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

# Unit 12: the 28-ball parallel RGB bus. Only N2 is used (as PWM14_M0); every
# other ball is no-connected, and that is deliberate rather than forgotten.
VIDEO_NC = (
    "U1", "AA3", "W3", "AC1", "N1", "P3", "P2", "R3", "W1", "V2", "R1",
    "R2", "T3", "AB3", "AB2", "Y2", "V3", "T2", "AC2", "W2", "Y3", "U2",
    "AA1", "AA2", "N3", "M2", "M3",
)


def build(sch):
    S = Sheet(sch, PROJECT)

    # ----------------------------------------------------------- SoC unit 12
    S.section("RK3562 VO_LCDC parallel RGB bus  (unused - display is DSI)",
              40.0, 52.0, w=200.0)
    soc = Part(S, SOC, "U1", "RK3562", 130.0, 118.0, unit=12,
               footprint=SOC_FP, description="RK3562 parallel LCD / video unit")
    soc.global_nets.update({"DSI_PWM"})
    soc.wire({"N2": "DSI_PWM"}, nc=VIDEO_NC)
    S.text("27 of 28 balls are no-connect. The display is MIPI DSI (sheet 09), "
           "and DSI shares no", 40.0, 164.0, size=1.016, italic=True)
    S.text("balls with the parallel bus, so this unit has no second consumer. It "
           "is still placed", 40.0, 168.0, size=1.016, italic=True)
    S.text("because an unplaced unit leaves its balls unconnected without "
           "anything failing.", 40.0, 172.0, size=1.016, italic=True)
    S.text("SPECIAL CASE -- N2 (VO_LCDC_D4/PWM14_M0) is used as the panel "
           "backlight PWM.", 40.0, 182.0, size=1.016, bold=True)
    S.text("Every PWM in unit 11 is already assigned (HaLow SPI, status LED, "
           "panel reset/TE, two I2C", 40.0, 186.0, size=1.016, italic=True)
    S.text("buses), and PWM14 is an alternate function of a ball this design "
           "otherwise ignores.", 40.0, 190.0, size=1.016, italic=True)

    # ------------------------------------------------------------ debug UART
    S.section("Debug console  UART0_M0  (1.5 Mbaud, 1V8 logic)", 40.0, 204.0,
              w=240.0)
    tp_tx = Part(S, "Connector:TestPoint", "TP101", "TX", 120.0, 240.0,
                 footprint=TP_FP, description="UART0 TX test pad")
    tp_tx.global_nets.update({"UART0_TX_M0"})
    tp_tx.wire({"1": "UART0_TX_M0"})
    tp_rx = Part(S, "Connector:TestPoint", "TP102", "RX", 150.0, 240.0,
                 footprint=TP_FP, description="UART0 RX test pad")
    tp_rx.global_nets.update({"UART0_RX_M0"})
    tp_rx.wire({"1": "UART0_RX_M0"})
    tp_gnd = Part(S, "Connector:TestPoint", "TP103", "GND", 180.0, 240.0,
                  footprint=TP_FP, description="Ground reference pad")
    tp_gnd.wire({"1": "GND"})

    S.text("UART0_M0 is on balls AE20/AF20. The RK3562 datasheet has no separate "
           "maskrom pin:", 40.0, 262.0, size=1.016, italic=True)
    S.text("recovery is forced by grounding SARADC0_IN1 (RECOVERY_N, sheet 01) "
           "before power-up,", 40.0, 266.0, size=1.016, italic=True)
    S.text("after which the boot ROM enumerates the USB OTG port. TP103 is the "
           "probe ground so a", 40.0, 270.0, size=1.016, italic=True)
    S.text("clip lead has somewhere to go that is not a capacitor can.", 40.0,
           274.0, size=1.016, italic=True)

    # ------------------------------------------------------- panel backlight
    S.section("Panel backlight PWM  (net DSI_PWM, consumed on sheet 09)",
              300.0, 204.0, w=180.0)
    S.text("PWM14_M0 (ball N2) -> DSI_PWM -> J901 pin 26. 0-3V3 logic, so a "
           "simple RC filter", 300.0, 232.0, size=1.016, italic=True)
    S.text("gives an analog dim level if the panel does not accept a PWM "
           "directly; the filter", 300.0, 236.0, size=1.016, italic=True)
    S.text("is left off the board because the panel's own boost decides which "
           "it wants.", 300.0, 240.0, size=1.016, italic=True)

    # ------------------------------------------------------- reserved header
    S.section("Bring-up notes and reserved nets", 300.0, 256.0, w=180.0)
    S.text("Reserved for the first silicon: PWR_CTRL0/PWR_CTRL1 (AF23/AF22),",
           300.0, 284.0, size=1.016, italic=True)
    S.text("TSADC_SHUT (1R13), SARADC0_BOOT (D26) and the SARADC1 channel", 300.0,
           288.0, size=1.016, italic=True)
    S.text("pads are no-connected on sheet 01 on purpose: they are die-level",
           300.0, 292.0, size=1.016, italic=True)
    S.text("thermal/ADC inputs whose dividers depend on the final enclosure.",
           300.0, 296.0, size=1.016, italic=True)
    S.text("VTT_EN (U203 pin 7) is tied to VCC_3V3 only if the DNP termination",
           300.0, 308.0, size=1.016, italic=True)
    S.text("bank is fitted; as shipped the TPS51200 is populated and enabled by",
           300.0, 312.0, size=1.016, italic=True)
    S.text("R203/R204 straps on sheet 02, so VTT_EN is driven there.", 300.0,
           316.0, size=1.016, italic=True)

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "GPIO - debug UART pads, backlight PWM, unused video",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "Unit 12 placed so no ball is left unconnected",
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
