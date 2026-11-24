"""Net assignment tables for the RK3562 board.

Every net name lives here so that two sheets cannot disagree about what a wire
is called. The RK3562 ball names come from `research/rk3562/pin_names.json`
(derived from the datasheet pin table), and the DRAM ball names from
`generators/ddr_ballmap.py`.

Naming convention, the one a human would use:
  * functional buses keep the SoC's own name, upper-cased: DDR3_DQ0, EMMC_D0
  * rails carry their voltage in the name: VCC_DDR, VCC_1V8, VDD_CPU
  * system-level nets get a plain name: USB_DP, WIFI_SDIO_CLK, PWRON
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# --------------------------------------------------------------------------
# DDR3L: SoC -> DRAM
# --------------------------------------------------------------------------
# Two x16 devices make the 32-bit bus. SoC byte lanes 0/1 (DQS0, DQS1) go to
# the low device, lanes 2/3 (DQS2, DQS3) to the high device -- that is the only
# wiring the controller's byte-lane swap permutes within, so it is the layout
# constraint that matters.

DDR_LOW = 0      # SoC DQ0..DQ15 -> DRAM0 DQ0..DQ15
DDR_HIGH = 16    # SoC DQ16..DQ31 -> DRAM1 DQ0..DQ15


def ddr_device_nets(dev):
    """DRAM ball signal -> net name for device 0 (low) or 1 (high).

    Shared address/command nets are named once (`DDR3_A0`) and go to both
    devices; data nets are per-device (`DDR3_DQ0`..`DDR3_DQ15`, then
    `DDR3_DQ16`..`DDR3_DQ31`).
    """
    base = DDR_LOW if dev == 0 else DDR_HIGH
    m = {}
    # data byte lanes: DRAM DQ0-7 on the low half of the width, DQ8-15 high
    for i in range(8):
        m[f"DQ{i}"] = f"DDR3_DQ{base + i}"
    for i in range(8, 16):
        m[f"DQ{i}"] = f"DDR3_DQ{base + i}"
    m["LDQS"] = f"DDR3_DQS{2 * dev}P"
    m["LDQS#"] = f"DDR3_DQS{2 * dev}N"
    m["UDQS"] = f"DDR3_DQS{2 * dev + 1}P"
    m["UDQS#"] = f"DDR3_DQS{2 * dev + 1}N"
    m["LDM"] = f"DDR3_DM{2 * dev}"
    m["UDM"] = f"DDR3_DM{2 * dev + 1}"
    # shared
    m["CK"] = "DDR3_CLKP"
    m["CK#"] = "DDR3_CLKN"
    m["CKE"] = "DDR3_CKE"
    m["CS#"] = "DDR3_CS0N"
    m["ODT"] = "DDR3_ODT0"
    m["RAS#"] = "DDR3_RASN"
    m["CAS#"] = "DDR3_CASN"
    m["WE#"] = "DDR3_WEN"
    m["RESET#"] = "DDR3_RESETN"
    for i in range(3):
        m[f"BA{i}"] = f"DDR3_BA{i}"
    for i in range(16):
        m[f"A{i}"] = f"DDR3_A{i}"
    m["A10/AP"] = "DDR3_A10"
    m["A12/BC#"] = "DDR3_A12"
    # power / ground / straps
    m["VDD"] = "VCC_DDR"
    m["VDDQ"] = "VCC_DDR"
    m["VSS"] = "GND"
    m["VSSQ"] = "GND"
    m["VREFCA"] = "DDR_VREFCA"
    m["VREFDQ"] = "DDR_VREFDQ"
    m["ZQ"] = f"DDR_ZQ{dev}"
    return m


# --------------------------------------------------------------------------
# SoC rails
# --------------------------------------------------------------------------
# A ball called VDD_CPU_1 .. VDD_CPU_6 is the same rail on six balls. Grouping
# them here is what lets the SoC symbol show six pins tied to one net, which is
# both true and how the datasheet presents them.

RAIL_OF_PREFIX = [
    ("VDD_CPU", "VDD_CPU"),
    ("VDD_GPU", "VDD_GPU"),
    ("VDD_NPU", "VDD_NPU"),
    ("VDD_LOGIC_MEM", "VDD_LOGIC"),
    ("VDD_LOGIC", "VDD_LOGIC"),
    ("VCCIO1", "VCCIO1"),
    ("VCCIO2", "VCCIO2"),
    ("VCCIO3", "VCCIO3"),
    ("VCCIO4", "VCCIO4"),
    ("VCCIO5", "VCCIO5"),
    ("VCCIO6_1", "VCCIO6"),
    ("VCCIO6_2", "VCCIO6"),
    ("DDRPHY_VDDQ", "VCC_DDR"),
    ("DDRPHY_VDDQL", "VCC_DDR"),
    ("SYSPLL_AVDD_0V9", "VDDA_0V9"),
    ("SYSPLL_AVDD_1V8", "VCCA_1V8"),
    ("PMU_VDD_LOGIC_0V9", "VDDA_0V9"),
    ("PMUPLL_AVDD_0V9", "VDDA_0V9"),
    ("PMUPLL_AVDD_1V8", "VCCA_1V8"),
    ("PMUIO0", "VCC3V3_PMU"),
    ("PMUIO1", "VCC3V3_PMU"),
    ("USB_AVDD_0V9", "VCCA_0V9_USB"),
    ("USB_AVDD_1V8", "VCCA_1V8"),
    ("USB_AVDD_3V3", "VCC_3V3"),
    ("MIPI_CSI_RX0_AVDD_0V9", "MIPI_CSI_0V9"),
    ("MIPI_CSI_RX0_AVDD_1V8", "MIPI_CSI_1V8"),
    ("MIPI_CSI_RX1_AVDD_0V9", "MIPI_CSI_0V9"),
    ("MIPI_CSI_RX1_AVDD_1V8", "MIPI_CSI_1V8"),
    ("SARADC0_AVDD_1V8", "VCCA_1V8"),
    ("SARADC1_AVDD_1V8", "VCCA_1V8"),
    ("OTP_VCC_1V8", "VCCA_1V8"),
    ("MULTI_PHY_AVDD_0V9", "VDDA_0V9"),
    ("MULTI_PHY_AVDD_1V8", "VCCA_1V8"),
    ("MIPI_DSI_TX", "MIPI_DSI_AVDD"),
]


def rail_for(pin_name: str):
    """Map a SoC power ball name to its schematic rail, or None."""
    for pref, rail in RAIL_OF_PREFIX:
        if pin_name.startswith(pref):
            return rail
    return None


def is_ground(pin_name: str) -> bool:
    return pin_name.startswith(("VSS", "AVSS", "TVSS"))


# --------------------------------------------------------------------------
# Sub-GHz module interface (contingency path, see docs/decisions.md D2)
# --------------------------------------------------------------------------
HALOW_SDIO = [
    ("CLK", "HALOW_SDIO_CLK"),
    ("CMD", "HALOW_SDIO_CMD"),
    ("D0", "HALOW_SDIO_D0"),
    ("D1", "HALOW_SDIO_D1"),
    ("D2", "HALOW_SDIO_D2"),
    ("D3", "HALOW_SDIO_D3"),
]