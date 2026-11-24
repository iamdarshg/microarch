# RK3562 hardware facts for schematic capture
Compiled 2026-11-25. Every line carries exactly one tag:
`[VERIFIED: <file>, p<page>|§<section>]` = read directly out of that document;
`[INFERRED]` = derived by my own computation/reading of images, not stated in text;
`[UNCONFIRMED]` = claimed somewhere but not corroborated, or outright unobtainable.

Document short-names used in tags:
- `DS21` = RK3562_datasheet_V2.1_rockchip_fr.pdf (Rev 2.1, 2025-09-24/30)
- `DS12` = RK3562_datasheet_LCSC.pdf (Rev 1.2, from LCSC C29779896)
- `TRM1` = RK3562_TRM_V1.0_Part1.pdf (V1.0, chapters 1–~30 front half)
- `TRM2` = RK3562_TRM_V1.0_Part2.pdf
- `PIN` = ds_pinlist_layout.txt (layout-mode text extraction of DS21 p18–22, Table 2-1)
- `TOPEET-DB` = topeet_iTOP3562_devboard_spec.pdf ; `TOPEET-SOM` = topeet_iTOP3562_SOM_spec.pdf
- `FLX-C` = Forlinx OK3562J-C User Hardware Manual (HTML, de-tagged)
- `FLX-UP4` = Forlinx OK3562J-UP4 User Hardware Manual (HTML, de-tagged)
- `TL-SCH` = ccagoni/RK3562 Altium project TL3562-EVM-A1.1 (sheet `P05_BOOT_SET_KEY_LED_SPI_ADC.SchDoc`, string extraction)
- `TL-PWR` = same project, `P02_BLOCK_DIAGRAM_POWER_TREE.SchDoc`
- `TL-SEQ` = embedded bitmap `raw/previews/P02_img1.png` inside TL-PWR (read visually)
- `RKBIN` = rkbin doc/release/RK3562_EN.md + bin/rk35 directory listing

---

## 1. Package and ball map

- Package is FCCSP478L, body 13.9 mm x 13.9 mm, ball size 0.3 mm, ball pitch "0.5mm&0.65mm". [VERIFIED: DS21, p13 §1.2.13]
- 478 balls total. [VERIFIED: DS21, p15 §2.1 Order Information: "RK3562 RoHS FCCSP478L 1190pcs"]
- Two pitch zones, and the drawing gives them separate symbols: **e1 = 0.50 mm BASIC** (fine zone) and **e2 = 0.65 mm BASIC** (coarse zone). [VERIFIED: DS21, p17 §2.3 Fig.2-5 package dimension table]
- Ball-field span D1 = 13.00 mm BASIC, E1 = 13.00 mm BASIC; body D = E = 13.80/13.90/14.00 min/nom/max; overall height A = 0.795/0.87/0.947 mm; standoff A1 = 0.16/0.21/0.26 mm; ball diameter b = 0.25/0.30/0.35 mm; coplanarity aaa 0.15, bbb 0.10, ddd 0.08. All MILLIMETER MIN/NOM/MAX. [VERIFIED: DS21, p17 §2.3 Fig.2-5]
- The ball grid is drawn as **two overlapping arrays**: an outer array numbered 1..27 across with row letters A..AG, and an inner 15-wide array numbered 1..15 with rows labelled **1A..1P** (i.e. the fine-pitch balls carry a leading `1` in their designator, e.g. `1P12`, `1L3`). Callout on the drawing: "478X⌀b". Pin-1 corner is top-right. [VERIFIED: DS21, p16 §2.3 Fig.2-3 package bottom view — read from rendered page image, the figure is image-only]
- Ball count per zone: **206** fine-pitch designators (`1A1`…`1P15`) and **264** coarse designators (`A1`…`AG27`) are recoverable from the pin-list text, total 470 of the nominal 478; the missing 8 are rows the text extractor wraps. [INFERRED: my regex census over PIN, tallied against the 478 nominal from DS21 p15]
- Occupied fine-pitch rows and their ball counts: 1A 15, 1B 15, 1C 14, 1D 14, 1E 15, 1F 13, 1G 15, 1H 15, 1J 15, 1K 15, 1L 15, 1M 15, 1N 15, 1P 15 (there is no 1I row). [INFERRED: census over PIN]
- Depopulated fine-pitch balls, confirmed absent from the pin list: **1C8, 1D5, 1F6, 1F8**. [INFERRED: census over PIN]
- Occupied coarse rows and counts: B 27, C 27, AC 27, AE 27, AF 27, AG 23, AA 6, AB 5, AD 6, D 5, E 6, F 4, G 6, H 5, J 5, K 5, L 5, M 6, N 5, P 5, Q 2, R 5, T 5, U 5, V 5, W 5, Y 5. (Q row has only 2 balls; the widest rows are the outer columns.) [INFERRED: census over PIN]
- **Land pattern / escape recommendation: does not exist in the public documents.** Searches for "land pattern", "escape", "NSMD", "SMD pad", "recommended land", "reflow" over DS21 and TRM1 return zero hits ("stencil" hits only the display-transparency blurb). You must derive the pad geometry from Fig.2-5 yourself. [VERIFIED: DS21 + TRM1, §grep-absence]
- MSL3, lead finish / ball material SnAgCu. [VERIFIED: DS21, p17 §2.4 and §2.5]
- Top marking: line 1 part number, then internal control code, die lot, `YYWW` date code, sub-lot. [VERIFIED: DS21, p15 §2.2]

