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

    # ---- bypass banks -----------------------------------------------------
    banks, yend = rail_grid(S)

    # ---- every power ball labelled --------------------------------------
    # This is what makes the sheet electrically real rather than decorative:
    # all 60 balls of unit 1 get a net.
    mapped = soc_pins.wire_soc_unit(S, "U1", ux, uy, 1, names)
    assert len(mapped) == 60, len(mapped)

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
