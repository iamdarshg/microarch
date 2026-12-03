"""Sheet 06 -- Wi-Fi 5 + Bluetooth 5.4 (AMPAK AP6256, SDIO + UART).

WHY THIS PART, AND WHY THE BALL CHOICE MATTERS

LCSC C5248079, QFN-44 12 x 12 mm, stock 5,674 at the time of writing. Datasheet
rev 5.0 gives VBAT 3.2/3.3/4.8 V (1 A peak) and VDDIO 1.6/1.8 or 3.3/3.6 V.
VDDIO **must** equal the host GPIO bank voltage -- AMPAK's own EVB manual says
so verbatim -- and here it is 1.8 V, because SDIO 3.0 reaches SDR104 (208 MHz)
only at 1.8 V. At 3.3 V the interface tops out at 50 MHz high-speed.

That single decision is why the five control signals live on the RK3562's
GPIO1 bank and not on GPIO0. GPIO0 is the PMUIO0 domain, which is 3.3 V only;
driving a 1.8 V-referenced input from 3.3 V exceeds VDDIO+0.3 V, and in the
return direction the module's VOH of VDDIO-0.4 = 1.4 V cannot reach a 3.3 V
input's VIH of 2.31 V. Three level translators would have been needed. Instead
the control pins took over the balls of the microSD interface this board does
not fit (see sheets 01 and 05), so both directions are native 1.8 V.

POWER PINS 21 / 23

`VIN_LDO` and `VIN_LDO_OUT` are both described only as "Internal Buck voltage
generation pin". No application circuit, no value, and no reference schematic
is published anywhere in the 45-page datasheet or the EVB manual, so this
sheet wires the family-standard arrangement: `VIN_LDO` (23) is fed from the
filtered module supply, and `VIN_LDO_OUT` (21) sees a 10 uF + 100 nF local
reservoir and is **never driven from outside**. `[INFERRED - no vendor
document; the risk is a missing cap, not an overstress]`

WHAT IS DELIBERATELY NOT FITTED

PCM (BT audio), the four AP-side GPIOs, and the three test pads are all
no-connected. BT audio would need a second codec path that the brief does not
ask for, and AP6256 has no USB and no SPI at all, so this module cannot serve
either as an alternate host interface.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
from ic_sheet import Part, Res
from sch_idioms import Sheet, snap

PROJECT = "small-board"
SHEET = "06_wifi.kicad_sch"

AP = "AP6256:AP6256"
AP_FP = "AP6256:QFN-44_L12.0-W12.0-P0.90-TL_AP6256"
MHF = "MHF1:U.FL-R-SMT-1"
MHF_FP = "MHF1:UFL-SMT-1.5x1.5mm"
XTAL = "Device:Crystal_GND24_Small"
XTAL_FP = "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm"

C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
R0402 = "Resistor_SMD:R_0402_1005Metric"
L0402 = "Inductor_SMD:L_0402_1005Metric"
L0805 = "Inductor_SMD:L_0805_2012Metric"

# Ball -> net. Every net that leaves this sheet must be in GLOBAL so it gets a
# GLOBAL label; a local label on those would look connected and be a one-node
# net (that is exactly the bug `Part.global_nets` exists to prevent).
NET = {
    "1": "GND", "3": "GND", "20": "GND", "31": "GND", "33": "GND", "36": "GND",
    "2": "ANT_RF",
    "6": "BT_WAKE",
    "7": "BT_HOST_WAKE",
    "9": "WIFI_VBAT",
    "10": "WIFI_XTAL_IN", "11": "WIFI_XTAL_OUT",
    "12": "WIFI_REG_ON", "13": "WIFI_WAKE_HOST",
    "14": "SDIO_D2", "15": "SDIO_D3", "16": "SDIO_CMD",
    "17": "WIFI_SDIO_CLK", "18": "SDIO_D0", "19": "SDIO_D1",
    "21": "WIFI_LDO_OUT",
    "22": "VCC_1V8",
    "23": "WIFI_VBAT",
    "24": "WIFI_LPO",
    "29": "WIFI_VSEL",
    "34": "BT_REG_ON",
    # UART net names follow the SoC: each module output goes to a host input.
    "41": "BT_UART_CTS", "42": "BT_UART_RX",
    "43": "BT_UART_TX", "44": "BT_UART_RTS",
}
GLOBAL = {"WIFI_REG_ON", "BT_REG_ON", "WIFI_WAKE_HOST", "BT_WAKE",
          "BT_HOST_WAKE", "WIFI_LPO", "SDIO_CLK", "SDIO_CMD", "SDIO_D0",
          "SDIO_D1", "SDIO_D2", "SDIO_D3", "BT_UART_TX", "BT_UART_RX",
          "BT_UART_CTS", "BT_UART_RTS", "PMIC_CLK32K"}

# Pins that must be truly open. AMPAK is explicit that every NC pin is
# "Floating (Don't connected to ground)"; grounding them is the classic way to
# break this module.
NC = ("4", "5", "8", "25", "26", "27", "28", "30", "32", "35",
      "37", "38", "39", "40", "45", "46", "47")


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    """A vertical two-pin part: net on top, net at the bottom.

    Horizontal passives are the biggest readability trap on a generated sheet.
    A 0402 body is ~1 mm long while each net label is 8-15 mm, so two of them
    side by side print over each other and over the next part -- that is what
    the first draft of this sheet did. Vertical also matches how a human draws
    a decoupling cap or a pull-up: rail above, ground or signal below.
    """
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)

    # ============================================================ column A
    # ------------------------------------------------------------- the module
    S.section("Wi-Fi 5 + BT 5.4  (AMPAK AP6256, SDIO 1.8 V, BT UART)", 44.0,
              56.0, w=196.0)
    ap = Part(S, AP, "U601", "AP6256", 150.0, 110.0, footprint=AP_FP,
              description="Wi-Fi 11ac 1x1 + BT 5.4 module, 12x12 mm")
    ap.global_nets.update(GLOBAL)
    ap.wire(dict(NET), nc=NC)
    S.text("VDDIO = 1.8 V on purpose: SDR104 is 1.8 V only, and the host GPIO",
           44.0, 158.0, size=1.016, italic=True)
    S.text("bank these pins talk to (GPIO1) is on the same 1.8 V rail.",
           44.0, 162.0, size=1.016, italic=True)
    S.text("Pins 4/5/8/30/32/35 and 45-47 are NC: left open, never grounded.",
           44.0, 170.0, size=1.016, italic=True)

    # ------------------------------------------------------------ SDIO bus
    S.section("SDIO 3.0  (4-bit, 1.8 V, SDR104 option)", 44.0, 190.0, w=196.0)
    # 0 R on the clock, with 22 R as a BOM option: the only published guidance
    # in this module family is Radxa fitting 0 R plus 22 R option pads.
    vpass(S, "R", "R605", "0R", "SDIO_CLK", "WIFI_SDIO_CLK", 70.0, 226.0,
          footprint=R0402)
    S.text("Series 0 R on CLK, or 22 R if the eye is poor. AMPAK publishes no",
           92.0, 220.0, size=1.016, italic=True)
    S.text("series value, so it stays a BOM option.",
           92.0, 224.0, size=1.016, italic=True)

    # CMD and DATA0-3 are open-drain during identification, so they need
    # host-side pull-ups. 30 k is the low end of AMPAK's published 30..82 k
    # window at 1.8 V and is what their own EVB fits.
    for net, ref, x in (("SDIO_CMD", "R606", 66.0), ("SDIO_D0", "R607", 106.0),
                        ("SDIO_D1", "R608", 146.0), ("SDIO_D2", "R609", 186.0),
                        ("SDIO_D3", "R610", 226.0)):
        vpass(S, "R", ref, "30k", "VCC_1V8", net, x, 264.0, footprint=R0402)
    S.text("30k pull-ups on CMD and DATA0-3, per AMPAK's EVB (30..82k at 1.8 V).",
           44.0, 288.0, size=1.016, italic=True)
    S.text("Without them the card-detect probe never completes: the lines float",
           44.0, 292.0, size=1.016, italic=True)
    S.text("after reset and the host sees no response at all.",
           44.0, 296.0, size=1.016, italic=True)

    # ------------------------------------------------------------- BT UART
    S.section("BT HCI UART  (4-wire, 1.8 V)", 44.0, 308.0, w=196.0)
    S.text("SoC UART1 M0 (Y26/Y25/Y27/AA25) <-> module pins 43/42/41/44.", 44.0,
           328.0, size=1.016, italic=True)
    S.text("Mind the cross-over: the SoC's BT_UART_TX lands on the module's",
           44.0, 332.0, size=1.016, italic=True)
    S.text("UART_RXD (43), because the module's TXD is an output. Straight-",
           44.0, 336.0, size=1.016, italic=True)
    S.text("through naming is the usual mistake here and a netlist will not",
           44.0, 340.0, size=1.016, italic=True)
    S.text("catch it.", 44.0, 344.0, size=1.016, italic=True)

    # ============================================================ column B
    # ------------------------------------------------------------ 37.4 MHz
    S.section("37.4 MHz reference  (mandatory: not 26 MHz, not host clock)",
              268.0, 32.0, w=110.0)
    cx, cy = 300.0, 54.0
    S.comp(XTAL, "Y601", "37.4MHz", cx, cy, rot=0, footprint=XTAL_FP)
    S.pin_label(XTAL, "Y601", cx, cy, 0, None, "1", "WIFI_XTAL_IN", stub=3.81)
    S.pin_label(XTAL, "Y601", cx, cy, 0, None, "3", "WIFI_XTAL_OUT", stub=3.81)
    S.pin_power(XTAL, "Y601", cx, cy, 0, None, "2", "power:GND", stub=2.54)
    for num, side, cref in (("1", -1, "C609"), ("3", 1, "C610")):
        ppx, ppy = S.pin(XTAL, cx, cy, 0, None, num)
        ex = snap(ppx + 3.81 * side)
        px, py = ex, snap(ppy + 12.7)
        S.wire(ex, ppy, px, snap(py - 2.54))
        S.comp("Device:C_Small", cref, "27pF", px, py, rot=0, footprint=C0402)
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")
    S.text("CL = 18 pF, ESR <= 60 ohm, +/-10 ppm. 27 pF load caps come from",
           268.0, 90.0, size=1.016, italic=True)
    S.text("CL = 2*(C - Cstray) with ~3 pF of stray; confirm on the bench.",
           268.0, 94.0, size=1.016, italic=True)

    # ---------------------------------------------- module supply and biases
    S.section("Module supply  (VBAT filtered, 1 A peak)", 268.0, 106.0, w=290.0)
    # Ferrite + bulk, values from Radxa ROCK 3A p18 -- the only published
    # reference for this module family -- scaled to a 3.3 V feed.
    vpass(S, "FB", "FB601", "60R 4A", "VCC_3V3", "WIFI_VBAT", 284.0, 136.0,
          footprint=L0805)
    for ref, val, x in (("C601", "22uF", 320.0), ("C602", "22uF", 352.0),
                        ("C603", "100nF", 384.0), ("C604", "100nF", 416.0)):
        vpass(S, "C", ref, val, "WIFI_VBAT", "GND", x, 136.0, footprint=C0603)
    S.text("Ferrite 60 ohm @100 MHz / 4 A keeps module switching noise off the",
           270.0, 162.0, size=1.016, italic=True)
    S.text("3.3 V rail; 44 uF of bulk because VBAT peaks at 1 A.",
           270.0, 166.0, size=1.016, italic=True)

    # VDDIO is fixed at 1.8 V: it sets both the SDIO timing class and the
    # threshold of every control pin, so it is not a switchable rail.
    for ref, val, x in (("C605", "1uF", 460.0), ("C606", "100nF", 492.0)):
        vpass(S, "C", ref, val, "VCC_1V8", "GND", x, 136.0, footprint=C0402)
    # Pin 29 straps the SDIO mode: logic 1 = VDDIO is 1.8 V, per the datasheet
    # pin table. Tying it to the same 1.8 V rail is the datasheet's own
    # condition, not an inference.
    vpass(S, "R", "R601", "0R", "VCC_1V8", "WIFI_VSEL", 528.0, 136.0,
          footprint=R0402)
    S.text("C605/C606: VDDIO is VCC_1V8, not switchable. R601: SDIO_VSEL = 1",
           452.0, 162.0, size=1.016, italic=True)
    S.text("because VDDIO = 1.8 V, exactly as the pin table requires.",
           452.0, 166.0, size=1.016, italic=True)

    # Internal buck reservoir on pin 21. Nothing outside may drive this net.
    for ref, val, x in (("C607", "10uF", 284.0), ("C608", "100nF", 316.0)):
        vpass(S, "C", ref, val, "WIFI_LDO_OUT", "GND", x, 186.0,
              footprint=C0603)
    S.text("VIN_LDO_OUT is an internal-buck output: local reservoir only, never",
           270.0, 210.0, size=1.016, italic=True)
    S.text("driven. VIN_LDO (23) is fed from the same filtered VBAT.",
           270.0, 214.0, size=1.016, italic=True)

    # 32.768 kHz for the low-power oscillator, from the PMIC through a 0 R.
    vpass(S, "R", "R604", "0R", "PMIC_CLK32K", "WIFI_LPO", 400.0, 186.0,
          footprint=R0402)
    S.text("LPO needs 32.768 kHz, +/-30 ppm, 400..3300 mV p-p. The RK809's",
           424.0, 210.0, size=1.016, italic=True)
    S.text("CLK32K output drives it through a 0 R, as Radxa does.",
           424.0, 214.0, size=1.016, italic=True)

    # ---------------------------------------------------------- enables
    S.section("Enable and wake  (these must never float)", 268.0, 226.0,
              w=290.0)
    # AMPAK: WL_REG_ON / BT_REG_ON are active-high and "must be driven high or
    # low (not left floating)". Pull-downs hold the module in reset until the
    # host releases it and keep both pins defined during the PMIC ramp.
    vpass(S, "R", "R602", "10k", "WIFI_REG_ON", "GND", 300.0, 256.0,
          footprint=R0402)
    vpass(S, "R", "R603", "10k", "BT_REG_ON", "GND", 400.0, 256.0,
          footprint=R0402)
    S.text("10k pull-downs hold both sections in reset until the host releases",
           270.0, 282.0, size=1.016, italic=True)
    S.text("them; the datasheet forbids leaving either pin floating.",
           270.0, 286.0, size=1.016, italic=True)

    # The module is soldered down: no card to detect, no rail to switch. Both
    # pins still need a defined level.
    vpass(S, "R", "R611", "10k", "VCC_1V8", "SDIO_DETN", 470.0, 256.0,
          footprint=R0402)
    vpass(S, "R", "R612", "100k", "SDIO_PWREN", "GND", 520.0, 256.0,
          footprint=R0402)
    S.text("No card to detect, so DETN is pulled high and PWREN is pulled down:",
           452.0, 282.0, size=1.016, italic=True)
    S.text("the module rail is always on and neither pin has a job here.",
           452.0, 286.0, size=1.016, italic=True)

    # --------------------------------------------------------- the antenna
    S.section("Antenna  (single 50 ohm port, dual band)", 268.0, 296.0, w=290.0)
    # The module has ONE combined WLAN/BT RF port and publishes no matching
    # values, so a pi network goes in with the shunt elements unpopulated: the
    # pads exist for a network-analyser session and cost nothing in the BOM.
    vpass(S, "C", "C611", "100pF", "ANT_RF", "ANT", 300.0, 324.0,
          footprint=C0402)
    vpass(S, "L", "L601", "DNP", "ANT_RF", "GND", 350.0, 324.0,
          footprint=L0402)
    vpass(S, "C", "C612", "DNP", "ANT", "GND", 400.0, 324.0, footprint=C0402)
    sch.set_dnp("L601")
    sch.set_dnp("C612")
    S.text("C611 is a 100 pF DC block. L601 and C612 are the unpopulated",
           270.0, 350.0, size=1.016, italic=True)
    S.text("pi-network shunt elements: the pads exist so the match can be tuned",
           270.0, 354.0, size=1.016, italic=True)
    S.text("on a VNA without a board spin.", 270.0, 358.0, size=1.016,
           italic=True)

    # ------------------------------------------------- antenna connector
    j = Part(S, MHF, "J601", "U.FL", 486.0, 330.0, footprint=MHF_FP,
             description="U.FL / MHF1 receptacle")
    j.wire({"1": "ANT", "2": "GND", "3": "GND"})
    S.text("J601: the AIWF022 dual-band FPC antenna is a cabled part that mates",
           452.0, 350.0, size=1.016, italic=True)
    S.text("this receptacle, so the antenna itself has no board footprint.",
           452.0, 354.0, size=1.016, italic=True)

    # ------------------------------------------------------------- notes
    S.text("BT audio (PCM) and the four AP-side GPIOs are no-connected: the",
           44.0, 372.0, size=1.016, italic=True)
    S.text("brief asks for Wi-Fi 5 + BT, not a second audio path, and AP6256",
           44.0, 376.0, size=1.016, italic=True)
    S.text("has no USB and no SPI interface at all. No public average / RX /",
           44.0, 380.0, size=1.016, italic=True)
    S.text("TX current table exists either, so the power budget carries",
           44.0, 384.0, size=1.016, italic=True)
    S.text("AMPAK's 1 A VBAT peak and nothing invented in between.",
           44.0, 388.0, size=1.016, italic=True)


def main():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "Wi-Fi 5 + Bluetooth 5.4 (AP6256)",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "SDIO 1.8V SDR104, BT UART1, 37.4MHz, U.FL",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("06_wifi")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())