## 2. DRAM interface (this is the biggest schematic decision)

- Supported DRAM families, datasheet wording: "Compatible with JEDEC standards DDR3-2133/DDR3L-2133/LPDDR3-2133/DDR4-2666/LPDDR4-2666/LPDDR4X-2666". [VERIFIED: DS21, p7 §1.2.3]
- Same list in the TRM, worded "Support DDR3/DDR3L/DDR4/LPDDR3/LPDDR4" — the TRM list omits LPDDR4X, the datasheet includes it. [VERIFIED: TRM1, p760 §13.1]
- **Max data width = 32 bits.** Datasheet: "Support 32bits data width, 2 ranks (chip selects), total addressing space is 8GB(max) for DDR3/DDR3L/DDR4". [VERIFIED: DS21, p7 §1.2.3]
- TRM adds that narrower buses are legal: "Support 32-bit, 16-bit, 8-bit DDR data bus width". So 16-bit (single x16 die pair) and 8-bit are documented modes, 32-bit is the ceiling. [VERIFIED: TRM1, p760 §13.1]
- **Max ranks: 2 for DDR3/DDR3L/DDR4, 4 for LPDDR3/LPDDR4/LPDDR4X.** Datasheet: "Support 32bits data width, 4 ranks (chip selects) … for LPDDR3/LPDDR4/LPDDR4X"; TRM: "Support up to 4 ranks for LPDDR3/LPDDR4 and up to 2 ranks for DDR3/DDR4". [VERIFIED: DS21, p7 §1.2.3; TRM1, p760 §13.1]
- **Max total capacity 8 GB.** [VERIFIED: DS21, p7 §1.2.3; TRM1, p760 "Support up to 8GB capacity"]
- Max density per rank is therefore 8 GB / (ranks): 4 GB/rank for a 2-rank DDR3L/DDR4 build, 2 GB/rank for a 4-rank LPDDR4 build. [INFERRED: arithmetic on the two documented limits above]
- Burst: "Support DDR burst8 for DDR3/DDR3L/DDR4/LPDDR3 and burst16 for LPDDR4". [VERIFIED: TRM1, p760 §13.1]
- Bank/bank-group: "Support up to 64-bank (including bank group)"; "Support up to 20-type address mapping". [VERIFIED: TRM1, p760 §13.1]
- Training present in hardware: "Support RX DQS gate training, write leveling training, write training and read training"; "Support command bus training for LPDDR3/LPDDR4". [VERIFIED: TRM1, p760 §13.1]
- Asymmetric builds allowed: "Support inconsistent DDR capacity within a rank". [VERIFIED: TRM1, p760 §13.1]
- DDRPHY_VDDQ must track the DRAM type — exact windows (min/typ/max): DDR3 1.425/1.5/1.575 V; DDR3L 1.283/1.35/1.417 V; LPDDR3 0.994/1.2/1.3 V; DDR4 0.994/1.2/1.3 V; LPDDR4 1.0/1.1/1.21 V; LPDDR4X 0.54/0.6/0.66 V. [VERIFIED: DS21, p24 Table 3-2]
- DDRPHY_VDDQ absolute max 1.65 V. [VERIFIED: DS21, p23 Table 3-1]
- DDR VREF is generated on-chip and brought out: **DDR_VREFOUT is ball 1C9**; **DDR_RZQ is ball 1D4**. [VERIFIED: PIN]
- VDDQ is split across ten balls that must all be fed: **DDRPHY_VDDQ_1..6 = 1E3, 1E5, 1D6, 1E7, 1E9, 1D11**; **DDRPHY_VDDQL_1..4 = 1E4, 1E6, 1E8, 1E10** (the `L` set is the separate low-voltage/termination-adjacent supply). [VERIFIED: PIN]
- DDR speed bins that Rockchip actually ships DDR init binaries for, from the rkbin `bin/rk35` directory (v1.10 family): 1560, 1392, 1332, 1056, 920 MHz, plus dedicated eye-scan builds `rk3562_ddr_1332MHz_D3_LP3_eyescan_v1.10.bin` and `rk3562_ddr_1332MHz_D4_LP4_4x_eyescan_v1.10.bin`. The naming `{D3_LP3, D4_LP4_4x}` splits DDR3/LPDDR3 tuning from DDR4/LPDDR4/LPDDR4X tuning. [VERIFIED: RKBIN, bin/rk35 listing]
  → So at the datasheet's 2133 MT/s DDR3L claim, the shipped 1560 MHz DDR clock corresponds to DDR3L-1600-class operation in the common case; treating DDR3L-1600 as the safe design point is [INFERRED] from the available bins, not a datasheet statement.
