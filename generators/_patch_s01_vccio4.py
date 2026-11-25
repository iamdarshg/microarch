"""One-shot: correct the VCCIO domain source table from TRM pin-level evidence.

EVIDENCE. Mining `research/rk3562/RK3562_TRM_V1.0_Part1.txt` +
`_Part2.txt` for the (unique) per-pin domain spelling `VCCIO<n>GPIO<b><pin>`
gives the bank->domain map Rockchip never publishes as a table:

    VCCIO1 -> GPIO3_A1..B1        (I2S0 / PDM / I2S1 group)
    VCCIO3 -> GPIO1_B5, GPIO1_B6  (N25/N26 = SDMMC0_D2/D3, "GPIO1_B5_u")
    VCCIO4 -> GPIO1_C1..C7, D0..D6  (SDMMC1_D0..D3/CLK/CMD/DETN/PWREN = Wi-Fi)
    VCCIO5 -> GPIO3_B2..C1
    VCCIO6 -> GPIO3_C5..D6, GPIO4_A1, GPIO4_B6
    VCCIO2 -> no GPIO ball at all (GMAC/GbE bank, unused on this board)

CONSEQUENCES, all of which are silent failures if wrong:
  * eMMC is GPIO1_A0..A7 / B0..B2 -> **VCCIO3**, and every Rockchip DTS sets
    `sdhci { mmc-hs400-1_8v }` -> VCCIO3 = 1.8 V. (Already right.)
  * Wi-Fi SDIO is GPIO1_C1..C7 -> **VCCIO4**, and AP6256 needs
    VDDIO == host IO voltage and only reaches SDR104 at 1.8 V
    (`research/wireless/findings.md` §1.4, §1.10 item 12) -> **VCCIO4 = 1.8 V**.
    This was 3.3 V before this patch.
  * I2S0 (PDM_CLK0_M0/SDO0 on GPIO3_A6/A5) drives the MAX98357A, whose input
    thresholds reference its own VDD = 3.3 V -> VCCIO1 = 3.3 V.
  * VCCIO2/5/6 -> 3.3 V (VCCIO2 unreachable, 5/6 only spare GPIO).

Also fixes the stale note "VCCIO1 = GPIO2/GPIO3 IO": TRM lists no GPIO2 pins
under any VCCIO.
"""
import io

P = "generators/sheet_01_soc.py"
s = io.open(P, encoding="utf-8").read()

OLD = '''            ("VCCIO1", "VCC_3V3", "GPIO2/GPIO3 IO"),
            ("VCCIO2", "VCC_3V3", "IO domain"),
            ("VCCIO3", "VCC_1V8", "GPIO1: eMMC HS400 + SDIO at 1.8V"),
            ("VCCIO4", "VCC_3V3", "IO domain"),
            ("VCCIO5", "VCC_3V3", "GPIO4 IO"),
            ("VCCIO6", "VCC_3V3", "GPIO4 IO"))):'''
NEW = '''            ("VCCIO1", "VCC_3V3", "GPIO3: I2S0/PDM to 3V3 logic"),
            ("VCCIO2", "VCC_3V3", "no GPIO ball - GMAC bank, unused"),
            ("VCCIO3", "VCC_1V8", "GPIO1_A/B: eMMC HS400"),
            ("VCCIO4", "VCC_1V8", "GPIO1_C/D: Wi-Fi SDIO SDR104"),
            ("VCCIO5", "VCC_3V3", "GPIO3_B/C spare"),
            ("VCCIO6", "VCC_3V3", "GPIO3_C/D, GPIO4 spare"))):'''
assert s.count(OLD) == 1, s.count(OLD)
s = s.replace(OLD, NEW)

# Replace the two stale note lines with the evidence-backed note.
OLD2 = '''    S.text("VCCIO3 <- VCC_1V8 is TRM-verified (GPIO1 bank = eMMC HS400 + SDIO). "
           "Others by", 40.0, 38.0, size=1.016, italic=True)
    S.text("peripheral voltage; check poc_vccio<n>_vd "
           "(0=1.8V, 1=3.3V) at bring-up.", 40.0, 41.0, size=1.016, italic=True)'''
NEW2 = '''    S.text("Domain->bank map is TRM-verified (per-pin 'VCCIOnGPIOx' spellings): "
           "VCCIO3=GPIO1_A/B", 40.0, 38.0, size=1.016, italic=True)
    S.text("(eMMC HS400), VCCIO4=GPIO1_C/D (Wi-Fi SDIO), VCCIO1=GPIO3_A/B "
           "(I2S0/PDM). Both 1V8 domains MUST", 40.0, 41.0, size=1.016, italic=True)
    S.text("stay 1V8 or HS400/SDR104 degrade silently. 0R links make each domain "
           "a BOM option; verify", 40.0, 44.0, size=1.016, italic=True)
    S.text("with poc_vccio<n>_vd (0=1.8V, 1=3.3V) at bring-up.",
           40.0, 47.0, size=1.016, italic=True)'''
assert s.count(OLD2) == 1, s.count(OLD2)
s = s.replace(OLD2, NEW2)

# The old explanatory comment is superseded; rewrite it to match.
OLD3 = '''    # Each VCCIO domain is fed from a chosen rail through a 0 R. That keeps the
    # domain a BOM-selectable option: the TRM publishes no GPIO-bank -> VCCIO
    # table, only the poc_vccio<n>_vd status bits, so an unverified choice must
    # be changeable without touching layout. VCCIO3 is the one that IS pinned
    # down: TRM p1261 calls the SDMMC0 data balls "VCCIO3GPIO1b5/b6", and eMMC
    # lives on GPIO1_A*, so VCCIO3 carries the HS400 eMMC interface at 1.8 V.'''
NEW3 = '''    # Each VCCIO domain is fed from a chosen rail through a 0 R, so the voltage
    # is a BOM option rather than a layout change. The domain->bank map below is
    # NOT published as a table by Rockchip; it was recovered from the TRM's
    # per-pin spellings ("VCCIO3GPIO1b5", "VCCIO4GPIO1c6", "VCCIO1GPIO3a4", ...),
    # which are unambiguous because a bank can straddle two domains:
    #   VCCIO1=GPIO3_A1..B1, VCCIO3=GPIO1_B5/B6, VCCIO4=GPIO1_C1..D6,
    #   VCCIO5=GPIO3_B2..C1, VCCIO6=GPIO3_C5..D6+GPIO4_A1/B6, VCCIO2=none.
    # Only the two 1.8 V domains are electrically forced -- eMMC HS400
    # (`mmc-hs400-1_8v` in every Rockchip DTS) on VCCIO3, and Wi-Fi SDIO SDR104
    # (AP6256 requires VDDIO == host IO voltage) on VCCIO4.'''
assert s.count(OLD3) == 1, s.count(OLD3)
s = s.replace(OLD3, NEW3)

io.open(P, "w", encoding="utf-8").write(s)
print("patched: VCCIO4 -> VCC_1V8, notes rewritten from TRM evidence")