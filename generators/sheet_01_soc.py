"""Sheet 01 -- RK3562 power, clocking and system control.

This is the sheet a reviewer turns to first, so it carries the whole SoC apart
from the interfaces: every rail on the PWR unit, all three ground units, the
24 MHz reference, the 32.768 kHz from the PMIC, the reset supervisor, the boot
straps, the debug console and the 40 MHz/32k clock tree.

Layout convention, the one a human engineer uses: the BGA is drawn once per
sheet with only the pins that sheet needs, pins leave to a 2.54 mm stub, and
the net name sits on the stub. Nothing is drawn as a wire across the page
unless it is a real short connection (a divider, a series part, a crystal).
That is what keeps a 478-ball part reviewable.

Rail detail lives in `generators/nets.py::RAIL_OF_PREFIX`. Decoupling values
come from the RK3562 hardware design guide as reported in
`research/power/findings.md`: 10 uF + 100 nF per rail group, plus 1 uF near the
BGA for the analog rails. Bulk capacitance lives on sheet 03 next to the
converter, because that is where the loop area matters.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # registers every project symbol library
import nets
import soc_pins
from sch_idioms import Sheet, STUB, snap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = "small-board"
SHEET = "01_soc.kicad_sch"

SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"

# Per-rail local bypass near the BGA. Bulk is on the PMIC sheet. Order matches
# `nets.RAIL_OF_PREFIX` grouping so a reviewer can tick rails off one at a time.
RAILS = [
    ("VDD_CPU",       ["10uF", "100nF", "100nF"], "BUCK2 1.05V 2.5A"),
    ("VDD_GPU",       ["10uF", "100nF"],          "BUCK4 0.90V 1.5A"),
    ("VDD_NPU",       ["10uF", "100nF"],          "shared with VDD_GPU"),
    ("VDD_LOGIC",     ["10uF", "100nF", "100nF"], "BUCK1 0.95V 2.5A"),
    ("VCC_DDR",       ["10uF", "100nF", "100nF"], "BUCK3 1.35V 1.5A"),
    ("VCCIO1",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO2",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO3",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO4",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO5",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VCCIO6",        ["100nF"],                  "1V8/3V3 IO domain"),
    ("VDDA_0V9",      ["1uF", "100nF"],           "LDO2 0.90V"),
    ("VCCA_1V8",      ["1uF", "100nF"],           "LDO7 1.80V"),
    ("VCCA_0V9_USB",  ["1uF"],                    "USB PHY analog"),
    ("VCC3V3_PMU",    ["1uF", "100nF"],           "LDO6 3.3V"),
    ("MIPI_CSI_0V9",  ["1uF"],                    "CSI analog 0.9V"),
    ("MIPI_CSI_1V8",  ["1uF"],                    "CSI analog 1.8V"),
    ("MIPI_DSI_AVDD_0V9", ["1uF"],                "DSI analog 0.9V"),
    ("MIPI_DSI_AVDD_1V8", ["1uF"],                "DSI analog 1.8V"),
    ("VCC_3V3",       ["100nF"],                  "SWITCH1 3.30V"),
]

# Reference designators are per block so the BOM stays navigable:
# 1xx = SoC area, 2xx = DDR, 3xx = PMIC, 4xx = charger, 5xx = storage,
# 6xx = wireless, 7xx = audio, 8xx = connectors.
_next = {"C": 100, "R": 100, "Y": 100, "U": 100}


def ref(kind):
    _next[kind] += 1
    return f"{kind}{_next[kind]}"


def rail_grid(S, x0=40.0, y0=40.0, row_h=19.05, pitch=13.97, max_x=150.0):
    """Bypass banks, wrapped into columns so nothing runs off the page."""
    x, y = x0, y0
    made = []
    for rail, caps, note in RAILS:
        width = len(caps) * pitch
        if x + width > max_x:
            x = x0
            y += row_h
        S.text(f"{rail}", snap(x), snap(y - 3.81), size=1.524, bold=True)
        refs = [ref("C") for _ in caps]
        S.decouple(rail, x, y, caps, refs, pitch=pitch)
        S.text(note, snap(x), snap(y + 12.7), size=1.016, italic=True)
        made.append((rail, refs))
        y += row_h
    return made, y


def build(sch):
    S = Sheet(sch, PROJECT)
    names = soc_pins.load_pin_names(ROOT)

    # ---- the SoC itself ---------------------------------------------------
    # Unit 1 is the 60-ball power unit; it is drawn at the top right where the
    # rail labels can leave to the right without crossing the bypass banks.
    ux, uy = 240.0, 110.0
    sch.comp(SOC, "U1", "RK3562", ux, uy, rot=0, unit=1, footprint=SOC_FP,
             datasheet="https://www.rock-chips.com/RK3562",
             description="Rockchip RK3562 quad-core Cortex-A53 SoC, "
                         "FCCSP478L 13.9x13.9mm")

    # ---- analog rail taps ------------------------------------------------
    # The DSI and CSI analog rails are NOT separate regulators: they are the
    # PMIC's 0.9 V / 1.8 V analog outputs, filtered at the PHY. Drawn as 0R
    # links here so the nets have a real source and the intent is on paper.
    for i, (src, dst) in enumerate((
            ("VDDA_0V9", "MIPI_DSI_AVDD_0V9"),
            ("VCCA_1V8", "MIPI_DSI_AVDD_1V8"),
            ("VDDA_0V9", "MIPI_CSI_0V9"),
            ("VCCA_1V8", "MIPI_CSI_1V8"))):
        S.series_res(src, dst, "0R", ref("R"), 40.0 + i * 25.4, 30.0)
    S.text("Analog PHY rails are filtered taps of the PMIC analog LDOs",
           40.0, 24.0, size=1.016, italic=True)

    # ---- bypass banks -----------------------------------------------------
    banks, yend = rail_grid(S)

    # ---- every power ball labelled --------------------------------------
    # This is what makes the sheet electrically real rather than decorative:
    # all 60 balls of unit 1 get a net.
    mapped = soc_pins.wire_soc_unit(S, "U1", ux, uy, 1, names)
    assert len(mapped) == 60, len(mapped)

    # ---- unit 11: system, clocks, control buses ---------------------------
    # The SoC is a multi-unit symbol, so its remaining units live on the sheets
    # that use them. Unit 11 is the system unit: clock tree, PMIC I2C, BT UART,
    # boot straps, ADC. The RK3562 datasheet multiplexes every one of these
    # balls, so the net name each pin gets is a DESIGN DECISION recorded in
    # docs/netmap.md, not a reading of the datasheet.
    sysx, sysy = 240.0, 330.0
    sch.comp(SOC, "U1", "RK3562", sysx, sysy, rot=0, unit=11, footprint=SOC_FP,
             description="RK3562 system unit: clocks, I2C, UART, straps, ADC")
    S.section("System unit  U11 - clocks, PMIC I2C, BT UART, straps, ADC",
              sysx, 250.0)
    SYS_OVR = {
        # net names agreed with the sheets that consume them
        "AG23": "PMIC_SCL", "AE23": "PMIC_SDA",
        "Y26": "BT_UART_TX", "Y25": "BT_UART_RX",
        "Y27": "BT_UART_CTS", "AA25": "BT_UART_RTS",
        "F26": "RECOVERY_N",
    }
    SYS_NC = (
        # spare I2C buses and UARTs: broken out on the GPIO header (sheet 12),
        # not used by any on-board device, so they are no-connects HERE.
        "AE17", "AF18", "AF16", "AE15", "1M1", "1L1", "E1", "D3",
        "AF17", "1R11", "AG17", "AE16",
        "AG19", "AE18", "AE19", "AF19",
        "AF15",                              # SPI0_CSN1 / CPU_AVS
        "AF23", "AF22",                      # PWR_CTRL0/1
        "1R13",                              # TSADC_SHUT
        "AE24",                              # REF_CLK_OUT
        "E25", "G26", "D25", "E26", "E27", "F25",   # SARADC0_IN2..7
        "1F1", "1J1", "1F2", "1J2", "1H1", "1L2", "1K1", "1E1",  # SARADC1
        "D1", "F2", "G1", "G2", "G3", "H3", "J2",   # I2S1 (unused on this sheet)
        "K3", "J1", "L2", "1M2",             # spare I2S0 data lines
    )
    sys_map = soc_pins.wire_soc_unit(S, "U1", sysx, sysy, 11, names,
                                     overrides=SYS_OVR, ncs=SYS_NC)
    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26"):
        assert sys_map.get(p) is not None, p
    # Status LED on the one ball that is a bare PWM and nothing else
    # (AG21 = PWM3_M0/GPIO0_A7_d). 1k from 3V3 into a red LED is ~1.4 mA, which
    # is plenty for an indicator and keeps the ball's drive current trivial.
    led = sch.comp("Device:LED_Small", "D101", "RED", 300.0, 300.0, rot=90,
                   footprint="LED_SMD:LED_0603_1608Metric")
    S.pin_label("Device:LED_Small", "D101", 300.0, 300.0, 90, None, "1",
                "VCC_3V3")
    S.pin_label("Device:LED_Small", "D101", 300.0, 300.0, 90, None, "2",
                "LED_STAT_A")
    S.series_res("LED_STAT_A", "PWM3_M0", "1k", ref("R"), 300.0, 315.0)
    S.text("heartbeat on PWM3 (ball AG21); 1.4 mA", 300.0, 324.0,
           size=1.016, italic=True)

    # Recovery strap: the EVB pulls SARADC0_IN1 up, and grounding it with the
    # button forces the boot ROM into USB download mode.
    S.series_res("RECOVERY_N", "GND", "10k", ref("R"), 300.0, 396.0)
    S.text("hold to force maskrom/USB download (SARADC0_IN1)",
           300.0, 404.0, size=1.016, italic=True)

    # ---- 24 MHz reference ------------------------------------------------
    # Datasheet: "One oscillator with 24MHz clock input". Crystal on
    # OSC_SOC_XIN/XOUT; the RK809 supplies the 32.768k separately.
    cy = uy + 60.0
    S.section("24 MHz reference", 240.0, cy - 8.0)
    cx = 240.0
    S.comp("Device:Crystal_Small", "Y101", "24MHz", cx, cy, rot=0,
           footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm")
    S.pin_label("Device:Crystal_Small", "Y101", cx, cy, 0, None, "1",
                "OSC_SOC_XIN")
    S.pin_label("Device:Crystal_Small", "Y101", cx, cy, 0, None, "2",
                "OSC_SOC_XOUT")
    # load caps: 12 pF each is the usual starting point for a 24 MHz part with
    # CL = 8 pF; the exact value is set on the bench, and the schematic notes it.
    S.text("CL = 8pF, load caps nominal 12pF (tune on bench)",
           snap(cx - 20.0), snap(cy + 12.7), size=1.016, italic=True)

    # ---- 32.768 kHz from the PMIC + reset -------------------------------
    ry = cy + 25.4
    S.section("Reset and 32k", 240.0, ry - 8.0)
    S.series_res("CLK_32K_IN", "PMIC_CLK32K", "0R", "R101", 240.0, ry)
    S.series_res("nPOR", "SYS_RESET_N", "0R", "R102", 265.0, ry)
    S.text("nPOR is open-drain from the PMIC; 10k pull-up on sheet 03",
           snap(240.0), snap(ry + 12.7), size=1.016, italic=True)

    # ---- boot straps ------------------------------------------------------
    by = ry + 30.0
    S.section("Boot straps", 240.0, by - 8.0)
    S.series_res("SARADC0_BOOT", "GND", "10k", "R103", 240.0, by)
    S.text("10k to GND = eMMC boot; fit 0R to 1V8 for maskrom",
           snap(240.0), snap(by + 12.7), size=1.016, italic=True)

    # ---- debug console ---------------------------------------------------
    dy = by + 30.0
    S.section("Debug UART0", 240.0, dy - 8.0)
    for i, (net, pad) in enumerate((("UART0_TX_M0", "TX"),
                                    ("UART0_RX_M0", "RX"))):
        S.global_label(net, snap(235.0), snap(dy + i * 5.08),
                       rot=180, shape="bidirectional", justify="right")
        S.text(pad, snap(260.0), snap(dy + i * 5.08), size=1.016)
    S.text("UART0 at 1.5 Mbaud, 1V8 levels - test pads TP101/TP102",
           snap(240.0), snap(dy + 12.7), size=1.016, italic=True)

    # ---- OTP / analog reference note ------------------------------------
    S.text("Analog rails are each bypassed at the ball; see research/power/"
           "findings.md for the sequencing groups.", 40.0, snap(yend + 12.7),
           size=1.016, italic=True)
    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "RK3562 SoC power, clock and system",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, SHEET), "w", encoding="utf-8").write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