- rkbin release note v1.10 (2026-05-22) verbatim: "Support single channel LPDDR4/LPDDR4X drams." and "Support LPDDR3 with 4cs cs0/cs1 row > cs2/cs3 row." [VERIFIED: RKBIN, doc/release/RK3562_EN.md §v1.10]
- rkbin v1.09 (2025-12-03) fixed "Support 4rank cs0/2_row > cs1/3_row LPDDR4" and "2cs 64 bit LPDDR4 compatibility" — note the reference to a **64-bit LPDDR4** configuration in the bin's bug list, which is wider than the 32-bit datasheet maximum and is not a supported board configuration. [VERIFIED: RKBIN §v1.09] / [UNCONFIRMED] as a usable width.
- DDR4 support was added late: rkbin v1.06 (2024-08-13) "Add DDR4 support." [VERIFIED: RKBIN §rk3562_ddr_1056MHz_ultra_v1.06.bin]
- **No document obtained states an explicit list of supported DRAM part organizations** (e.g. "x16 4Gb 2CS"). The only organization-adjacent statements are the width/rank/capacity envelope above plus the rkbin changelog lines. Treat specific x8/x16 die counts as needing vendor (Rockchip/Micron/ Samsung) DDR validation-list confirmation. [UNCONFIRMED]

## 3. Complete power rail list

All nominal windows below are the datasheet recommended operating conditions, MIN/TYP/MAX. [VERIFIED: DS21, p23–24 Tables 3-1 & 3-2]

Core / logic:
- **VDD_CPU** 0.81 / 0.9 / 1.15 V (abs max 1.2). Balls VDD_CPU_1..6 = 1G8, 1H6, 1H7, 1H8, 1J6, 1J7.
- **VDD_GPU** 0.81 / 0.9 / 0.99 V (abs max 1.2). Balls VDD_GPU_1..6 = 1E12, 1F11, 1F12, 1F13, 1G11, 1G12.
- **VDD_NPU** 0.81 / 0.9 / 0.99 V (abs max 1.2). Balls VDD_NPU_1..5 = 1G3, 1G4, 1G5, 1H3, 1H4.
- **VDD_LOGIC** 0.81 / 0.9 / 0.99 V (abs max 0.99). Balls VDD_LOGIC_1..6 = 1G10, 1H10, 1J10, 1J11, 1J12, 1K10; plus **VDD_LOGIC_MEM = 1H11** on the same 0.9 V window.
- **PMU_VDD_LOGIC_0V9** 0.81 / 0.9 / 0.99 V, ball **1M11**. This is the always-on PMU logic rail and is a *separate* rail from VDD_LOGIC. [VERIFIED: DS21 p24 + PIN]
- Ball map for the above four bulk rails. [VERIFIED: PIN]

Always-on / PMU IO:
- **PMUIO0** 2.97 / 3.3 / 3.63 V — **3.3 V only, no 1.8 V option**, ball 1L12. [VERIFIED: DS21, p24 Table 3-2 + PIN]
- **PMUIO1** is in the flexible group (1.8 or 3.3 V), ball 1L11. [VERIFIED: DS21 p24 + PIN]

Flexible digital IO — the datasheet names the group verbatim: "VCCIO1, VCCIO2, VCCIO3, VCCIO4, VCCIO5, VCCIO6, PMUIO1", each either 2.97/3.3/3.63 V **or** 1.62/1.8/1.98 V. [VERIFIED: DS21, p24 Table 3-2]
- Balls: **VCCIO1 = 1L3, VCCIO2 = 1F14, VCCIO3 = 1G15, VCCIO4 = 1H14, VCCIO5 = 1K3, VCCIO6_1 = 1M4, VCCIO6_2 = 1L5**. Note VCCIO6 is two balls. [VERIFIED: PIN]
- The SoC can read back which of the two voltages is present on VCCIO2/3/4: PMU_GRF `poc_vccio2_vd` / `poc_vccio3_vd` / `poc_vccio4_vd` are documented as "VCCIO<n> hardware voltage status", encoding `1'b0: 1.8V, 1'b1: 3.3V`; matching `poc_vccio2_iddq` / `poc_vccio3_iddq` / `poc_vccio4_iddq` controls exist. [VERIFIED: TRM1, p306 §PMU_GRF]
- Clock/reset domains confirm the grouping is real: **vccio156** covers GPIO3, GPIO4, SARADC, I2C-bus bridge, IOC and apb2asb; **vccio234** covers the IOC block (`pclk_ioc_vccio234`, `presetn_ioc_vccio234`). [VERIFIED: TRM1, §2.3 CRU domain tables]
- Partial per-bank assignment that IS documented: VCCIO3 feeds at least `sdmmc_cdata2` / `sdmmc_cdata3` via `VCCIO3GPIO1b5` / `VCCIO3GPIO1b6` (named in the SDMMC0 pinmux rows). [VERIFIED: TRM1, p1262]
- **Complete per-bank VCCIO→GPIO assignment is NOT published in any document obtained.** The datasheet's pin list gives the ball per VCCIO but never says which GPIO bank each one powers; the TRM only gives the three clock/reset domains above. You need Rockchip's Hardware Design Guide (see §9) or the IO-domain table from a vendor SOM schematic. [UNCONFIRMED]

PLL / analog:
- **PMUPLL_AVDD_0V9** = 1M13 (0.81/0.9/0.99); **PMUPLL_AVDD_1V8** = 1L13 (1.62/1.8/1.98). [VERIFIED: DS21 p24 + PIN]
- **SYSPLL_AVDD_0V9** = 1M10; **SYSPLL_AVDD_1V8** = 1G1. [VERIFIED: DS21 p24 + PIN]
- **SARADC0_AVDD_1V8** = 1E14; **SARADC1_AVDD_1V8** = 1K2. [VERIFIED: DS21 p24 + PIN]
- **OTP_VCC_1V8** = 1E15. [VERIFIED: DS21 p24 + PIN]

