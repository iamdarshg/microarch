"""One-shot: place RK3562 unit 11 (SYS) on sheet 01 and drive the DSI rails.

WHY unit 11 had to go on sheet 01: its 52 pins are the clock tree, the PMIC I2C
bus, the BT UART, the boot straps and the ADC -- exactly the "system" content
this sheet exists for. Leaving it unplaced is what produced the seven orphan
nets (`CLK_32K_IN`, `OSC_SOC_XIN/XOUT`, `SARADC0_BOOT`, `nPOR`) plus two rails
nothing drove.

WHY the overrides: the datasheet calls the PMIC bus `I2C0_SCL`, but sheet 03 has
already named that net `PMIC_SCL`. A label is a net name, so the two sheets only
connect if they agree. The same applies to the BT UART (`UART1_*` here, `BT_UART_*`
on sheet 06) and the recovery strap.

WHY the DSI/CSI analog links: `MIPI_DSI_AVDD_0V9` / `_1V8` are filtered taps of
the PMIC's 0.9 V and 1.8 V analog LDOs in every Rockchip reference schematic, not
separate regulators. Showing that as a 0R on this sheet is both the truth and
what stops the rails from being two lonely decoupling caps.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''    # ---- bypass banks -----------------------------------------------------
    banks, yend = rail_grid(S)'''
NEW = '''    # ---- analog rail taps ------------------------------------------------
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
    banks, yend = rail_grid(S)'''
assert s.count(OLD) == 1, "rail_grid anchor changed"
s = s.replace(OLD, NEW)

# Place unit 11 under the bypass banks, and wire it with explicit net names.
OLD2 = '''    # ---- 24 MHz reference ------------------------------------------------'''
NEW2 = '''    # ---- unit 11: system, clocks, control buses ---------------------------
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
    # Recovery strap: the EVB pulls SARADC0_IN1 up, and grounding it with the
    # button forces the boot ROM into USB download mode.
    S.series_res("RECOVERY_N", "GND", "10k", ref("R"), 300.0, 396.0)
    S.text("hold to force maskrom/USB download (SARADC0_IN1)",
           300.0, 404.0, size=1.016, italic=True)

    # ---- 24 MHz reference ------------------------------------------------'''
assert s.count(OLD2) == 1, "crystal anchor changed"
s = s.replace(OLD2, NEW2)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: sheet 01 unit 11 + analog taps")
