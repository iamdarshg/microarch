"""Report single-node nets on a sheet: a net with one pin is a dangling wire.

Rationale: KiCad's ERC flags `label_dangling` so noisily (see block b14: it
fires on every short stub) that real orphans hide in the count. A net with
exactly ONE node is unambiguously an orphan regardless of labels.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import read_netlist as R  # noqa: E402

# Nets that legitimately terminate in one place on a given sheet because the
# other end lives on another sheet (global labels) are still 1 node HERE, so
# they are expected; only report nets that are not obviously cross-sheet.
EXPECT_CROSS = ("VCC", "VDD", "GND", "VBUS", "VSYS", "VBAT", "VTT", "AVDD",
                "VCCA", "VDDA", "VREF", "+3V3", "+5V", "+1V8")

# Cross-sheet SIGNAL nets: they leave this sheet through a global label and are
# consumed elsewhere (SoC GPIO, charger, connector). Listing them explicitly is
# the point -- if a name here stops appearing on this sheet, the sheet lost a
# connection and this list is the reminder to look. Keep it in sync with
# docs/schematic-architecture.md rather than growing it silently.
XSIG = {
    "PMIC_SCL", "PMIC_SDA", "PMIC_INT", "PMIC_CLK32K", "PMIC_PWRON",
    "PMIC_SLEEP", "SYS_RESET_N", "PMIC_VDC", "PMIC_BATDIV",
    "PMIC_SNSP", "PMIC_SNSN",
    # USB2 host pair: the mux common pins on sheet 04, consumed by the RK3562
    # USB2 host balls on sheet 01.
    "SOC_USB_DP", "SOC_USB_DN",
    # Bluetooth HCI: the RK3562 UART1 balls on sheet 01, the AP6256 UART pins on
    # sheet 06. AP6256 speaks H4 at 4 Mbit/s max, so these are level-1 net names
    # rather than a bus.
    "BT_UART_TX", "BT_UART_RX", "BT_UART_CTS", "BT_UART_RTS",
    # Debug console: UART0 leaves sheet 01 to the test pads / header on sheet 12.
    "UART0_TX_M0", "UART0_RX_M0",
    # DSI panel side: RESET/TE/PWM/SDA/SCL leave sheet 09 for the test pads and
    # the panel intends them to be driven from the SoC via sheet 12.
    "DSI_RESET_N", "DSI_TE", "DSI_PWM", "DSI_SDA", "DSI_SCL",
    # DSI PHY analog rails: 0R taps on sheet 01, consumed by the DSI unit here.
    "MIPI_DSI_AVDD_0V9", "MIPI_DSI_AVDD_1V8",
    "HALOW_SCK", "HALOW_MOSI", "HALOW_MISO", "HALOW_CSN",
    "HALOW_IRQ", "HALOW_BUSY", "HALOW_RESET_N", "HALOW_WAKE",
    # WLAN SDIO: the RK3562 SDMMC1 balls on sheet 05 (the MEM unit has to be
    # drawn somewhere) and the AP6256 SDIO pins on sheet 06.
    "SDIO_CLK", "SDIO_CMD", "SDIO_DETN", "SDIO_PWREN",
    "SDIO_D0", "SDIO_D1", "SDIO_D2", "SDIO_D3",
    # AP6256 enable / wake. Driven by PMUIO0 GPIO0 at 3.3 V (sheet 01) and
    # divided down to the module's 1.8 V VDDIO on sheet 06.
    "WIFI_REG_ON", "WIFI_WAKE_HOST", "BT_REG_ON", "BT_WAKE", "BT_HOST_WAKE",
}


def is_cross(net):
    leaf = net.lstrip("/")
    return leaf.startswith(EXPECT_CROSS) or leaf in XSIG


def main(path):
    n = R.load(path)
    singles = [(k, v) for k, v in n.items() if len(v) == 1]
    cross = [k for k, _ in singles if is_cross(k)]
    local = [(k, v[0]) for k, v in singles if not is_cross(k)]
    print("nets %d, single-node %d (cross-sheet %d, local %d)"
          % (len(n), len(singles), len(cross), len(local)))
    for k, node in sorted(local):
        print("  ORPHAN %-28s %s" % (k, node))
    return local


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         os.path.join(os.environ["TEMP"], "s02.net"))