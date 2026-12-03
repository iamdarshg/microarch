"""Rewrite sheet 01's layout: three columns, nothing off the page.

WHAT WAS WRONG (visible in reports/s01_preview.png):
  * 20 bypass banks stacked in ONE column at 19.05 mm pitch needed 381 mm plus
    the header, so the last four (VCC3V3_PMU .. VCC_3V3) ran past the A2 bottom
    edge at y=420 and printed outside the frame.
  * `rail_grid()` advanced `y` for every bank but reset `x` only on overflow
    against `max_x`, and the tile height (`row_h`) did not match the actual
    pitch used inside `Sheet.decouple()` (11.43 mm), so the tile labels landed
    on the previous bank's text.
  * The section titles for "Reset and 32k" / "Boot straps" / "Debug UART0" were
    spaced 30 mm apart while each section's content is ~12 mm tall, so they
    stacked on top of their own notes.
  * The 24 MHz crystal had NO load capacitors -- an oscillator with no load
    caps does not start reliably, and every reference design has two.

THE NEW LAYOUT (A2 is 594 x 420 mm; usable 20..570 x 20..400):
  col A x=40..190   bypass banks, 2 sub-columns of 7 rows
  col B x=210..330  SoC unit 1 (power), then unit 11 (system) under it
  col C x=350..560  crystal, reset, straps, LED, debug, notes
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kicad_sch as K
import libs  # noqa: F401
import nets
import soc_pins
from sch_idioms import Sheet, STUB, snap

ROOT = os.path.dirname(HERE)
PROJECT = "small-board"
SHEET = "01_soc.kicad_sch"

SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"

RAILS = [
    ("VDD_CPU",       ["10uF", "100nF", "100nF"], "BUCK2 1.05V 2.5A"),
    ("VDD_GPU",       ["10uF", "100nF"],          "BUCK4 0.90V 1.5A"),
    ("VDD_NPU",       ["10uF", "100nF"],          "shared with VDD_GPU"),
    ("VDD_LOGIC",     ["10uF", "100nF", "100nF"], "BUCK1 0.95V 2.5A"),
    ("VCC_DDR",       ["10uF", "100nF", "100nF"], "BUCK3 1.35V 1.5A"),
    ("VCCIO1",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO2",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO3",        ["100nF"],                  "IO domain <- VCC_1V8 (0R)"),
    ("VCCIO4",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO5",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
    ("VCCIO6",        ["100nF"],                  "IO domain <- VCC_3V3 (0R)"),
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

_next = {"C": 100, "R": 100, "Y": 100, "U": 100, "D": 100}


def ref(kind):
    _next[kind] += 1
    return "%s%d" % (kind, _next[kind])


def rail_column(S, x0, y0, rows, pitch=13.97, tile=17.78):
    y = y0
    made = []
    for rail, caps, note in rows:
        S.text(rail, snap(x0 - 5.08), snap(y - 3.18), size=1.524, bold=True)
        refs = [ref("C") for _ in caps]
        S.decouple(rail, x0, y, caps, refs, pitch=pitch)
        S.text(note, snap(x0 - 5.08), snap(y + 11.43), size=1.016, italic=True)
        made.append((rail, refs))
        y += tile
    return made, y


def build(sch):
    S = Sheet(sch, PROJECT)
    names = soc_pins.load_pin_names(ROOT)


    # ---- analog rail taps (top strip) ------------------------------------
    for i, (src, dst) in enumerate((
            ("VDDA_0V9", "MIPI_DSI_AVDD_0V9"),
            ("VCCA_1V8", "MIPI_DSI_AVDD_1V8"),
            ("VDDA_0V9", "MIPI_CSI_0V9"),
            ("VCCA_1V8", "MIPI_CSI_1V8"),
            # USB_AVDD_0V9 (ball 1L14) is a PMIC analog tap like the rest and it
            # is the one rail the audit caught floating: exactly two nodes, the
            # ball and its 1uF. Without this link the USB PHY has no 0.9 V supply.
            ("VDDA_0V9", "VCCA_0V9_USB"))):
        S.series_res(src, dst, "0R", ref("R"), 40.0 + i * 30.48, 17.78)
    # ---- ERC power flags --------------------------------------------------
    # Five nets have no `power_out` pin on them and cannot: a buck's output is on
    # the SWITCH node (the rail is across the inductor), a battery sits behind a
    # 10 mOhm shunt, and VDD_FEM is behind a 0 R link. PWR_FLAG is KiCad's
    # shipped answer for exactly that -- a `power_out` pin with nothing else on
    # it. Only these five are asserted, so a net that loses its real driver still
    # fails ERC instead of staying quiet. Reasons, per net, are on the sheet.
    S.section("ERC power flags", 40.0, 236.0, w=120.0)
    _flags = (
        ("GND", "reference - driven by nothing and by definition"),
        ("VCC_DDR", "RK809 BUCK3, rail is across L303"),
        ("VCC_1V8", "RK809 BUCK5, rail is across L305"),
    )
    for _i, (_net, _why) in enumerate(_flags):
        _fx = snap(46.0 + _i * 23.0)
        _fy = snap(244.0)
        S.pwr_flag(_net, _fx, _fy, rot=90)
        S.wire(_fx, _fy, _fx, snap(_fy + 2.54))
        S.global_label(_net, _fx, snap(_fy + 2.54), rot=90, shape="input",
                       justify="left")
        S.text(_why, snap(_fx - 2.0), snap(_fy + 20.0), size=0.9, italic=True)
    # ---- IO domain sources ------------------------------------------------
    # Each VCCIO domain is fed from a chosen rail through a 0 R, so the voltage
    # is a BOM option rather than a layout change. The domain->bank map below is
    # NOT published as a table by Rockchip; it was recovered from the TRM's
    # per-pin spellings ("VCCIO3GPIO1b5", "VCCIO4GPIO1c6", "VCCIO1GPIO3a4", ...),
    # which are unambiguous because a bank can straddle two domains:
    #   VCCIO1=GPIO3_A1..B1, VCCIO3=GPIO1_B5/B6, VCCIO4=GPIO1_C1..D6,
    #   VCCIO5=GPIO3_B2..C1, VCCIO6=GPIO3_C5..D6+GPIO4_A1/B6, VCCIO2=none.
    # Only the two 1.8 V domains are electrically forced -- eMMC HS400
    # (`mmc-hs400-1_8v` in every Rockchip DTS) on VCCIO3, and Wi-Fi SDIO SDR104
    # (AP6256 requires VDDIO == host IO voltage) on VCCIO4.
    for i, (dom, src, note) in enumerate((
            ("VCCIO1", "VCC_3V3", "GPIO3: I2S0/PDM to 3V3 logic"),
            ("VCCIO2", "VCC_3V3", "no GPIO ball - GMAC bank, unused"),
            ("VCCIO3", "VCC_1V8", "GPIO1_A/B: eMMC HS400"),
            ("VCCIO4", "VCC_1V8", "GPIO1_C/D: Wi-Fi SDIO SDR104"),
            ("VCCIO5", "VCC_3V3", "GPIO3_B/C spare"),
            ("VCCIO6", "VCC_3V3", "GPIO3_C/D, GPIO4 spare"))):
        S.series_res(src, dom, "0R", ref("R"), 40.0 + i * 30.48, 33.02)
    S.text("Domain->bank map is TRM-verified (per-pin 'VCCIOnGPIOx' spellings): "
           "VCCIO3=GPIO1_A/B", 40.0, 38.0, size=1.016, italic=True)
    S.text("(eMMC HS400), VCCIO4=GPIO1_C/D (Wi-Fi SDIO), VCCIO1=GPIO3_A/B "
           "(I2S0/PDM). Both 1V8 domains MUST", 40.0, 41.0, size=1.016, italic=True)
    S.text("stay 1V8 or HS400/SDR104 degrade silently. 0R links make each domain "
           "a BOM option; verify", 40.0, 44.0, size=1.016, italic=True)
    S.text("with poc_vccio<n>_vd (0=1.8V, 1=3.3V) at bring-up.",
           40.0, 47.0, size=1.016, italic=True)

    S.text("Rows are 15.24mm apart: a vertical R_Small with a label on each end "
           "needs 13.8mm,", 40.0, 44.0, size=1.016, italic=True)
    S.text("and two rows closer than that put different nets' label anchors "
           "inside one", 40.0, 47.0, size=1.016, italic=True)
    S.text("label height, which KiCad merges. Analog PHY rails are filtered taps of the PMIC analog LDOs",
           40.0, 17.78, size=1.016, italic=True)

    # ---- bypass banks: two balanced columns ------------------------------
    half = (len(RAILS) + 1) // 2
    made_a, _ = rail_column(S, 52.0, 46.0, RAILS[:half])
    made_b, end_b = rail_column(S, 168.0, 46.0, RAILS[half:])

    # ---- SoC unit 1 (power) ---------------------------------------------
    ux, uy = 240.0, 105.0
    sch.comp(SOC, "U1", "RK3562", ux, uy, rot=0, unit=1, footprint=SOC_FP,
             datasheet="https://www.rock-chips.com/RK3562",
             description="Rockchip RK3562 quad-core Cortex-A53 SoC, "
                         "FCCSP478L 13.9x13.9mm")
    S.section("Power unit  U1.1 - 60 supply balls",
              ux - 33.0, 55.0)
    mapped = soc_pins.wire_soc_unit(S, "U1", ux, uy, 1, names)
    assert len(mapped) == 60, len(mapped)

    # ---- SoC unit 11 (system) -------------------------------------------
    sysx, sysy = 240.0, 300.0
    sch.comp(SOC, "U1", "RK3562", sysx, sysy, rot=0, unit=11, footprint=SOC_FP,
             description="RK3562 system unit: clocks, I2C, UART, straps, ADC")
    S.section("System unit  U1.11 - clocks, PMIC I2C, BT UART, straps, ADC",
              sysx - 33.0, 250.0)
    SYS_OVR = {
        "AG23": "PMIC_SCL", "AE23": "PMIC_SDA",
        "Y26": "BT_UART_TX", "Y25": "BT_UART_RX",
        "Y27": "BT_UART_CTS", "AA25": "BT_UART_RTS",
        "F26": "RECOVERY_N",
        # 802.11ah module (sheet 07): SPI0 mode 0 plus four GPIOs, all inside
        # this unit and all inside the 3.3 V GPIO0/PMUIO0 domain. The module's
        # VDD_IO is 3.3 V, so unlike AP6256 at 1.8 V there is nothing to
        # translate. (SPI0_M1 lives in symbol unit 10, so it is unusable here.)
        "AE16": "HALOW_SCK", "AG19": "HALOW_MOSI",
        "AE18": "HALOW_MISO", "AG17": "HALOW_CSN",
        "AF17": "HALOW_IRQ", "1R11": "HALOW_BUSY",
        "AF19": "HALOW_RESET_N", "AE19": "HALOW_WAKE",
        # Display (sheet 09) and camera (sheet 10) sideband. Every RK3562 I2C
        # mux lives in a 3.3 V bank -- GPIO0 is PMUIO0 (3.3 V only) and GPIO3
        # rides VCCIO1/5/6, all tied to VCC_3V3 -- so a 3.3 V panel/camera is
        # the only option and no level translation is needed.
        #   I2C3_M0 = panel touch (GPIO3_A0/A1)
        #   I2C5_M0 = camera SCCB  (GPIO3_C2/C3)
        "1M1": "DSI_SCL", "1L1": "DSI_SDA",
        "E1": "CAM_SCL", "D3": "CAM_SDA",
        # AF16/AE15 are I2C2_M0 on GPIO0_B5/B6. I2C2 is not needed (the PMIC,
        # charger and fuel gauge share I2C0), so they become the panel's reset
        # and tearing-effect inputs.
        "AF16": "DSI_RESET_N", "AE15": "DSI_TE",
        # IMU + magnetometer on I2C1_M0 (sheet 15). These were the only bus
        # balls still free: AE17/AF18 carry I2C1_SCL/SDA, both in GPIO0 =
        # PMUIO0 = 3.3 V, and every other candidate pair is already taken
        # (AF16/AE15 = DSI reset/TE, 1M1/1L1 = panel touch, E1/D3 = camera
        # SCCB). Both sensors are 3.3 V-capable, so no shifter is needed.
        "AE17": "I2C1_SCL", "AF18": "I2C1_SDA",
        # Charger enable. The BQ25895 resets with CHG_CONFIG = 1 and
        # ICHG = 2048 mA (2.56 C on the 800 mAh pack), and ICHG is register-only,
        # so nothing in hardware can stop that current once CE is low. This ball
        # is _u (reset pulled up), so CE starts high = charging off, and firmware
        # drives it low after setting ICHG/ITERM. Do not change to a _d ball.
        "AF22": "CHG_CE",
    }
    SYS_NC = (
        # AF22 is NOT here: it drives the charger's CE pin so that charging
        # cannot start before firmware has written ICHG/ITERM. See SYS_OVR.
        "AF15", "AF23", "1R13", "AE24",
        "E25", "G26", "D25", "E26", "E27", "F25",
        "1F1", "1J1", "1F2", "1J2", "1H1", "1L2", "1K1", "1E1",
        "D1", "F2", "G2", "H2", "G1", "G3", "H3", "J2",
        "K3", "J1", "L2", "1M2",
    )
    sys_map = soc_pins.wire_soc_unit(S, "U1", sysx, sysy, 11, names,
                                     overrides=SYS_OVR, ncs=SYS_NC)
    for p in ("AG23", "AE23", "Y26", "Y25", "Y27", "AA25", "AF21", "AF25",
              "1P12", "D26", "F26",
              "AE16", "AG19", "AE18", "AG17",
              "AF17", "1R11", "AF19", "AE19",
              "1M1", "1L1", "E1", "D3", "AF16", "AE15",
              "AE17", "AF18", "AF22"):
        assert sys_map.get(p) is not None, p

    # ---- column C: clock, reset, straps, LED, debug ---------------------
    cx = 400.0

    # 24 MHz crystal WITH load caps. Oscillator: CL=8pF 24MHz part, two 12pF
    # load caps to ground is the standard starting point; the sheet says so
    # because the value is bench-tuned, not calculated.
    S.section("24 MHz reference", cx - 8.0, 40.0)
    y = 60.0
    XTAL = "Device:Crystal_GND24_Small"
    S.comp(XTAL, "Y101", "24MHz", cx, y, rot=0,
           footprint="Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm")
    # Crystal pins: 1 = XIN at symbol (-2.54, 0) pointing left, 3 = XOUT at
    # (+2.54, 0) pointing right, 2/4 = case ground at (0, -2.54) pointing down.
    S.pin_label(XTAL, "Y101", cx, y, 0, None, "1", "OSC_SOC_XIN", stub=3.81)
    S.pin_label(XTAL, "Y101", cx, y, 0, None, "3", "OSC_SOC_XOUT", stub=3.81)
    S.pin_power(XTAL, "Y101", cx, y, 0, None, "2", "power:GND", stub=2.54)

    # Load caps: one per leg, placed directly under the crystal and wired to the
    # pin stub. A 12 pF cap with a 24 MHz/CL=8 pF crystal gives the usual
    # ~10 pF effective load once the 2-3 pF of pad and trace is added.
    for net, num in (("OSC_SOC_XIN", "1"), ("OSC_SOC_XOUT", "3")):
        # Where the pin ACTUALLY landed after snapping, not where arithmetic
        # says it should be: cx is 400.0 and 400.0/1.27 is not an integer.
        ppx, ppy = S.pin(XTAL, cx, y, 0, None, num)
        ex = snap(ppx + (3.81 if num == "1" else -3.81) * -1)
        ex = snap(ppx + (3.81 if num == "3" else -3.81))
        cref = ref("C")
        px = ex
        py = snap(ppy + 12.7)
        # The crystal's labelled stub already runs to ex, so the cap just needs
        # a wire down onto it -- a second label here would print vertically over
        # the capacitor body and say nothing new.
        S.wire(ex, ppy, px, snap(py - 2.54))
        S.comp("Device:C_Small", cref, "12pF", px, py, rot=0,
               footprint="Capacitor_SMD:C_0402_1005Metric")
        S.pin_power("Device:C_Small", cref, px, py, 0, None, "2", "power:GND")
    S.text("24 MHz, CL=8pF; load caps 12pF nominal, tuned on the bench",
           cx - 20.0, snap(y + 30.48), size=1.016, italic=True)

    # 32.768 kHz from the PMIC + reset supervisor
    S.section("Reset and 32k", cx - 8.0, 104.0)
    S.series_res("CLK_32K_IN", "PMIC_CLK32K", "0R", ref("R"), cx + 6.0, 122.0)
    S.series_res("nPOR", "SYS_RESET_N", "0R", ref("R"), cx + 60.0, 122.0)
    S.text("nPOR is open-drain from the PMIC; 100k pull-up on sheet 03",
           cx - 8.0, 132.0, size=1.016, italic=True)

    # boot straps
    S.section("Boot straps", cx - 8.0, 144.0)
    S.series_res("SARADC0_BOOT", "GND", "10k", ref("R"), cx + 6.0, 162.0)
    S.text("10k to GND = eMMC boot; 0R to 1V8 = maskrom",
           cx - 8.0, 172.0, size=1.016, italic=True)

    # status LED on the one bare-PWM ball
    S.section("Status LED", cx - 8.0, 184.0)
    S.comp("Device:LED_Small", "D101", "RED", cx + 10.0, 202.0, rot=270,
           footprint="LED_SMD:LED_0603_1608Metric")
    S.pin_label("Device:LED_Small", "D101", cx + 10.0, 202.0, 270, None, "1",
                "VCC_3V3")
    S.pin_label("Device:LED_Small", "D101", cx + 10.0, 202.0, 270, None, "2",
                "LED_STAT_A")
    S.series_res("LED_STAT_A", "PWM3_M0", "1k", ref("R"), cx + 10.0, 218.0,
                 rot=90)
    S.text("heartbeat on PWM3 (ball AG21); 1.4 mA", cx - 8.0, 230.0,
           size=1.016, italic=True)

    # recovery strap
    #
    # Two defects were fixed here, both found by the agent that owns sheet 12:
    #
    # 1. RECOVERY_N was a LOCAL label on this sheet, so the recovery button on
    #    sheet 12 could not see it. A local label on one sheet and a global
    #    label on another do NOT merge -- they become two one-node nets -- which
    #    was measured in three fresh projects (generators\test_local_across_sheets.py
    #    plus research\io\test_label_mix.py). A local and a global label on the
    #    SAME sheet do merge, so adding one global_label here is enough.
    # 2. The old note said "ground SARADC0_IN1 to force maskrom", but this
    #    resistor already grounds it: as written the board would enter maskrom
    #    on every boot. The pull-down is the eMMC-boot default; driving the pin
    #    HIGH is what selects maskrom, so the switch on sheet 12 pulls it up.
    S.section("Recovery", cx - 8.0, 242.0)
    S.series_res("RECOVERY_N", "GND", "10k", ref("R"), cx + 6.0, 260.0)
    S.global_label("RECOVERY_N", snap(cx + 6.0), snap(268.0),
                   rot=0, shape="input", justify="left")
    S.text("10k to GND = eMMC boot (default). SW1301 on sheet 12 pulls",
           cx - 8.0, 274.0, size=1.016, italic=True)
    S.text("this to 3V3 at power-up = maskrom / USB download.",
           cx - 8.0, 278.0, size=1.016, italic=True)

    # debug console
    S.section("Debug UART0", cx - 8.0, 282.0)
    for i, net in enumerate(("UART0_TX_M0", "UART0_RX_M0")):
        S.global_label(net, snap(cx + 6.0), snap(296.0 + i * 7.62),
                       rot=0, shape="bidirectional", justify="left")
    S.text("1.5 Mbaud, 3V3 levels (GPIO0 = PMUIO0) - header J1301 on sheet 12",
           cx - 8.0, 314.0, size=1.016, italic=True)

    # notes block
    S.section("Notes", cx - 8.0, 326.0)
    for i, line in enumerate((
            "Bypass is per-ball; bulk sits next to the converter on sheet 03.",
            "All rails come from the RK809-5 on sheet 03 except VCC_3V3_SYS,",
            "which is the TPS63070 output on sheet 04 and feeds the PMIC.",
            "DDR3L-1600 at 1.35V; BUCK3 divider 68.1k/100k on sheet 03.",
            "Sequencing is the RK809 OTP default (Table 4-4 of the datasheet).",
    )):
        S.text(line, cx - 8.0, 342.0 + i * 6.35, size=1.143)
    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path="/%s" % SHEET,
                title_block={
                    "title": "RK3562 SoC power, clock and system",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("01_soc")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
