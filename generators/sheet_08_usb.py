"""Sheet 08 -- USB and the multi-PHY decision.

WHAT THIS SHEET DECIDES

The RK3562 has three USB things and only some of them can exist at once:

* `USB30_OTG0` -- one OTG port whose 2.0 lines are shared with the USB3 SS pairs
  *and* whose SS pairs are shared with PCIe2.1. One Multi-PHY, so **USB3.0 and
  PCIe are mutually exclusive**; the datasheet says so directly ("support one of
  the following interfaces: USB3.0 Host, PCIe2.1").
* `USB20_HOST1` -- a plain USB 2.0 host, independent of the Multi-PHY.

This board chooses **USB 2.0 only, no PCIe**. Reasons, in order of weight:
the product has no NVMe or 2.5G Ethernet (the brief excludes Ethernet and does
not ask for storage expansion), a USB3 host would need a 5 Gbps-capable
receptacle and a 5 V rail that a 1S battery has to boost, and the brief's only
required USB is "one USB-C for charging and recovery/data". So the four SS
pairs, the PCIe refclk and CLKREQN are no-connect, and the port runs at 480 Mbps
-- which is also exactly what maskrom download needs.

THE USB-C PATH LIVES ON SHEET 04

`J401` (USB-C), `U401` (HUSB238 PD sink) and `U405` (TS3USB221 D+/D- mux) are on
sheet 04 because they are part of the power tree: the charger has to own D+/D-
long enough to run BC1.2 detection. Sheet 04 ends with `SOC_USB_DP` / `SOC_USB_DN`
as global labels. **This sheet is where those two nets land on the SoC** -- that
is the whole connection between the two pages.

VBUSDET AND ID

`USB30_OTG0_VBUSDET` (1P14) tells the PHY a cable is present. It is a divider,
not a direct connection: VBUS is 5 V and the pin is a 3.3 V-domain input.
`100k/150k` gives 3.0 V at 5 V and 3.6 V at 6 V -- still inside the pin's range
with margin, and the divider draws 20 uA. **The exact ratio is not published**
(the datasheet gives the ball and nothing else; the vendor EVB uses a different
SoC generation), so the values are marked as inferred on the sheet rather than
presented as vendor guidance.

`USB30_OTG0_ID` (1P15) selects A-device (host) from B-device (peripheral). This
product is a peripheral at the USB-C connector, so ID is tied to GND through
0 R -- the A/B decision is fixed in hardware, not left to a floating pin. The
OTG role is therefore fixed device-only at USB-C, which is what a recovery
port should be: it can never accidentally source 5 V onto the charger's own VBUS.

THE SECOND HOST PORT

`USB20_HOST1` reaches a 4-pad footprint (D+, D-, GND, VBUS_5V) rather than a
Type-A receptacle. Two reasons: the brief asks for low-profile pads over
full-size headers, and a Type-A socket implies the board can power a downstream
device, which it cannot -- there is no 5 V boost and VBUS_5V is only live while
USB-C is plugged in. A pad row states that honestly and costs nothing.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from ic_sheet import Part, Res, divider                # noqa: E402
from sch_idioms import Sheet, snap                     # noqa: E402

PROJECT = "small-board"
SHEET = "08_usb.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
ESD = "usblc6:USBLC6-2SC6"
ESD_FP = "usblc6:SOT-23-6_L2.9-W1.6-H1.5-LS2.8-P0.95"
R0402 = "Resistor_SMD:R_0402_1005Metric"
TP_FP = "TestPoint:TestPoint_Pad_1.0x1.0mm"


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)

    # ------------------------------------------------------------ SoC unit 7
    S.section("RK3562 USB / PCIe  (USB 2.0 only - no PCIe on this board)",
              40.0, 52.0, w=180.0)
    soc = Part(S, SOC, "U1", "RK3562", 130.0, 132.0, unit=7,
               footprint=SOC_FP, description="RK3562 USB/PCIe unit")
    NAMES = {
        "1P14": "USB_VBUSDET", "1P15": "USB_OTG_ID",
        "AF27": "SOC_USB_DP", "AF26": "SOC_USB_DN",
        "AE27": "USB_HOST_DP", "AE26": "USB_HOST_DN",
    }
    GLOBAL = {"SOC_USB_DP", "SOC_USB_DN", "USB_HOST_DP", "USB_HOST_DN"}
    soc.global_nets.update(GLOBAL)
    NC = ("AB27", "AB26", "AD27", "AD26",            # SS RX/TX: USB3 not fitted
          "AC27", "AC26", "AG24")                    # PCIe refclk / clkreq
    soc.wire(dict(NAMES), nc=NC)
    S.text("USB3 SS pairs and PCIe refclk are no-connect: one Multi-PHY, and",
           40.0, 176.0, size=1.016, italic=True)
    S.text("this board takes the USB 2.0 side of the choice (see header).",
           40.0, 180.0, size=1.016, italic=True)

    # ------------------------------------------------------- VBUS detect / ID
    S.section("VBUS detect and OTG role", 40.0, 196.0, w=180.0)
    # 5 V -> 3.0 V, 20 uA standing current. Ratio marked inferred: the
    # datasheet names the ball and gives no divider values.
    divider(S, "R801", "R802", "VBUS_C", "USB_VBUSDET", "GND",
            "100k 1%", "150k 1%", 92.0, 222.0)
    S.text("VBUSDET divider 100k/150k: 5 V in -> 3.0 V at the pin (3.6 V at",
           40.0, 244.0, size=1.016, italic=True)
    S.text("6 V). Ratio INFERRED - the datasheet names ball 1P14 only.",
           40.0, 248.0, size=1.016, italic=True)
    idr = Res(S, "R", "R803", "0R", 186.0, 222.0, rot=0, footprint=R0402)
    idr.label("1", "USB_OTG_ID")
    idr.label("2", "GND")
    S.text("ID tied low: fixed B-device (peripheral). The port can never",
           160.0, 244.0, size=1.016, italic=True)
    S.text("source 5 V back into the charger.", 160.0, 248.0, size=1.016,
           italic=True)

    # ------------------------------------------------------------- USB-C ESD
    S.section("ESD - USB-C data pair (charger side)", 40.0, 262.0, w=180.0)
    esd = Part(S, ESD, "U801", "USBLC6-2SC6", 110.0, 292.0, footprint=ESD_FP,
               description="USB 2.0 ESD array, 6 V standoff")
    # pin 1/6 and 3/4 are the two through-line pairs; 2 is GND, 5 is VBUS.
    esd.wire({"1": "USB_DP", "6": "USB_DP",
              "3": "USB_DN", "4": "USB_DN",
              "2": "GND", "5": "VBUS_C"})
    S.text("Placed at the receptacle end of the mux (sheet 04 owns the mux),",
           40.0, 314.0, size=1.016, italic=True)
    S.text("so a cable ESD strike is clamped before it reaches U405 or U402.",
           40.0, 318.0, size=1.016, italic=True)

    # --------------------------------------------------------- host port pads
    S.section("USB host port (USB20_HOST1) - pad row, not a socket", 40.0, 332.0, w=180.0)
    for i, (ref, net) in enumerate((("TP801", "USB_HOST_DP"),
                                    ("TP802", "USB_HOST_DN"),
                                    ("TP803", "GND"),
                                    ("TP804", "VBUS_C"))):
        tp = Part(S, "Connector:TestPoint", ref, net, 60.0 + i * 26.0, 356.0,
                  footprint=TP_FP, description="test pad 1.0 mm")
        tp.wire({"1": net})
    S.text("No Type-A socket: the board has no 5 V boost, so VBUS_5V is live",
           40.0, 372.0, size=1.016, italic=True)
    S.text("only while USB-C is attached, and a socket would imply otherwise.",
           40.0, 376.0, size=1.016, italic=True)
    S.text("Data works with a self-powered hub or a powered peripheral.",
           40.0, 382.0, size=1.016, italic=True)

    # ------------------------------------------------------------------ notes
    S.section("Notes", 240.0, 196.0, w=170.0)
    for i, line in enumerate((
        "Recovery path: the BootROM scans SPI-NAND, eMMC, SPI-NOR, SDMMC,",
        "then initialises USB and waits for download. A board with a blank",
        "eMMC therefore enumerates on this port with no strap to set.",
        "",
        "Maskrom download needs no external crystal jumper and no button:",
        "holding the RECOVERY strap (SARADC0_IN1, sheet 01) low forces it.",
        "",
        "USB 2.0 at 480 Mbps is enough for maskrom and for a serial/adb",
        "console. It is not enough for a display or storage dongle, which",
        "is the accepted cost of dropping USB3/PCIe.",
    )):
        S.text(line, 240.0, 216.0 + i * 4.318, size=1.016,
               italic=bool(line))

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "USB 2.0 OTG + host, ESD, VBUS detect",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "USB3.0 and PCIe are one Multi-PHY - USB2 only",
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
