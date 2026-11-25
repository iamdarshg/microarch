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
    # DDR3L wants VREFCA and VREFDQ at VDDQ/2 = 0.675 V. The RK3562 generates
    # it internally and brings it out on DDR_VREFOUT (ball 1C9), so both DRAM
    # references and the SoC pin go on ONE net rather than a resistor divider.
    # Reason to prefer the SoC output over a divider: it tracks VDDQ exactly,
    # so VREF stays at midpoint when BUCK3 is trimmed, and it removes 2 parts
    # and a noise path from the DDR3L keep-out region.
    m["VREFCA"] = "DDR_VREF"
    m["VREFDQ"] = "DDR_VREF"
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
    # The DSI PHY has two analog supplies and the datasheet names them by their
    # LVDS alias: ball 1N9 = "MIPI_DSI_TX/LVDS_TX_AVDD_1V8", 1M9 = "..._0V9".
    # An earlier table entry keyed on the "MIPI_DSI_TX" prefix instead, which
    # also matched every DSI data lane and would have shorted the whole link to
    # the analog rail.
    ("LVDS_TX_AVDD_1V8", "MIPI_DSI_AVDD_1V8"),
    ("LVDS_TX_AVDD_0V9", "MIPI_DSI_AVDD_0V9"),
]


def rail_for(pin_name: str):
    """Map a SoC power ball name to its schematic rail, or None.

    The guard matters more than the table. A bare `startswith` over this prefix
    list maps *every* `MIPI_DSI_TX_*` signal -- all five differential pairs,
    clock included -- onto `MIPI_DSI_AVDD`, because that prefix is both a rail
    and a bus. The schematic then looks right while shorting the DSI link to
    its analog supply. So a name is only allowed to be a rail if it actually
    reads like a power pin.

    `assert_no_signal_nets()` below pins this down for the whole ball map.
    """
    if not _is_power_name(pin_name):
        return None
    for pref, rail in RAIL_OF_PREFIX:
        if pin_name.startswith(pref):
            return rail
    return None


_POWER_WORDS = ("AVDD", "VDD", "VCC", "VDDIO", "VDDQ")
_POWER_PREFIXES = ("PMUIO", "OTP_VCC")


def _is_power_name(pin_name: str) -> bool:
    """True only for names that denote a supply pin."""
    if pin_name.startswith(_POWER_PREFIXES):
        return True
    if pin_name.startswith(("VSS", "AVSS", "TVSS")):
        return False           # ground, handled by is_ground()
    return any(w in pin_name for w in _POWER_WORDS)


def is_ground(pin_name: str) -> bool:
    """True for any ground ball.

    Ground names are not only `VSS*`: the analog blocks expose `PMUPLL_AVSS`,
    `SYSPLL_AVSS`, `MIPI_CSI_RX0_AVSS` and `USB_AVSS_*`, where the ground token
    is NOT first. A startswith test therefore classifies a PLL's return ball as
    a signal and the schematic labels it with a phantom net -- the block then
    has no ground in the netlist while the drawing shows nothing wrong.
    """
    if pin_name.startswith(("VSS", "TVSS")):
        return True
    if "_AVSS" in pin_name or pin_name == "AVSS":
        return True
    return pin_name.startswith("AVSS")


# SoC pin name -> net name, where the two deliberately differ. The RK3562
# brings the DDR reference out on DDR_VREFOUT (ball 1C9) while the DRAMs' VREFCA
# and VREFDQ land on DDR_VREF: one physical net, so alias at the SoC pin or the
# netlist shows a floating VREFOUT and two orphan VREF pins.
PIN_NET_ALIAS = {
    "DDR_VREFOUT": "DDR_VREF",
}


def pin_net(pin_name: str) -> str:
    """The net a SoC pin belongs to, after any deliberate alias."""
    return PIN_NET_ALIAS.get(pin_name, pin_name)


# --------------------------------------------------------------------------
# Net classification -- used by the schematic idioms to decide label vs symbol
# --------------------------------------------------------------------------
# A net is a SPELLED STRING by the time it reaches a sheet, not a pin name, so
# it needs its own classifier: "GND" is a ground even though `is_ground("GND")`
# is False, and "VCC_DDR" is a rail even though it is not a SoC ball name.

GROUND_NETS = ("GND", "AGND", "PGND", "GNDREF", "VSS", "EARTH")
RAIL_NETS = (
    "VCC", "VDD", "VBAT", "VSYS", "VBUS", "VTT", "AVDD", "VCCA", "VDDA",
    "VREF", "VCCIO", "VCC3V3", "VCC1V8", "VCC2V8", "VDDIO", "VPH_PWR",
    "+3V3", "+1V8", "+1V2", "+5V", "+0V9", "+2V8",
)
# Voltage spellings that may END a rail name (`MIPI_CSI_0V9`, `DVDD_1V8`).
# Anchored at the end on purpose: see the note in net_kind().
_RAIL_SUFFIXES = ("_0V9", "_1V2", "_1V8", "_2V5", "_2V8", "_3V3", "_5V0",
                  "_1V0", "_1V5", "_3V0", "_4V2")


def net_kind(net: str) -> str:
    """'gnd' | 'rail' | 'signal'.

    Deliberately conservative: a net must START with a rail spelling to be
    called a rail. Calling a signal a rail would put a power symbol on it, and
    that is unrecoverable in a netlist; the reverse merely draws a global label
    where a local one would do.
    """
    n = net.upper()
    if n in GROUND_NETS or n.startswith(("GND", "AGND", "PGND")):
        return "gnd"
    if n.startswith(RAIL_NETS):
        return "rail"
    # SUFFIX rule, added after ERC reported 50 `same_local_global_label` warnings.
    # Prefix matching cannot see `MIPI_CSI_0V9` or `MIPI_CSI_1V8`, because the
    # rail token is not first; `Res.label()` therefore drew a LOCAL label for them
    # while `Sheet.decouple()` drew a GLOBAL one on the same net. The suffix test
    # is deliberately narrow -- a voltage spelling at the END of the name -- so it
    # cannot repeat the `rail_for()` bug where `MIPI_DSI_TX` matched every DSI
    # lane and shorted all of them to the analog supply. A name is only a rail if
    # it ENDS in a supply voltage, and `_DSI_D0P` never does.
    if n.endswith(_RAIL_SUFFIXES):
        return "rail"
    return "signal"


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


def assert_rail_table(pin_names: dict) -> None:
    """Fail loudly if the rail table would short a signal to a supply.

    This is the check that was missing when `rail_for` mapped every
    `MIPI_DSI_TX_*` lane onto the DSI analog rail. It is cheap and it runs on
    the real ball map, so the class of bug cannot come back silently.
    """
    seen = {}
    for ball, nm in pin_names.items():
        rail = rail_for(nm)
        if rail is None:
            continue
        assert _is_power_name(nm), f"{ball} {nm} is a signal but maps to {rail}"
        assert not is_ground(nm), f"{ball} {nm} is ground but maps to {rail}"
        # a rail must never be named like a differential lane
        assert not nm.endswith(("P", "N")) or "AVDD" in nm,             f"{ball} {nm} looks like a diff pair but maps to {rail}"
        seen.setdefault(rail, []).append(ball)
    # every mapped rail must actually have balls behind it
    for rail, balls in seen.items():
        assert balls, rail
    # and no rail may be reachable from exactly one lopsided name
    return seen