USB PHY:
- **USB_AVDD_0V9** = 1L14; **USB_AVDD_1V8** = 1M15; **USB_AVDD_3V3** = 1M14. Three separate rails per the datasheet, absolute max 3.63 V on the 3V3 one. [VERIFIED: DS21 p23–24 + PIN]

USB3 / PCIe combo PHY:
- **MULTI_PHY_AVDD_0V9** = 1K14; **MULTI_PHY_AVDD_1V8** = 1K15. [VERIFIED: DS21 p24 + PIN]

MIPI / LVDS:
- **MIPI_CSI_RX0_AVDD_0V9** = 1L8, **_1V8** = 1M8.
- **MIPI_CSI_RX1_AVDD_0V9** = 1L6, **_1V8** = 1M7.
- **MIPI_DSI_TX/LVDS_TX_AVDD_0V9** = 1M9, **_1V8** = 1N9. (DSI and LVDS share one analog rail pair — they are the same PHY.) [VERIFIED: DS21 p24 + PIN]

DDR:
- DDRPHY_VDDQ 1..6 and DDRPHY_VDDQL 1..4, windows per §2 above. [VERIFIED: DS21 p24; PIN]

RTC / battery:
- **There is no RTC/VBAT pin on this SoC.** A grep for `BAT|RTC|VBAT` over the entire pin list returns nothing, and the full power-ball inventory contains no battery-backed rail. RTC retention is done with an external I2C RTC chip on the board. [VERIFIED: PIN, exhaustive power-ball inventory]
- Vendor boards confirm the practice: Forlinx puts an RX8010SJ on I2C1 with a CR2032; the topeet SOM exposes a `VCC_BAT 1.8V RTC 供电` connector pin. [VERIFIED: FLX-C §3.5.7; TOPEET-DB pin table row 14]

32 kHz:
- The only 32.768 kHz access on the SoC is the **CLK_32K_IN / CLK0_32K_OUT / PCIE20_BUTTONRSTN pin, ball AF21**. [VERIFIED: PIN]
- The PMU can instead synthesise 32 kHz from the internal PVTM: PMU0CRU `PMU0CRU_IO32K_EXIST` (offset 0x0298) selects source `2'b01 = xin_osc1_32k`, `2'b10 = clk_pvtm_32k`; there is a `grf_32k_deviation` field (default 10) and a 32k-loss detector `grf_rst_the_32k_detect`. [VERIFIED: TRM1, p87/p92 §PMU0CRU]
- Vendor SOMs populate a physical 32.768 kHz part: Forlinx spec table row "RTC clock — 32.768 — KHz". [VERIFIED: FLX-C spec table]
- The datasheet contains **no** mention of 32.768 kHz at all (grep for `32.768`/`32768` → zero hits), so a 32 kHz crystal is a board choice, not a datasheet mandate. [VERIFIED: DS21, grep-absence]

24 MHz:
- One 24 MHz crystal/oscillator is mandatory: "One oscillator with 24MHz clock input"; Table 3-2 "OSC input clock frequency NA 24 NA MHz". [VERIFIED: DS21, p7 §1.2.3 and p24 Table 3-2]
- Balls **OSC_SOC_XIN = AG25, OSC_SOC_XOUT = AF25**. [VERIFIED: PIN]
- The reset stretch is derived from it — `npor_out2chip_pulse_width` is documented as "Multiplied with XIN_OSC", so the 24 MHz oscillator must be running before nPOR can release. [VERIFIED: TRM1, p214 §CRU]

Voltage/power domain architecture (drives the PMIC channel count):
- "Support 5 separate voltage domains" (VD_PMU, VD_CORE, VD_GPU, VD_NPU, VD_LOGIC) and "Support 13 separate power domains, which can be power up/down by software". [VERIFIED: DS21, p7 §1.2.3]
- VD_CORE contains PD_CPU_0..PD_CPU_3, ALIVE, BIU_CPU, L2, DAPLITE, PVTPLL_CORE; VD_PMU contains PD_PMU1 and ALIVE (ALIVE holds PMU0_CRU, GPIO0, XIN24M_OSC, PMU_GRF/SGRF/IOC, DDR_FAIL_SAFE); VD_GPU = PD_GPU (Mali + PVTPLL); VD_NPU = PD_NPU; VD_LOGIC holds PD_VI, PD_VO, PD_RGA, PD_VDPU, PD_VEPU, PD_PHP (USB3OTG/PCIE), PD_DDR, PD_BUS, PD_PERI, TOP. [VERIFIED: TRM1, p162–164 §3.3 Table 3-1]
- **GPU IP name conflicts between the two Rockchip documents**: TRM Table 3-1 says "MALI-G57 MP6", the datasheet says Mali-G52 1-Core-2EE. Both are official; the datasheet is newer, so use Mali-G52 for datasheet text and flag the conflict if it matters. [VERIFIED: DS21 §1.2.7 vs TRM1 p162]
- Power-down ordering is constrained in silicon: "PD_RGA should be powered off before PD_VO and PD_VEPU should be powered off before PD_VI. PD_RGA should be powered on after PD_VO and PD_VEPU should be powered on after PD_VI." [VERIFIED: TRM1, p207 §3.6.2]
- Dedicated PMU control IOs exist for PMIC-less designs: 4 IOs `pwr_sleep_0..3` mapped onto PWR_CTRL0/TSADC_SHUT_M1/GPIO0_A2_d, PWR_CTRL1/GPIO0_A3_u, PCIE20_CLKREQN_M0/GPIO0_A6_d, PWM3_M0/GPIO0_A7_d, with IOMUX encodings given (`PMU_IOC_GPIO0A_IOMUX_SEL_L[11:8]=1` etc.). [VERIFIED: TRM1, §3.6.3]
- **PWR_CTRL0 and TSADC_SHUT_M1 are the same ball (AF23)** — power-off command and thermal-shutdown output share a pin, so the PMIC wiring has to account for both. [VERIFIED: PIN, row `OTP_VCC_1V8 1E15 | PWR_CTRL0/TSADC_SHUT_M1/GPIO0_A2_d AF23`]

