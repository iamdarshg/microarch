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
document; deviation would only remove the caps]`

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

# Ball -> net. Every net that leaves this sheet is listed in GLOBAL so it gets a
# GLOBAL label: a local label would look connected and be a one-node net.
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
    "41": "BT_UART_RTS", "42": "BT_UART_RX",
    "43": "BT_UART_TX", "44": "BT_UART_CTS",
}
GLOBAL = {"WIFI_REG_ON", "BT_REG_ON", "WIFI_WAKE_HOST", "BT_WAKE",
          "BT_HOST_WAKE", "WIFI_LPO", "SDIO_CLK", "SDIO_CMD", "SDIO_D0",
          "SDIO_D1", "SDIO_D2", "SDIO_D3", "BT_UART_TX", "BT_UART_RX",
          "BT_UART_CTS", "BT_UART_RTS", "PMIC_CLK32K"}

# Pins that must be truly open. AMPAK is explicit that every NC pin is
# "Floating (Don't connected to ground)" -- grounding them is the classic way to
# break this module.
NC = ("4", "5", "8", "25", "26", "27", "28", "30", "32", "35",
      "37", "38", "39", "40", "45", "46", "47")


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    """A vertical two-pin part with a net on top and a net at the bottom.

    Horizontal passives are the single biggest readability trap on a generated
    sheet: a 0402 body is ~1 mm long while its two net labels are 8-15 mm, so
    two of them in a row print on top of each other and over the next part.
    Vertical also matches how a human draws a decoupling cap or a pull-up.
    """
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


