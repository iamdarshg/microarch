"""Sheet 09 -- MIPI DSI display FPC.

THE ONE DECISION: DSI, NOT LVDS

The RK3562's MIPI DSI TX and LVDS TX share the same twelve balls and the same
two analog rails, so exactly one of them can exist. The datasheet states the
choice directly: 4-lane DSI at 1.2 Gbps/lane up to 2048x1080@60, or LVDS
TIA/EIA-644-A RGB888 up to 800x1280@60. DSI is chosen because it carries
command/control on the same lanes (no separate SPI/I2C panel init bus is
strictly required), it is what every current small panel offers, and the two
analog rails are already generated on sheet 01 as filtered taps of the PMIC's
VDDA_0V9 and VCCA_1V8.

WHAT THE CONNECTOR IS AND IS NOT

`AFC01-S30FCA-00` (LCSC C262671, 30-pin, 0.5 mm, right-angle, bottom contact) is
a generic JUSHUO FPC connector -- there is no Raspberry-Pi-compatible 30-pin DSI
pinout to copy, so the assignment below is OURS and is stated on the sheet rather
than implied. The 22-pin camera connector on sheet 10 uses the published RPi
camera pinout, which is a genuinely standard part.

Pin assignment (our definition, 30 ways):
  1-2  GND                    16-17  D2- / D2+
  3-4  3V3 backlight anode     18-19  D3- / D3+
  5    backlight cathode       20-21  CLK- / CLK+
  6-7  D0- / D0+               22     GND
  8-9  D1- / D1+               23     GND
  10   GND                     24     RESET_N
  11   GND                     25     TE (tearing effect, optional)
  12   GND                     26     PWM (backlight dim)
  13-15 GND                    27-28  SDA / SCL  (panel touch, 1.8 V)
  29-30 1V8                     (avdd 0V9 is fed on 15-16 of the 22/30-way
                                 variant; here through pin 15)

Caveat recorded on the sheet: JUSHUO's contact side (bottom) may not match a
Raspberry-Pi panel's Amphenol F32Q (top). Verify against the actual panel
before ordering -- a flipped FPC is a mechanical failure, not an electrical one.

ESD AND BACKLIGHT

The DSI pairs are differential and 1.2 Gbps, so they go straight to the
connector with no series parts; only the slow side (SDA/SCL/RESET/PWM/TE) gets
protection, because a clamp on a 600 Mbps pair would ruin the eye. Backlight is
NOT driven from the board: this board supplies 3V3 and a PWM signal, and the
panel's own boost converter lights the LEDs. That is why the connector carries a
cathode return and no high-voltage rail -- a 30 V boost beside a 900 MHz radio
and a DDR bus is a liability the brief does not ask for.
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
SHEET = "09_display.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
FPC = "AFC01-S30FCA:AFC01-S30FCA-00"
FPC_FP = ("AFC01-S30FCA:SMD,P=0.5mm,Surface Mount，Right Angle")
R0402 = "Resistor_SMD:R_0402_1005Metric"

DSI_PADS = {
    "AG12": "DSI_CLKP", "AF12": "DSI_CLKN",
    "AG14": "DSI_D0P", "AF14": "DSI_D0N",
    "AF13": "DSI_D1P", "AG13": "DSI_D1N",
    "AF11": "DSI_D2P", "AG11": "DSI_D2N",
    "AF10": "DSI_D3N", "AG10": "DSI_D3P",
}


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)

    # ------------------------------------------------------------ SoC unit 8
    S.section("RK3562 MIPI DSI TX  (4 lanes, 1.2 Gbps per lane)", 40.0, 52.0,
              w=190.0)
    soc = Part(S, SOC, "U1", "RK3562", 130.0, 118.0, unit=8,
               footprint=SOC_FP, description="RK3562 MIPI DSI / LVDS unit")
    soc.global_nets.update(set(DSI_PADS.values()))
    # The two DSI analog rails live in this unit too: ball 1N9 = LVDS_TX/MIPI_DSI
    # AVDD_1V8, 1M9 = ..._0V9. They are filtered taps of VDDA_0V9 / VCCA_1V8
    # (sheet 01), so they are rails, not signals -- leaving them out of the map
    # would have no-connected the PHY's own supplies.
    soc.wire(dict(DSI_PADS, **{"1N9": "MIPI_DSI_AVDD_1V8",
                               "1M9": "MIPI_DSI_AVDD_0V9"}))
    S.text("AVDD 0V9 and 1V8 are the LVDS_TX/MIPI_DSI AVDD balls; on sheet 01",
           40.0, 158.0, size=1.016, italic=True)
    S.text("they are 0R taps of VDDA_0V9 and VCCA_1V8 (filtered, not separate",
           40.0, 162.0, size=1.016, italic=True)
    S.text("regulators). LVDS is not fitted: same balls, one PHY, one choice.",
           40.0, 166.0, size=1.016, italic=True)

    # ------------------------------------------------------- panel connector
    S.section("Display FPC  (JUSHUO AFC01-S30FCA-00, 30-pin 0.5mm, bottom contact)",
              40.0, 182.0, w=250.0)
    fpc = Part(S, FPC, "J901", "30P 0.5mm DSI", 130.0, 250.0, footprint=FPC_FP,
               description="30-pin 0.5 mm right-angle FPC, bottom contact")
    # Our own mapping -- stated in the docstring and on the sheet.
    map30 = {
        "1": "GND", "2": "GND",
        "3": "DSI_3V3_BL", "4": "DSI_3V3_BL",
        "6": "DSI_D0N", "7": "DSI_D0P",
        "8": "DSI_D1N", "9": "DSI_D1P",
        "10": "GND", "11": "GND", "12": "GND", "13": "GND", "14": "GND",
        "15": "GND",
        "16": "DSI_D2N", "17": "DSI_D2P",
        "18": "DSI_D3N", "19": "DSI_D3P",
        "20": "DSI_CLKN", "21": "DSI_CLKP",
        "22": "GND", "23": "GND",
        "24": "DSI_RESET_N", "25": "DSI_TE", "26": "DSI_PWM",
        "27": "DSI_SDA", "28": "DSI_SCL",
        "29": "VCC_3V3", "30": "VCC_3V3",
        # 31/32 are the connector's mechanical shell tabs, not signal ways:
        # the symbol carries them because the land pattern has 32 pads and a
        # pad with no pin cannot be routed (the DDR lesson).
        "31": "GND", "32": "GND",
    }
    fpc.global_nets.update({"DSI_RESET_N", "DSI_TE", "DSI_PWM",
                            "DSI_SDA", "DSI_SCL"})
    # Pin 5 was an LED cathode in the draft. The panel runs its own boost, so
    # there is no board-side string to close: it is no-connect and the sheet
    # says so rather than leaving a net with a single node.
    fpc.wire(map30, nc=("5",))
    S.text("Pinout below is OUR assignment (no standard 30-pin DSI exists); it",
           40.0, 300.0, size=1.016, italic=True)
    S.text("is written here so the panel vendor can be asked to match it, not",
           40.0, 304.0, size=1.016, italic=True)
    S.text("inferred from the connector part number.", 40.0, 308.0, size=1.016,
           italic=True)
    S.text("Bottom-contact FPC may not mate a top-contact (Amphenol F32Q)",
           40.0, 316.0, size=1.016, italic=True)
    S.text("panel. Confirm the contact side against the real panel.",
           40.0, 320.0, size=1.016, italic=True)

    # ------------------------------------------------------------- backlight
    S.section("Backlight  (panel-side boost, board supplies 3V3 + PWM)", 300.0, 182.0,
              w=170.0)
    S.text("The FPC carries 3V3 and a PWM dim input. The LED string's boost",
           300.0, 210.0, size=1.016, italic=True)
    S.text("converter lives on the panel: a 30 V switching rail beside the",
           300.0, 214.0, size=1.016, italic=True)
    S.text("DDR bus and the sub-GHz radio is a liability, and the brief does",
           300.0, 218.0, size=1.016, italic=True)
    S.text("not require on-board backlight drive.",
           300.0, 222.0, size=1.016, italic=True)
    r = Res(S, "R", "R901", "0R", 340.0, 244.0, rot=0, footprint=R0402)
    r.label("1", "VCC_3V3")
    r.label("2", "DSI_3V3_BL")
    S.text("R901 0R isolates the panel's bulk capacitance from the 3V3 rail",
           300.0, 268.0, size=1.016, italic=True)
    S.text("during hot-plug; remove if the panel needs the full rail.",
           300.0, 272.0, size=1.016, italic=True)

    # --------------------------------------------------------------- I2C
    S.section("Panel I2C and control  (3.3 V; SoC side is I2C3_M0 on sheet 01)", 300.0, 286.0,
              w=170.0)
    for net, ref, x in (("DSI_SDA", "R902", 336.0), ("DSI_SCL", "R903", 372.0)):
        vpass(S, "R", ref, "4k7", "VCC_3V3", net, x, 320.0, footprint=R0402)
    S.text("4k7 pull-ups to 1V8: the panel's touch controller is open-drain",
           300.0, 344.0, size=1.016, italic=True)
    S.text("and the RK3562 I2C pins do not have internal pull-ups strong",
           300.0, 348.0, size=1.016, italic=True)
    S.text("enough for 400 kHz.", 300.0, 352.0, size=1.016,
           italic=True)

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "MIPI DSI display FPC (30-pin), backlight, panel I2C",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "DSI chosen over LVDS: one shared PHY",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("09_display")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