## 4. Power-on sequence and reset

- **Reset sources** documented: "NPOR: External power on reset", `soc_wdt_rstn`, `soc_tsadc_rstn`, `softrstn_req` (CRU_SOFTRST_CON), `glb_srstn_1` (CRU_GLB_SRST_FST = 0xfdb9), `glb_srstn_2` (CRU_GLB_SRST_SND = 0xeca8). [VERIFIED: TRM1, p19 Fig.2-2]
- **nPOR pin = ball 1P12**, active-low. [VERIFIED: PIN, row `nPOR 1P12`; DS21 p21]
- On a real board nPOR is pulled up to 3.3 V: the Tronlong EVB ties it as net `1P12/RESETn/PU/3V3`. [VERIFIED: TL-SCH]
- Do not hang capacitance on the reset net — Forlinx wording: "SoM power reset, low level effective. Do not add additional capacitive load to this pin, so as not to affect the SoM normal startup." [VERIFIED: FLX-UP4]
- **Measured/annotated power-up order** from the Tronlong TL3562 EVB power-sequence diagram, read top-to-bottom: VDD_12V_MAIN rises first, then VDD_3V3_SOM, then VDD_3V3_SOM_OUT, then one simultaneous group (VDD_1V8_MAIN, VDD_3V3_MAIN, VDD_3V3_PCIE, VDD_5V_MAIN, VDD_3V3_4G), and finally `1P12/RESETn/PU/3V3` releases. The annotated interval from time-origin to reset release is **216 ms**. [INFERRED: read from `raw/previews/P02_img1.png`, the embedded bitmap inside TL-PWR; the figure is an image, not text]
- PMIC interaction: that board uses **RK809-5** at I2C0 address 0x20 (7-bit; the sheet annotates it `0100 000x`), with nets RK809_PWRON and RK809_BLK. [VERIFIED: TL-PWR + TL-SCH]
- PMIC control is by I2C plus dedicated signals; a minimal-cost design can use the 4 `pwr_sleep`/PWR_CTRL IOs instead (see §3). [INFERRED: TRM1 §3.6.3 lists those IOs as the PMU's power-management IO]
- System-level reset/boot flow is driven by boot ROM, not by straps (see §5). [VERIFIED: TRM1, p12–13 §1.2]

## 5. Boot mode and straps

- Boot media supported, verbatim from the TRM: "Serial Nor Flash, 1bit or 4bits data width(device layout in FSPI IO)"; "Serial Nand Flash, 1bit data width(device layout in FSPI IO)"; "eMMC Interface, 8bits data width"; "SDMMC Card, 4bits data width"; plus "Support system code download by USB OTG". [VERIFIED: TRM1, p12 §1.2]
- **Boot priority is a fixed scan, not a strap.** TRM Fig.1-1 flow: CPU starts at 0xFFFF0000 in BootRom → check ID BLOCK of external SPI Nand → if bad check external eMMC → if bad check external SPI Nor → if bad check external SDMMC card → if all fail, initialise USB and wait for download. [VERIFIED: TRM1, p13 Fig.1-1 — decoded from the flow text]
- The Tronlong schematic states the same thing in a note, verbatim: "Check the startup program from eMMC FLASH, SD Card, and USB PORT~1in sequence, and start from the first device that has a startup~1program, no BOOT SET configuration is required". [VERIFIED: TL-SCH, note text]
- Forlinx states it for their SoM: "The device OK3562-C determines the boot method by measuring the voltage at the SARADC0_BOOT pin. The SoM is already configured for this circuit, with the default boot priority as follows: FSPI, eMMC, TF Card, and then USB." [VERIFIED: FLX-C §3.5.4]
- **Maskrom / force-USB-loader strap = ball D26, pin name SARADC0_BOOT.** Forlinx: "When the signal is grounded, the startup card enters the Maskrom download mode." [VERIFIED: FLX-C function-control table; corroborated by TL-SCH cross-sheet net `D26/SARADC0_BOOT/Maskrom`]
- **Recovery strap = ball F26, pin name SARADC0_IN1.** Forlinx: "When the signal is grounded, the startup card enters the Recovery download mode." [VERIFIED: FLX-C; corroborated by TL-SCH net `F26/SARADC0_IN1/KEY/RECOVERY`]
- **Default pull state of the maskrom strap: pulled up on the SOM, so the SoC boots normally and only a button-to-GND forces maskrom.** Forlinx: "The SARADC0_IN1_KEY/RECOVERY on the SoM is pulled up to 1.8V through a 10K resistor." (the maskrom pin is treated identically on that SoM — the board shorts it to GND through a key). [VERIFIED: FLX-C §3.5.3 for the 1.8 V/10 kΩ statement; the 10 kΩ on SARADC0_BOOT itself is [INFERRED]]
- Both boot ADC pins have **no GPIO function** and are therefore the only two pins whose reset pull state is NOT defined by a GPIO suffix — the pin list shows `VCCIO6_2 1L5 | SARADC0_BOOT D26` with no `_u/_d/_z` designator, so the pull is entirely board-defined. [VERIFIED: PIN]
- Forlinx note: "SARADC0_BOOT and SARADC0_IN1 are related to system startup. It is not recommended to use them as general ADC. The maximum number of ADC available to users is 14". [VERIFIED: FLX-C §5]
- Other vendor straps: on the Forlinx OK3562J-UP4 SOM the signals `BOOT0/BOOT1` and `POR_B` are simply **NC** — further evidence that no boot strap is required. [VERIFIED: FLX-UP4 function-control pin list]
- **GPIO reset pull states ARE documented**, via the `_u` / `_d` / `_z` suffix on every GPIO pin name, which I cross-validated against the TRM IOC pull registers: TRM encodes 2 bits per pin as `2'b00: Z(Normal operation); 2'b01: Weak 1(pull-up); 2'b10: Weak 0(pull-down); 2'b11: Reserved`. My parser compared 15 pull registers against 95 suffixed GPIO pins: **94 match, 1 differs only in case** (`GPIO0_A1` `_z` vs register value Z, both = high-Z). ⇒ `_u` = pulled up at reset, `_d` = pulled down at reset, `_z` = high-Z at reset. [VERIFIED: TRM1, p362–366 pull-register encoding + my cross-check script `_pullcheck.py`]
- Suffix census over the pin list: **76 `_d`, 18 `_u`, 1 `_z`** (the single `_z` is TSADC_SHUT_M0/GPIO0_A1). [INFERRED: census over PIN]
- Pull-register reset values, for anyone modelling the boot state: GPIO0A_P 0x0000A962, GPIO0B_P 0x0000AAAA, GPIO0C_P 0x0000AAAA, GPIO0D_P 0x00000005, GPIO1A_P 0x00005555, GPIO1B_P 0x00005569, GPIO1C_P 0x0000AAAA, GPIO1D_P 0x0000AAAA, GPIO2A_P 0x0000000A, GPIO3A/B/C/D_P 0x0000AAAA, GPIO4A_P 0x0000AAAA, GPIO4B_P 0x0000AAAA. [VERIFIED: TRM1, pp270/303/309/342/362–366]

## 6. Interfaces and pinmux availability

Counts are from the datasheet feature list; ball-level pinmux is in DS21 Table 2-1 (p18–22) and TRM2 chapters 15–28.

- **GPIO: "GPIO x108"** claimed in the block diagram, but the pin list carries only **97 unique GPIO designators** across 5 banks: GPIO0 = 22, GPIO1 = 30, GPIO2 = 2, GPIO3 = 27, GPIO4 = 16. GPIO2 has just two balls. Design against the 97 figure and treat 108 as a marketing/mux-inclusive count. [VERIFIED: DS21, p14 block diagram; INFERRED: census over PIN]
- **eMMC 8-bit**: EMMC_CLK, EMMC_CMD, EMMC_D0..D7, EMMC_STRB all present as dedicated balls. Spec 4.41/4.51/5.0/5.1, 1/4/8-bit, up to HS200 and HS400, CMD Queue. [VERIFIED: PIN; DS21 p7 §1.2.3]
- **SD/SDMMC**: two hosts reach the balls — SDMMC0 (CLK, CMD, D0..D3, DETN, PWREN) and SDMMC1 (CLK, CMD, D0..D3, DETN, PWREN). SD 3.0 / MMC 4.51, 4-bit only. [VERIFIED: PIN; DS21 p7]
- **SDIO 3.0**: 4-bit, one SDIO host (separate from the two SDMMC hosts above per the datasheet connectivity list). [VERIFIED: DS21, p12 §1.2.12]
- **FSPI (SPI-NOR/NAND boot flash)**: FSPI_CLK, FSPI_CSN0, FSPI_CSN1, FSPI_D0..D3; 1/2/4-bit, 2 chip selects. [VERIFIED: PIN; DS21 p7]
- **USB2.0**: "Support one USB2.0 Host" plus a USB2.0 OTG path that is shared with the USB3 combo. Balls include USB30_OTG0_VBUSDET = 1P14 and USB30_OTG0_ID = 1P15. [VERIFIED: DS21 p12; PIN]
- **USB3.0 / PCIe2.1 are mutually exclusive** — one Multi-PHY: "Support multi-PHY with one PCIe2.1 and one USB3.0 controller / support one of the following interfaces: USB3.0 Host, PCIe2.1"; USB3.0 modes are Static device / Static xHCI host / OTG A- and B-device via ID pin; PCIe is 1 lane, RC-only, 2.5 and 5.0 Gbps. Choose one at schematic time. [VERIFIED: DS21, p12 §1.2.12]
- **MIPI CSI**: 2 RX controllers; "2 MIPI CSI RX interfaces, with each up to 4 data lanes, 2.5Gbps maximum data rate per lane"; the two interfaces can be 2x4-lane or 4x2-lane. Balls MIPI_CSI_RX0_CLK0/1P/N, RX0_D0..D3, RX1_CLK0/1P/N, RX1_D0..D3. [VERIFIED: DS21 p10; PIN]
- **MIPI DSI**: 1 channel, 4 data lanes, 1.2 Gbps/lane, up to 2048x1080@60. Balls MIPI_DSI_TX_CLKP/N and D0..D3P/N — **the same balls are also LVDS_TX** (TIA/EIA-644-A, RGB888/666, up to 800x1280@60). DSI and LVDS are one shared PHY: pick one. [VERIFIED: DS21 p11; PIN]
- **RGB/LCD**: 1 RGB output up to 2048x1080@60, RGB888, ≤150 MHz; plus BT.1120 up to 1080P and BT.656 up to 576P. [VERIFIED: DS21 p11]
- **Ethernet**: one **GMAC 10/100/1000 with RGMII**, plus one **MAC 10/100 with RMII** — i.e. two Ethernet controllers total, or one GbE + one Fast Ethernet. [VERIFIED: DS21, p12 §1.2.12]
- **I2C**: 6 masters, 7- and 10-bit addressing, 100 kbit/s standard / 400 kbit/s fast. [VERIFIED: DS21, p13]
- **SPI**: 3 controllers, 2 chip selects each, master and slave. [VERIFIED: DS21, p12–13]
- **UART**: 10 interfaces, up to 4 Mbit/s, auto-flow-control on all but UART0. [VERIFIED: DS21, p13]
- **I2S/SAI**: 3 SAI controllers; SAI0/SAI1 have up to 4 TX + 4 RX lanes, SAI2 has 1 TX + 1 RX; 8..32 bit, up to 192 kHz. [VERIFIED: DS21 p11]
- **PDM**: present as a separate audio block (PDM_TX/RX in the clock tree); SPDIF 8-channel TX. [VERIFIED: TRM1 clock-domain list; DS21 p11]
- **PWM**: 16 channels, PWM0..PWM15, 32-bit counter; PWM3/7/11/15 optimised for IR. [VERIFIED: DS21, p13]
- **CAN**: 2 CAN buses, ISO 11898-1-2003, up to 8-byte data frame, up to 1 Mbit/s. Note the datasheet only added CAN info in Rev 1.2/2.0, and the TRM Part1 chapter list has no CAN chapter — the TRM only shows CAN0 at 0xFF600000 (64 KB), CAN1 at 0xFF610000 (64 KB), IRQ 96/97 and pinmux `24 can0_rx`, `25 can0_tx`, `32 can1_rx`, `33 can1_tx`, with CAN1 sharing uart5 TX. So CAN is real but thinly documented. [VERIFIED: DS21 p13; TRM1 §address map + interrupt table + pinmux table]
- **ADC**: SARADC 10-bit, up to 1 MS/s, 16 single-ended channels; TSADC 2 sensors, -20..120 °C, 5 °C resolution, 50 kS/s. Two SARADC controllers: SARADC0 balls include IN1 (F26), IN4 (D25) and the BOOT pin; SARADC1 balls include IN5 (1L2). [VERIFIED: DS21 p13–14; PIN]
- **OTP** 8 Kbit (7 Kbit secure). [VERIFIED: DS21, p14]
- **Internal SRAM 64 KB, BootROM 32 KB**, per the block diagram. [VERIFIED: DS21, p14]
- Boot ROM remap is controlled by `PMU_SGRF_SOC_CON1[7:6]`: `2'b01` = BootRom inaccessible / PMU_SRAM at 0xFFFF0000, `2'b10` = SYSTEM_SRAM there; default `00` = BootRom (36 KB) at 0xFFFF0000 with PMU_SRAM (8 KB) at 0xFE490000 and SYSTEM_SRAM (64 KB) at 0xFE480000. [VERIFIED: TRM1, p10 Table 1-2 + §1.1]

## 7. DDR routing / length-matching rules

- **Rockchip publishes no board-level DDR length-match numbers in any public document I could obtain.** Searches for "board delay", "PCB delay", "guideline", "trace length matching" over TRM Part1 return zero hits; "layout" occurs only in the FSPI phrase "device layout in FSPI IO". [VERIFIED: TRM1, grep-absence]
- What the silicon does instead: the DDR PHY carries per-bit de-skew for CMD/CA/CS per rank, per-bit A0..A9 skew for LPDDR3, TX/RX per-bit de-skew bypass, `reg_pbit_deskew_offset_for_lpddr4`, `reg_cmd_perbit_skew_bp`, `reg_ca_perbit_skew_update`, and min/max per-bit skew pass readbacks for channel A/B ranks 0..3. Combined with "RX DQS gate training, write leveling training, write training and read training" and "command bus training for LPDDR3/LPDDR4", skew is compensated by training rather than by a published PCB rule. [VERIFIED: TRM1, p760 §13.1 + DDR PHY register descriptions]
- The datasheet's only board-related statement: "Compensation for board delays and variable latencies through programmable pipelines" and "Programmable output and ODT impedance with dynamic PVT compensation". [VERIFIED: DS21, p7 §1.2.3]
- The Tronlong EVB Altium project contains **no Length or MatchedLengths design rule at all** — the rule census shows Clearance, SupplyNets, RoomDefinition, FanoutControl, DiffPairsRouting, RoutingVias, RoutingTopology, RoutingCorners, Width, PlaneConnect, PlaneClearance, PolygonConnect, HoleSize, HoleToHoleClearance, LayerPairs, SolderMaskExpansion, SilkToSilk/SilkToSolderMask/SilkToBoardRegion clearances, ShortCircuit, UnRoutedNet, NetAntennae, MinimumSolderMaskSliver, PasteMaskExpansion, Height, ComponentClearance, RoutingPriority, RoutingLayers, Fabrication/Assembly testpoints, UnpouredPolygon — and nothing about length. [INFERRED: rule-kind census over PCB1.PcbDoc]
- The only diff-pair numbers in that project are generic board defaults — MIN/MAX/PREF gap 10 mil, track 15 mil, MAXUNCOUPLEDLENGTH 500 mil, vias 28 mil hole / 50 mil width — **not** Rockchip DDR guidance. Do not quote them as such. [INFERRED: PCB1.PcbDoc rule values]
- Do not invent byte-lane grouping / DQS-DQ skew / CK-CA topology numbers. Get them from the RK3562 Hardware Design Guide (customer-gated, §9) or copy a validated SOM layout. [UNCONFIRMED]

## 8. LCSC listing C29779896

Source: the LCSC product page JSON embedded in `raw/lcsc_C29779896.html`. Prices in USD.

- Exact MPN string: **`RK3562`** (Rockchip's own part number is the MPN; `C29779896` is the LCSC code). Brand `Rockchip`. [VERIFIED: LCSC C29779896 product JSON]
- Packaging: `encapStandard` = **`FCCSP-478L(13.9x13.9)`**; `productUnit` = `Piece`; `minPacketUnit` = **`Tray`**; `minPacketNumber` = **119** (matches the datasheet's 1190 pcs/reel ÷ 10 trays); `isReel` = false. [VERIFIED: LCSC JSON]
- Price breaks (qty → unit / extended): **1 → $11.9818 / $11.98**; **10 → $10.0454 / $100.45**; **30 → $9.0004 / $270.01**; **119 → $8.1255 / $966.93**. `split` = 1, i.e. single-piece orders allowed. [VERIFIED: LCSC JSON `productPriceList`]
- Stock: **90 pieces**, all `shipImmediately`, domestic and overseas both 90. `isEnvironment` true, `isHot` false, `isPreSale` false. [VERIFIED: LCSC JSON]
- MSL: **MSL3** — not in the LCSC JSON; from the datasheet. Ball material SnAgCu. [VERIFIED: DS21, p17 §2.4/§2.5]
- Note: the LCSC-hosted `datasheet.lcsc.com/lcsc/2410121502_...pdf` URL from the brief serves an **HTML shell** (9,406 bytes), not a PDF. The real PDF is at the `pdfUrl` in the page JSON: `https://datasheet.lcsc.com/datasheet/pdf/631b736d160f857bbd98c28e6e858066.pdf` (served 1,924,915 bytes, `%PDF` header verified). [VERIFIED: my download + magic-byte check]

## 9. Documents that could NOT be obtained (and why)

- **RK3562 Hardware Design Guide / 硬件设计指南**: not on any public Rockchip channel. `rock-chips.com/a/en/download/BriefDatasheet/` lists only RK3576/RK3588/RK3568 brief datasheets; `/TechnicalReferenceManual/`, `/HardwareDesignGuide/`, `/ApplicationNote/`, `/UserManual/`, `/Software/` all 404. `rockchip.fr` carries only datasheets + the two TRM volumes (no design guide, no schematic). Forlinx references their own "OK3562J-UP4 Design Guide" but that page 404s and the doc is customer-portal only. 21ic/csdn copies are credit- or login-walled. [failure modes recorded]
- **RK3562 EVB / reference schematic PDF**: not published. 21ic download pages are paywalled behind credits/login; Tronlong's product page has no direct file links (registration-gated). What I obtained instead: the full **Altium source** of the Tronlong TL3562-EVM-A1.1 (github.com/ccagoni/RK3562), i.e. the real schematic sheets, plus all 20 decoded sheet previews and the embedded power-tree and power-sequence bitmaps. That is arguably better than a PDF.
- **Official Rockchip DDR routing/length numbers and land pattern**: see §1 and §7 — they do not exist in any document I could reach.
- **Complete per-bank VCCIO→GPIO map**: see §3. Not published.
- **Explicit list of supported DRAM part organizations**: see §2. Not published; only width/rank/capacity envelope + rkbin changelog hints.

## 10. Design-relevant collisions to resolve before drawing

1. USB3.0 and PCIe2.1 share one Multi-PHY — mutually exclusive.
2. MIPI DSI and LVDS share the same TX balls and the same AVDD rail pair — mutually exclusive.
3. PMUIO0 is 3.3 V only; PMUIO1 and VCCIO1..6 are per-domain 1.8 or 3.3 V.
4. PWR_CTRL0 and TSADC_SHUT_M1 are the same ball (AF23).
5. No RTC/VBAT ball — battery backup must be an external I2C RTC.
6. SARADC0_BOOT (D26) and SARADC0_IN1 (F26) are boot straps with no GPIO function and no documented internal pull; only 14 SARADC channels remain usable.
7. DDR3L-1600 is the safe DDR3 design point per shipped rkbin bins, though the datasheet claims DDR3-2133.
8. 216 ms from power-rail rise to nPOR release on the reference EVB — plan the PMIC PGOOD sequencing accordingly.
