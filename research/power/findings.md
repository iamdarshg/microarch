# RK3562 Power Subsystem — Rail Table, Sequencing and External Components

Research folder: `D:\CodeProjects\small-board\research\power\`
Board context: `D:\CodeProjects\small-board\docs\brief.md` rev 0.1 (25 Nov 2026) — 1S protected Li-ion/LiPo, USB-C 5 V in, 35×40 mm, 8–10 layer HDI, DDR3L-1600 32-bit single rank target.

## Evidence tagging

- `[VERIFIED: <file>, p<page>]` — read directly from a document downloaded into this folder. Page number is the PDF page (1-based) as marked by the `===== PAGE n =====` markers produced by `pdf2txt.py`.
- `[INFERRED]` — derived by me from verified facts (arithmetic, or a design decision that follows from spec limits). Not a quoted vendor value.
- `[UNCONFIRMED]` — plausible but no document in this folder supports it, or the document was unavailable.

**No part number, voltage or price in this file was invented.** Where a document could not be obtained it is stated explicitly (see "Documents NOT obtained").

---

## 0. Downloaded files (all in this folder)

Every document cited below is present. Sizes in bytes; `> 20 KB` check passed for every PDF.

| File | Bytes | Pages | What it is |
|---|---|---|---|
| `Rockchip_RK809-5_LCSC_C2939628.pdf` | 5,092,134 | 125 | **RK809 datasheet Rev 2.3, March 2023** (LCSC C2939628 asset). Covers all RK809 variants; §1.2 + Table 4-4 give RK809-5. |
| `Rockchip_RK809-5_LCSC_C2939628.txt` | 208,689 | — | extracted text |
| `TI_BQ25895_datasheet.pdf` | 2,681,280 | 65 | BQ25895 SLUSC88A (TI original) |
| `TI_BQ25895_datasheet.txt` | 128,525 | — | extracted text |
| `TI_BQ25895_LCSC_C80200.pdf` | 1,812,885 | 67 | BQ25895 (LCSC C80200 asset) |
| `TI_BQ25895_LCSC_C80200.txt` | 132,054 | — | extracted text (primary citation source) |
| `TI_TPS51200_datasheet.pdf` | 1,801,371 | 40 | TPS51200 SLUS812E rev Sep 2025 |
| `TI_TPS51200_datasheet.txt` | 67,905 | — | extracted text (primary citation source) |
| `TI_TPS51200_LCSC_C34771.pdf` | 1,282,412 | 37 | TPS51200 (LCSC C34771 asset) |
| `TI_TPS51200_LCSC_C34771.txt` | 61,824 | — | extracted text |
| `Cellwise_CW2015_LCSC_C881838.pdf` | 1,182,080 | 13 | CW2015CHBD-DS V1.2 |
| `Cellwise_CW2015_LCSC_C881838.txt` | 21,546 | — | extracted text |
| `Maxim_MAX17048_LCSC_C2682616.pdf` | 1,109,267 | 13 | MAX17048/MAX17049 |
| `Maxim_MAX17048_LCSC_C2682616.txt` | 46,816 | — | extracted text |
| `TI_BQ27441_datasheet.pdf` | 684,911 | 28 | BQ27441-G1 SLUSBH1C (TI original) |
| `TI_BQ27441_datasheet.txt` | 57,113 | — | extracted text |
| `TI_BQ27441_LCSC_C473374.pdf` | 1,044,408 | 30 | BQ27441 (LCSC C473374 asset) |
| `TI_BQ27441_LCSC_C473374.txt` | 57,697 | — | extracted text (primary citation source) |
| `Radxa_ROCK2F_v1.01_schematic.pdf` | 1,011,899 | 25 | **REJECTED** — this is an RK3528A board, not RK3562. Kept only as a contrast/rejection artifact. Do not cite for RK3562. |
| `Radxa_ROCK2F_v1.01_schematic.txt` | 55,327 | — | extracted text |

Rockchip reference device trees in `rockchip_dts\` (the substitute authority for the power tree — see §2):

| File | Bytes | Role |
|---|---|---|
| `rk3562-rk809.dtsi` | 5,913 | **RK3562 + RK809 reference PMIC regulator map** (the key document for target 2) |
| `rk3562-evb.dtsi` | 11,800 | consumer bindings (`cpu-supply`, `center-supply`, `mali-supply`, `rknpu-supply`) |
| `rk3562-evb2-ddr4-v10.dtsi` | 10,722 | EVB2 board supplies + `vdd_npu` pwm-regulator |
| `rk3562-evb2-ddr4-v10.dts` | 239 | EVB2 top-level |
| `rk3562-toybrick.dtsi` | 11,724 | Toybrick board supplies |
| `rk3562-test1-ddr3-v10.dtsi` | 9,175 | **DDR3 test board** — closest reference to our DDR3L plan |
| `rk3562-project.dtsi` | 3,893 | project variant (CPU+LOGIC on PWM regulators) |
| `rk3562.dtsi` | 93,778 | SoC-level dtsi (DMC/OPP) |
| `rk817_battery.c` | 109,995 | Rockchip RK809/RK817 fuel-gauge + charger kernel driver (register-field evidence) |

Helpers written: `pdf2txt.py` (pymupdf → text with page markers), `parse_lcsc.py` (LCSC product-page field extractor), `_chk.py`, `_fg2.py`, `_fg3.py`, `_fgparse.py`. Raw HTML in `raw\` (15 LCSC product pages + 3 LCSC search shells).

Folder totals at time of writing: **87 files, 28,863,328 bytes**.

### Documents NOT obtained (state clearly)

1. **No RK3562 vendor EVB schematic PDF was obtained.** Attempts: `opensource.rock-chips.com` does not resolve (DNS "No such host is known"); Forlinx product pages 158/159/182/188 (FET3562J-C SoM, OK3562J-C SBC, FET3562(J)-UP4 SoM, OK3562J-UP4 SBC) publish only product briefs, no schematic; Firefly has no RK3562 product page (t-firefly.com is now a Shopify storefront, `dl.t-firefly.com` does not resolve, `wiki.t-firefly.com/en/ROC-RK3562-PC/` is 404); Luckfox/Armsom/Embedfire/Geniatech contain zero "3562" hits; MYIR search returns no usable link; Radxa's published RK3562-family asset (`dl.radxa.com/rock2/2f/`) is the RK3528A ROCK 2F, wrong SoC. **General web search was unavailable for most of this session** (`web_search` → `DuckDuckGo search failed … fetch failed`; Brave later served its captcha/challenge page; GitHub API hit `API rate limit exceeded`). The RK3562 reference **device tree** from `rockchip-linux/kernel` (develop-6.1) was downloaded instead, and it is arguably a stronger authority than a schematic for *rail→regulator assignment*, though it carries no current numbers and no passive values.
2. **No RK3562 hardware design guide / power-consumption application note.** Consequently per-rail current budgets in §2 are `[INFERRED]` from PMIC capability, not measured or vendor-published.
3. The RK809 datasheet is the **RK809 family** document (Rev 2.3). The RK809-5 column is Table 4-4. The text layer of this PDF has a one-block offset in Chapter 4 (see §1.2 note) — the rows and the caption are on adjacent pages.

---

## 1. RK809-5 PMIC (LCSC C2939628)

### 1.1 Identification, price, stock

- LCSC part **C2939628 = RK809-5** (plain "RK809-5", no A suffix). Stock at time of query: **1821**.
  `[VERIFIED: raw/lcsc_C2939628.html]`
- Price (USD, LCSC qty breaks): **2.4153 @1, 2.0731 @10, 1.8582 @30, 1.4681 @100, 1.3705 @500, 1.3275 @1000**.
  `[VERIFIED: raw/lcsc_C2939628.html]`
- Orderable variants listed in the datasheet: RK809-1, -2, -3, -5, -6, -7, -1A, -5A, -6A. All QFN68 7.0×7.0 mm, 0.35 mm pitch, RoHS, 2000 pcs/reel, 5 reels/box.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p13]`
- **Package/pinout:** QFN68 7.0 mm × 7.0 mm, 0.35 mm pitch.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p8]`

### 1.2 What RK809-5 is, and what it is not

RK809 = 5 buck converters + 9 LDOs + 2 load switches + battery fuel gauge + RTC + audio codec, OTP-programmable power-up/down sequences.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p8]`

- Input range **2.7 V – 5.5 V**; standby current **35 µA**.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p9]`
- Buck section: "four high current synchronous buck converters, which deliver up to 3A, 3A, 1.5A and 1.5A", enhanced COT (ripple-based) control, DVS-capable, **2.5 MHz switching frequency**, short-circuit protection. A fifth peak-current-mode buck delivers max 2.5 A and "is usually used to power LDOs".
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p39 and p8]`
- LDOs: nine channels; LDO3 is the high-PSRR one (75 dB @1 kHz); "the inputs of all LDO regulators could be decrease to 2V for high convert efficiency".
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p8]`

**CRITICAL: the RK809-5 contains NO battery charger.** The feature list has no charger block, and on the typical-application diagram "Power path / Charger" is drawn as an **external** block ahead of the PMIC (`ADP_12V → BUCK 12V-5V → ADP_5V`), not as an RK809 function.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p9 feature list; p11 Fig 1-2]`

⚠ **Naming trap:** the pin table mentions a "charger pump" (CPP/CPN, VCC_SPK_HP: "Power supply for speaker and charger pump", "Positive/negative switching node of the charger pump"). That is the **audio Class-D/headphone charge pump**, not a battery charger. Do not mistake it for a charging function.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19 pin descriptions]`

⚠ **Datasheet internal inconsistency on buck current rating:** §1.2 (p9) rates BUCK1/BUCK2 at **2.5 A max** and lists five bucks, while §4.2.1 (p39) says "four high current synchronous buck converters, which deliver up to **3A, 3A, 1.5A and 1.5A**". I use the **2.5 A / 2.5 A / 1.5 A / 1.5 A** feature-table numbers throughout this document because they are the conservative ones and are the numbers repeated in Table 4-4. Do not design to 3 A without TI/Rockchip confirmation.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p9 vs p39]`

→ Therefore a separate charger/power-path IC (BQ25895, §3) is mandatory for a 1S battery design. The RK809 only *consumes* a 3.3 V (or up to 5.5 V) system rail on VCC1..VCC9.

### 1.3 Channel table — range, max current, default voltage, start-up sequence (RK809-5)

Table 4-4 "RK809-5 Power up/down sequence". **Page note:** rows are on **p34** (text lines 3770–3857), caption on **p35** (line 3862). The PDF text layer is offset by one block in Chapter 4, so a naive read attributes the RK809-5A (Table 4-8, p38) values to the RK809-5. The values below were verified against the block that follows the literal `RK809-5` variant label.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p34 rows / p35 caption]`

| Channel | Output range | Max current | OTP default V | Start-up sequence |
|---|---|---|---|---|
| BUCK1 | 0.5–2.4 V | 2.5 A | 0.9 V | 1 |
| BUCK2 | 0.5–2.4 V | 2.5 A | 0.9 V | 2 |
| BUCK3 | ext. divider **or** 0.5–2.4 V internal | 1.5 A | "x" = divider-set | 3 |
| BUCK4 | 0.5–3.4 V | 1.5 A | 0.5 V | OFF |
| BUCK5 | 1.5–3.6 V | 2.5 A | 1.8 V | 2 |
| LDO1 | 0.6–3.4 V | 400 mA | 0.6 V | OFF |
| LDO2 | 0.6–3.4 V | 400 mA | 0.9 V | 1 |
| LDO3 | 0.6–3.4 V | **100 mA** | 0.9 V | 1 |
| LDO4 | 0.6–3.4 V | 400 mA | 0.6 V | OFF |
| LDO5 | 0.6–3.4 V | 400 mA | 3.3 V | 4 |
| LDO6 | 0.6–3.4 V | 400 mA | 3.3 V | 2 |
| LDO7 | 0.6–3.4 V | 400 mA | 1.8 V | 2 |
| LDO8 | 0.6–3.4 V | 400 mA | 1.8 V | 2 |
| LDO9 | 0.6–3.4 V | 400 mA | 0.6 V | OFF |
| SWOUT1 (Switch1) | — | 2.1 A, Rdson 90 mΩ | 3.3 V | 4 |
| SWOUT2 (Switch2) | — | 2.1 A, Rdson 100 mΩ | 3.3 V | 4 |
| VB_OK (threshold) | 2.8–3.6 V | — | 3.0 V | "x" |

Caption text: "x:BUCK3 voltage determined by external divided resistor; LDO3 start up later than LDO2 for about 200uS", short press PWRON key time is 100 ms.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p35]`

**Do not confuse with RK809-5A** (Table 4-8, p38): the -5A defaults are the same voltages but LDO1/LDO4/LDO9 OFF, BUCK4 0.5 V/OFF — i.e. functionally identical for our rails. If the A variant is ever substituted, re-verify Table 4-8 before freezing the rail table.
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p38]`

### 1.4 I2C address, pins

- **I2C 7-bit address 0x20**: "I2C interface (7bits I2C address is 0x20)".
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p26]`
  Corroborated in hardware: `rk809: pmic@20 { reg = <0x20>; }` on `&i2c0`, INT on gpio0 pin 3, `IRQ_TYPE_LEVEL_LOW`.
  `[VERIFIED: rockchip_dts/rk3562-rk809.dtsi]`
- SCL/SDA need **4.7 kΩ** pull-ups to the PMIC IO rail (the reference diagram shows 4.7 kΩ on SCL and SDA, plus three 10 kΩ in the surrounding network).
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p11 Fig 1-2]`
- Pin-by-pin (all cited from the pin-description table):
  - **PWRON, pin 52**: "Power on key input, active low, **internal 17k resistor pull high to VCC_RTC**". → *No external pull-up needed*, but **VCC_RTC must be alive** for the key to work.
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19]`
  - **RESETB, pin 67**: "Reset pin after power on, active low". Driven high by the PMIC once all rails are up and stable — this is the SoC reset.
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19 and p28–29]`
  - **SLEEP, pin 49**: "Sleep mode control input". Polarity set by 0xF4<5>; sleep can also be entered purely by register (`0xF4<4:3>="01"` + `0xF4<1>="1"`).
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19 and p39]`
  - **CLK32K, pin 68**: "32.768KHz clock output, open drain" — default on, I2C-controllable.
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19, p47]`
  - **XIN pin 50 / XOUT pin 51**: "32.768KHz crystal oscillator input/output".
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19]`
  - **VDC, pin 61**: "If it exceeds 0.55V for the first time, it will start the PMIC (rising edge triggering start). And it is connected to the divider of external power supply generally." → **this is the auto-power-on-when-charger-plugged path.**
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19]`
  - **EXT_EN, pin 60**: "Enable Signal for external high voltage BUCK".
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19]`
  - **VCC_RTC, pin 45**: "Power supply filter"; diagram note "**VCC_RTC must be the highest voltage in the RK809**".
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19, p11]`
  - **BATDIV, pin 56**: "Divided voltage of positive battery" (fuel-gauge voltage sense).
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p19]`
  - **SNSP/SNSN**: battery-current sense pair for the internal fuel gauge.
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p11, p43]`
  - Absolute maximum on the digital/analog pin group (CLK32K, RESETB, SLEEP, SCL, SDA, INT, PWRON, XIN, SOUT, VDC, EXT_EN) **and** on the power group (SWOUTx, SWx, VCC1~9, VCC_RTC, VCC_SPK_HP, LDOx, BATDIV, FBx, VBUCK3, SPKP_OUT, SPKN_OUT): **−0.3 V … +6.5 V**.
    `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p20]`

### 1.5 RTC supply and the 32.768 kHz crystal requirement

- The RK809 has an internal **RC oscillator** as a fallback: "If the external crystal oscillator is not connected, the chip will be driven by the internal RC oscillator. Without external crystal oscillator, the system costs can be saved, but **the RTC and the fuel gauge will be inaccurate**." Internal RC tolerance **±20 %**.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p47 and p26]`
- RTC block: crystal-oscillator buffer + full calendar (s/min/h/day/month/year), alarm wake-up, time calibration, and one open-drain 32.768 kHz output (default on).
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p47]`
- **Verdict for our board: the crystal is mandatory.** Our design uses the RK809's own fuel gauge (§1.7) and RTC for battery state + wake scheduling; ±20 % on the time base makes both unusable. The reference diagram uses a **32.768 kHz crystal with 22 pF + 22 pF** load capacitors.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p11 Fig 1-2]`
- **Gap:** the datasheet does not specify crystal ESR / CL / drive-level limits in the text I extracted. Choose a 32.768 kHz, CL = 12.5 pF or 7 pF tuning-fork part and verify against the 22 pF strapping; exact crystal spec is `[UNCONFIRMED]` from this document.

### 1.6 Recommended external L and C per rail (datasheet reference design)

All from the "RK809 Typical Application Diagram for no battery":
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p11 Fig 1-2]`

| Rail | Input cap | Inductor | Output cap |
|---|---|---|---|
| BUCK1 | 10 µF | 0.47 µH / 4 A | 33 µF |
| BUCK2 | 10 µF | 0.47 µH / 4 A | 33 µF |
| BUCK3 | 10 µF | 0.47 µH / 3 A | 22 µF |
| BUCK4 | 10 µF | 0.47 µH / 3 A | 22 µF |
| BUCK5 | 10 µF | 0.47 µH / 4 A | 33 µF |
| VLDO1, VLDO2, VLDO3, VLDO4, VLDO5, VLDO6, VLDO7, VLDO8, VLDO9 | — | — | 1 µF each (two of them 100 nF) |
| VCC_1P8A, VCC_1P8D | — | — | 1 µF each |
| VCC_RTC | — | — | 2.2 µF (marked "Optional" on the no-battery diagram) |
| CP (charge pump) | — | — | CPP/CPN 2.2 µF, VCC_CPVDD 1 µF |
| SCL / SDA | — | — | 4.7 kΩ pull-ups |

Design-note corroboration and the transient trade-off (p39/p40):
`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p39-40]`
- "For example, the BUCK1: Vout=1V, Vin=4V, **L=0.47uH, Cout=32uF**. Load current transient from 0.01A to 3A, slew 3A/us … the output voltage drop when load current rising edge is about **38mV**."
- "If **decreasing inductance to 0.33uH** and **increasing output capacitance to 44uF**, the load transient response characteristics would be better."
- BUCK1 accuracy at the 1.0 V setting: 0.98 / 1.0 / 1.02 V min/typ/max. `[VERIFIED: p22]`
- Efficiency (Vin 4.2 V, Vout 1 V): 75 % @2 A, 82 % @1 A, 85 % @0.3 A. `[VERIFIED: p26]`

`[INFERRED]` For our board: keep 0.47 µH everywhere (one BOM line, 4 A saturation for the three 2.5 A bucks, 3 A for the two 1.5 A bucks) and size the 0.9 V core rails (BUCK1/BUCK2) at 33 µF + optional 10 µF to reach the 38 mV transient figure. Do **not** drop to 0.33 µH unless a measured transient says so — it costs ripple.

### 1.7 Internal battery fuel gauge (a reason to *not* buy a separate gauge)

- Two ADCs: 16-bit for battery voltage / temperature / USB-SYS sense, plus a separate 16-bit battery-current ADC. Algorithm = OCV table combined with a 32-bit coulomb counter, with IR compensation `OCV = Vbat + i·R`.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p9 (feature list), p43 (§4.3 Battery Gas Gauge)]`
- Current-ADC range **−5.625 … +5.625 A** with a **10 mΩ** sense resistor between SNSP and SNSN ("SNSP/SNSN sense resistor = 10 mOhm"); resolution 16 bits (MSB = sign); accuracy ±0.5 % for |Ibat| > 0.2 A; coulomb-counter accuracy ±1 % for |Ibat| > 0.2 A.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p25 (electrical characteristics)]`
- Wired example (two-battery diagram): **BATDIV divider 140 kΩ / 20 kΩ**, **10 mΩ** pack sense resistor between SNSN and SNSP, 100 nF on BATDIV, "Close to RK809".
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p12 Fig 1-3]`
- Registers: `gas_gauge_BAT_VOL_H` 0x0078, `gas_gauge_BAT_VOL_L` 0x0079, `gas_gauge_BAT_CUR_H` 0x007a; control bits BAT_VOL_ADC_EN / BAT_CUR_ADC_EN apply when GG_EN = 0.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p50 and p83 (register chapters)]`
- Driver exists in Rockchip's tree: `drivers/power/supply/rk817_battery.c` handles rk809/rk817 battery + charger, with `reg_field` definitions incl. `CHRG_CUR_SEL = REG_FIELD(0xE4,0,2)`, `CHRG_VOL_SEL = REG_FIELD(0xE4,4,6)` and charge-current enum 1000/1500/2000/2500/2750/3000/3500/500 mA.
  `[VERIFIED: rockchip_dts/rk817_battery.c]`
  Note: those charger fields belong to the **rk817** which *does* integrate a charger; on RK809 the same IP is present but the power path is external. Treat `0xE4` programming as `[UNCONFIRMED]` for RK809-5 — the RK809-5 datasheet's own register map does not describe a charger.

### 1.8 Power-on thresholds and timing (needed for the sequencing + UVLO design)

`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p21, p28-30]`

- VB_OK threshold: VB_OK_SEL 00 = 2.94/3.0/3.06 V; 10 = 3.332/3.4/3.468 V; 11 = 3.546/3.6/3.654 V.
- **Vuv (undervoltage → PMIC shuts down): 2.7–3.4 V by I2C, typical 2.7 V** (000 = 2.646/2.7/2.754 V; 111 = 3.332/3.4/3.468 V). "if VCCRTC/VCC9 lower than VB_UV threshold (typical 2.7V) for 2mS, the PMIC would be turn off. For safe attention, the buck converter would be shut down immediately when detect VB_UV."
- **Vlo (low battery): 2.8–3.5 V, typical 3.2 V** (000 = 2.744/2.8/2.856; 100 = 3.136/3.2/3.264; 111 = 3.43/3.5/3.57).
- **Vov (overvoltage shutdown): 5.8 / 6.0 / 6.2 V.** "if VCCRTC/VCC9 higher than 6V, the PMIC would be turn off."
- Thermal: TSD 135/140/145 °C or 155/160/165 °C; Twarn 80–120 °C in 4 steps.
- PWRON timing: short press **100 ms or 500 ms** (typ 500 ms); long press **6/8/10/12 s** (typ 6 s).
- Power-up: all channels come up at their default voltages in the OTP sequence with **2 ms intervals between channels**; when done, **RESETB goes high**. `[VERIFIED: p28-29]`
- Auto-on from charger: **VDC plugged in for 140 ms** → PMIC turns on (Fig 4-3). `[VERIFIED: p29]`
- RTC alarm can also power on the PMIC. `[VERIFIED: p29]`
- Power-down: RESETB pulled low first, then **2 ms later** all channels turn off together. `[VERIFIED: p29]`

`[INFERRED]` For a 1S pack, set Vuv ≈ 3.0–3.2 V (protects the cell above the pack protection's own cutoff) and Vlo ≈ 3.4 V so Linux gets a "battery low" interrupt before hard UVLO. Default 2.7 V is too low for a 1S Li-ion and would let the pack protection trip first.

### 1.9 BUCK3 divider math (the only rail whose voltage is set by resistors)

- External-divider reference **Vfb3 = 0.784 / 0.800 / 0.816 V** min/typ/max → `Vout = 0.8 × (1 + Rtop/Rbot)`.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p22]`
- The datasheet's own example divider is **120 kΩ / 82 kΩ**, which gives 0.8 × (1 + 120/82) = **1.97 V** — i.e. that divider is a *generic example*, not an RK3562 value. Do not copy it.
  `[INFERRED from VERIFIED p11 and p22]`
- `[INFERRED]` For **DDR3L VDDQ = 1.35 V**: Rtop/Rbot = 1.35/0.8 − 1 = 0.6875. With Rbot = 100 kΩ (E96), Rtop = 68.1 kΩ → 1.345 V; with Rtop = 69.8 kΩ → 1.358 V. Both sit inside the SoC's DDR3L window 1.283–1.417 V. Choose 68.1 kΩ / 100 kΩ for margin toward the low side.
- BUCK3 is also the rail left **on-in-suspend** in the reference design (`vcc_ddr: DCDC_REG3`, no min/max because it is divider-set, `regulator-on-in-suspend`), so DDR self-refresh survives suspend.
  `[VERIFIED: rockchip_dts/rk3562-rk809.dtsi]`

---

## 2. RK3562 + RK809-5 reference power tree

### 2.1 SoC rail voltage specification (authoritative)

From the RK3562 datasheet, Table 3-1 (absolute maximum) and Table 3-2 (recommended operating conditions), values in V as min / typ / max:
`[VERIFIED: ../rk3562/RK3562_datasheet_LCSC.pdf, p23-24]`

| SoC rail | min | typ | max |
|---|---|---|---|
| VDD_CPU | 0.81 | 0.9 | **1.15** (abs max 1.2) |
| VDD_GPU | 0.81 | 0.9 | 0.99 |
| VDD_NPU | 0.81 | 0.9 | 0.99 |
| VDD_LOGIC / VDD_LOGIC_MEM | 0.81 | 0.9 | 0.99 |
| PMU_VDD_LOGIC_0V9 | 0.81 | 0.9 | 0.99 |
| PMUIO0 | 2.97 | 3.3 | 3.63 |
| VCCIO1..VCCIO6, PMUIO1 | 2.97 / 1.62 | 3.3 / 1.8 | 3.63 / 1.98 |
| DDRPHY_VDDQ — **DDR3L** | **1.283** | **1.35** | **1.417** |
| DDRPHY_VDDQ — DDR3 | 1.425 | 1.5 | 1.575 |
| DDRPHY_VDDQ — DDR4 / LPDDR3 | 0.994 | 1.2 | 1.3 |
| DDRPHY_VDDQ — LPDDR4 / LPDDR4X | 1.0 / 0.54 | 1.1 / 0.6 | 1.21 / 0.66 |
| PMUPLL_AVDD_0V9, SYSPLL_AVDD_0V9, USB_AVDD_0V9, MULTI_PHY_AVDD_0V9, MIPI_*_AVDD_0V9 | 0.81 | 0.9 | 0.99 |
| PMUPLL_AVDD_1V8, SYSPLL_AVDD_1V8, USB_AVDD_1V8, MULTI_PHY_AVDD_1V8, MIPI_*_AVDD_1V8, SARADC_AVDD_1V8, OTP_VCC_1V8 | 1.62 | 1.8 | 1.98 |
| USB_AVDD_3V3 | 2.97 | 3.3 | 3.63 |

Other constraints: OSC input clock typ **24 MHz**; max CPU 2 GHz, GPU 900 MHz, NPU 1 GHz; TA 0…80 °C; Tj max 125 °C; GPIO pull-up/pull-down 16–43 kΩ (so external pull-ups are needed only where a stronger or different rail reference is required); DDR Rtt 20–60 Ω.
`[VERIFIED: ../rk3562/RK3562_datasheet_LCSC.pdf, p23-24 and DC characteristics]`

### 2.2 Rail → regulator assignment (from Rockchip's own reference device tree)

This is the target-2 answer. The RK3562+RK809 reference map is `rk3562-rk809.dtsi`; the SoC consumers are bound in `rk3562-evb.dtsi`.
`[VERIFIED: rockchip_dts/rk3562-rk809.dtsi and rockchip_dts/rk3562-evb.dtsi]`

| PMIC channel | net / regulator name | Init voltage (DTS) | Suspend behaviour |
|---|---|---|---|
| BUCK1 = `DCDC_REG1` | `vdd_logic` | 950 mV (range 500–1350 mV) | off-in-suspend |
| BUCK2 = `DCDC_REG2` | `vdd_cpu` | 1050 mV (range 500–1350 mV) | off-in-suspend |
| BUCK3 = `DCDC_REG3` | `vcc_ddr` | divider-set, no min/max | **on-in-suspend** |
| BUCK4 = `DCDC_REG4` | `vdd_gpu` | 900 mV (range 500–1350 mV) | off-in-suspend |
| BUCK5 = `DCDC_REG5` | `vcc_1v8` | 1800 mV | off-in-suspend |
| LDO1 = `LDO_REG1` | `vcc2v8_dvp` | 2800 mV | off-in-suspend |
| LDO2 = `LDO_REG2` | `vdda_0v9` | 900 mV | off-in-suspend |
| LDO3 = `LDO_REG3` | `vdda0v9_pmu` | 900 mV | **on-in-suspend (900 mV)** |
| LDO4 = `LDO_REG4` | `vccio_acodec` | 3000 mV | off-in-suspend |
| LDO5 = `LDO_REG5` | `vccio_sd` | 1800–3300 mV range | off-in-suspend |
| LDO6 = `LDO_REG6` | `vcc3v3_pmu` | 3300 mV | **on-in-suspend (3300 mV)** |
| LDO7 = `LDO_REG7` | `vcca_1v8` | 1800 mV | off-in-suspend |
| LDO8 = `LDO_REG8` | `vcca1v8_pmu` | 1800 mV | **on-in-suspend (1800 mV)** |
| LDO9 = `LDO_REG9` | `vcc1v8_dvp` | 1800 mV | off-in-suspend |
| SWITCH1 = `SWITCH_REG1` | `vcc_3v3` | 3300 mV | off-in-suspend |
| SWITCH2 = `SWITCH_REG2` | `vcc3v3_sd` | 3300 mV | off-in-suspend |

Consumer bindings that prove the assignment (same file/lines):
- `cpu-supply = <&vdd_cpu>;` — `rk3562-evb.dtsi:137`
- `center-supply = <&vdd_logic>;` — `rk3562-evb.dtsi:149` (this is the DMC/center rail, i.e. VDD_LOGIC + VDD_LOGIC_MEM domain)
- `mali-supply = <&vdd_gpu>;` — `rk3562-evb.dtsi:489`
- `rknpu-supply = <&vdd_npu>;` — `rk3562-evb.dtsi:584`
- `vref-supply = <&vcc_1v8>;` — `rk3562-evb.dtsi:610`
`[VERIFIED: rockchip_dts/rk3562-evb.dtsi]`

All nine PMIC inputs tie to one 3.3 V system rail: `vcc1-supply … vcc9-supply = <&vcc3v3_sys>`; `pmic-reset-func = <0>` (reset the PMIC, not just its registers); pinctrl states cover pmic-sleep / pmic-power-off / pmic-reset for the SLEEP pin wiring; `rockchip,system-power-controller; wakeup-source;`.
`[VERIFIED: rockchip_dts/rk3562-rk809.dtsi]`

Board-level consumers on EVB2 (useful for the same IPC/board nets): `vmmc-supply = <&vcc3v3_sd>` and `vqmmc-supply = <&vccio_sd>` (SD), `phy-supply = <&vcc5v0_usb_host>` (USB2 PHY), `vbus-supply = <&vcc5v0_usb_otg>`, `vpcie3v3-supply = <&vcc3v3_pcie20>`, `power-supply = <&vcc3v3_lcd_n>` (panel).
`[VERIFIED: rockchip_dts/rk3562-evb2-ddr4-v10.dtsi]`

### 2.3 VDD_NPU is NOT a PMIC rail on any RK3562 reference design

This is the most important structural finding for target 2. On every RK3562 reference board, `vdd_npu` is an **external PWM-driven regulator**, not an RK809 output:

```
vdd_npu: vdd-npu {
    compatible = "pwm-regulator";
    pwms = <&pwm6 0 5000 1>;
    regulator-name = "vdd_npu";
    regulator-min-microvolt = <800000>;
    regulator-max-microvolt = <1100000>;
    regulator-init-microvolt = <900000>;
    regulator-always-on;
    regulator-boot-on;
    regulator-settling-time-up-us = <250>;
    pwm-supply = <&vcc5v0_sys>;
    status = "okay";
};
```
`[VERIFIED: rockchip_dts/rk3562-evb2-ddr4-v10.dtsi:141-153; identical block at rk3562-toybrick.dtsi:171-181 and rk3562-test1-ddr3-v10.dtsi:131-141]`

`rk3562-project.dtsi` goes further and puts **VDD_CPU and VDD_LOGIC both** on pwm-regulators too (min 850 mV, max 1350 mV, init 900 mV, `pwm-supply = <&vcc_sys>`), leaving the PMIC for the rest.
`[VERIFIED: rockchip_dts/rk3562-project.dtsi:84-108]`

`[INFERRED]` For our board this is a fork in the road with real BOM/area consequences:
- **Option A (copy the reference):** RK809 BUCK1/2/4 feed VDD_LOGIC/CPU/GPU, and the NPU core gets its own small PWM-controlled buck off 5 V or 3.3 V. This frees 1.5 A of PMIC capacity but adds a converter + inductor + PWM net, and the SoC's NPU OPP table then needs a matching regulator.
- **Option B (PMIC-only, our preference for 35×40 mm):** run VDD_NPU from a PMIC rail. The only free 0.9 V-capable channel with headroom is BUCK5 (2.5 A, 1.5–3.6 V — **cannot go to 0.9 V**) — so in practice VDD_NPU would have to share BUCK4 with VDD_GPU or share BUCK1 (VDD_LOGIC). Sharing is legal only if the NPU core voltage range matches the shared rail (VDD_NPU 0.81–0.99 V vs VDD_GPU 0.81–0.99 V — these **do** match), which makes **VDD_GPU + VDD_NPU on BUCK4** the smallest-area option.
- Either way this must be frozen against the real RK3562 NPU OPP table; the DTS shows the NPU regulator being driven independently, so Option B is a deviation from reference that requires validation. **Flagged as an open question, not a settled decision.**

### 2.4 VCC_DDR / VCC25_DDR — the reference derives a separate 2.5 V rail

Besides `vcc_ddr` (BUCK3), the reference boards declare a **fixed 2.5 V** rail from 3.3 V:
`[VERIFIED: rockchip_dts/rk3562-evb2-ddr4-v10.dtsi:131-139; same at rk3562-test1-ddr3-v10.dtsi:121 and rk3562-toybrick.dtsi:161]`

```
vcc25_ddr: vcc25-ddr {
    compatible = "regulator-fixed";
    regulator-name = "vcc25_ddr";
    regulator-always-on;
    regulator-boot-on;
    regulator-min-microvolt = <2500000>;
    regulator-max-microvolt = <2500000>;
    vin-supply = <&vcc3v3_sys>;
};
```

`[INFERRED]` 2.5 V is the **DDR4 VPP** rail (EVB2 is a DDR4 board); it is not the DDR3L main supply. **For our DDR3L design this 2.5 V rail is not needed** — DDR3L has no VPP requirement. Keep only BUCK3 → 1.35 V VDDQ. Confirm against the memory vendor datasheet before deleting it.

### 2.5 Proposed rail table (the requested deliverable)

Voltages: from the SoC datasheet (§2.1) and the reference DTS init values (§2.2), except the DDR3L rail which is a design choice from the SoC's DDR3L window. **Max current = the regulator's rated capability** (`[VERIFIED]` from the RK809 datasheet); **the "loads" column is `[VERIFIED]` only where a DTS binding names that consumer** — everything else is my `[INFERRED]` mapping onto the RK3562 rail names.

| Rail name | Voltage | Max current | Source device | Loads | Required external L and C |
|---|---|---|---|---|---|
| **VDD_CPU** | 1.05 V init, 0.81–1.15 V dynamic (SoC max 1.15 V) | **2.5 A** | RK809-5 **BUCK2** (`DCDC_REG2`) | SoC `VDD_CPU_1..6` — `cpu-supply` `[VERIFIED DTS]` | L 0.47 µH/4 A; Cin 10 µF; Cout 33 µF |
| **VDD_GPU** | 0.90 V init, 0.81–0.99 V | **1.5 A** | RK809-5 **BUCK4** (`DCDC_REG4`) | SoC `VDD_GPU_1..6` — `mali-supply` `[VERIFIED DTS]` | L 0.47 µH/3 A; Cin 10 µF; Cout 22 µF |
| **VDD_NPU** | 0.90 V, 0.80–1.10 V | see note | **NOT a PMIC rail on the reference.** External `pwm-regulator` off 5 V `[VERIFIED DTS]` | SoC `VDD_NPU_1..5` — `rknpu-supply` `[VERIFIED DTS]` | per external converter, not RK809. `[INFERRED]` BOM-minimal alternative: share BUCK4 with VDD_GPU (same 0.81–0.99 V window) |
| **VDD_LOGIC** (+ VDD_LOGIC_MEM) | 0.95 V init, 0.81–0.99 V | **2.5 A** | RK809-5 **BUCK1** (`DCDC_REG1`) | SoC `VDD_LOGIC_1..6`, `VDD_LOGIC_MEM`; also the DMC/"center" rail — `center-supply` `[VERIFIED DTS]` | L 0.47 µH/4 A; Cin 10 µF; Cout 33 µF |
| **VCC_DDR** (VDDQ) | **1.35 V** for DDR3L (window 1.283–1.417 V) | **1.5 A** | RK809-5 **BUCK3** (`DCDC_REG3`), **external divider set** | SoC `DDRPHY_VDDQ`; DDR3L VDD/VDDQ pins; VTT source via TPS51200 (if fitted) | L 0.47 µH/3 A; Cin 10 µF; Cout 22 µF; divider 68.1 kΩ/100 kΩ `[INFERRED]`; BUCK3 on-in-suspend |
| **VCC_1V8** | 1.80 V | **2.5 A** | RK809-5 **BUCK5** (`DCDC_REG5`) | SoC 1.8 V analog group (PMUPLL/SYSPLL/USB/MULTI_PHY/MIPI 1V8, SARADC_AVDD_1V8, OTP_VCC_1V8); `vref-supply` `[VERIFIED DTS]`; AP6256 and other 1.8 V IO `[INFERRED]` | L 0.47 µH/4 A; Cin 10 µF; Cout 33 µF |
| **VCC_3V3** (VCCIO domain) | 3.30 V | **2.1 A** (Rdson 90 mΩ switch) | RK809-5 **SWITCH1** (`SWITCH_REG1`) | `VCCIO1..VCCIO6` at 3.3 V option, `PMUIO0`, `PMUIO1` `[INFERRED mapping]`; USB_AVDD_3V3 | pass-through FET: no L; 1 µF–10 µF local caps per pin group `[INFERRED]` |
| **VCC3V3_PMU** | 3.30 V | **400 mA** | RK809-5 **LDO6** (`LDO_REG6`), on-in-suspend | `PMUIO0`/`PMUIO1` always-on domain `[INFERRED]` | 1 µF out (datasheet) |
| **VDDA_0V9** | 0.90 V | **400 mA** | RK809-5 **LDO2** (`LDO_REG2`) | `SYSPLL_AVDD_0V9`, `PMUPLL_AVDD_0V9`, `USB_AVDD_0V9`, `MULTI_PHY_AVDD_0V9`, `MIPI_*_AVDD_0V9` `[INFERRED]` | 1 µF out |
| **VDDA0V9_PMU** | 0.90 V | **100 mA** (LDO3) | RK809-5 **LDO3** (`LDO_REG3`), on-in-suspend | `PMU_VDD_LOGIC_0V9` `[INFERRED]` | 1 µF out |
| **VCCA_1V8** | 1.80 V | **400 mA** | RK809-5 **LDO7** (`LDO_REG7`) | 1.8 V analog group `[INFERRED]` | 1 µF out |
| **VCCA1V8_PMU** | 1.80 V | **400 mA** | RK809-5 **LDO8** (`LDO_REG8`), on-in-suspend | PMU 1.8 V domain `[INFERRED]` | 1 µF out |
| **VCC1V8_DVP** | 1.80 V | **400 mA** | RK809-5 **LDO9** (`LDO_REG9`) | camera/DVP 1.8 V `[INFERRED]` | 1 µF out |
| **VCC2V8_DVP** | 2.80 V | **400 mA** | RK809-5 **LDO1** (`LDO_REG1`) | camera/DVP 2.8 V `[INFERRED]` | 1 µF out |
| **VCCIO_ACODEC** | 3.00 V | **400 mA** | RK809-5 **LDO4** (`LDO_REG4`) | RK809 codec analog IO `[INFERRED]` | 1 µF out |
| **VCCIO_SD** | 1.80–3.30 V (switchable) | **400 mA** | RK809-5 **LDO5** (`LDO_REG5`) | SD `vqmmc-supply` `[VERIFIED DTS]` | 1 µF out |
| **VCC3V3_SD** | 3.30 V | **2.1 A** (Rdson 100 mΩ switch) | RK809-5 **SWITCH2** (`SWITCH_REG2`) | SD `vmmc-supply` `[VERIFIED DTS]` | 10 µF local `[INFERRED]` |
| **VCC_RTC** | = highest rail in the PMIC (3.3 V here) | — | from 3.3 V, or a coin cell / supercap for RTC-only | RK809 `VCC_RTC` (pin 45), PWRON pull-up reference, RTC domain | **2.2 µF**; note "VCC_RTC must be the highest voltage in the RK809" |
| **VTT (DDR3L, optional)** | **0.675 V** | ±2 A source/sink (<1 A burst on DDR3L) | **TPS51200** (C34771), VLDOIN = VDDQ = 1.35 V, VIN = 3.3 V | 34 DDR3L address/command/control nets | 3 × 10 µF out (**min 20 µF**), 4.7 µF VIN, 10 µF VLDOIN, 0.1 µF REFOUT, REFIN divider 10 kΩ/10 kΩ, R3 100 kΩ, 1000 pF, 0.1 µF |
| **VBAT / VSYS** | 3.0–4.35 V (1S) | see §3 | **BQ25895** SYS output (NVDC power path) | RK809 VCC1..VCC9 (via 3.3 V stage), TPS51200 VIN, fuel gauge | L 2.2 µH; PMID 40 µF (2.4 A OTG) or 60 µF (3.1 A OTG); SYS 10 µF; BAT 10 µF; VBUS 1 µF; REGN 4.7 µF; BTST 47 nF |

**Sequencing order** — this is the RK809-5 OTP order from Table 4-4 (§1.3), combined with the reference design's suspend behaviour:

1. **seq 1:** BUCK1 (`VDD_LOGIC`, 0.9 V) + LDO2 (`VDDA_0V9`) + **LDO3 (`VDDA0V9_PMU`)** — LDO3 arrives ~200 µs *after* LDO2.
2. **seq 2:** BUCK2 (`VDD_CPU`, 0.9 V) + BUCK5 (`VCC_1V8`) + LDO6 (`VCC3V3_PMU`) + LDO7 (`VCCA_1V8`) + LDO8 (`VCCA1V8_PMU`).
3. **seq 3:** BUCK3 (`VCC_DDR`) — arrives after both 0.9 V logic rails, which is the correct DDR-before/after-core ordering for this SoC family as encoded in the OTP.
4. **seq 4:** LDO5 (`VCCIO_SD`, 3.3 V) + SWOUT1 (`VCC_3V3`) + SWOUT2 (`VCC3V3_SD`).
5. **sequenced OFF by OTP:** BUCK4 (`VDD_GPU`), LDO1 (`VCC2V8_DVP`), LDO4 (`VCCIO_ACODEC`), LDO9 (`VCC1V8_DVP`) — these are brought up under software control after boot, not by the PMIC sequencer.
6. `RESETB` releases **after the last channel is stable** → that is the SoC reset de-assert.
7. Inter-channel interval is **2 ms**; on power-down `RESETB` asserts **2 ms before** the channels fall.

`[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.pdf, p34-35 pills + p28-29 timing]`

**Pre-PMIC order (our 1S addition, not a Rockchip reference):** USB-C VBUS → BQ25895 (power path) → SYS ≈ 3.5–4.5 V → a 3.3 V stage → RK809 `VCC1..VCC9`. `[INFERRED]` Note the RK809 input floor is 2.7 V, so with a 1S pack the PMIC could in principle run straight off SYS; the 3.3 V intermediate stage is what the reference does and what keeps `VCC_RTC` ≤ 6.5 V and VCCIO domains at 3.3 V.

---

## 3. BQ25895 charger / power path (LCSC C80200)

### 3.1 Identification, price, stock

- LCSC **C80200 = BQ25895RTWR**. Stock **6310**. Price USD: **1.7376 @1, 1.4667 @10, 1.2982 @30, 1.1248 @100, 1.0241 @500, 0.9894 @1000**.
  `[VERIFIED: raw/lcsc_C80200.html]`
- Datasheet SLUSC88A, March 2015, revised May 2016. `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1]`

### 3.2 Topology

VBUS (3.9–14 V in) → integrated reverse-block FET → high-side switching buck (HSFET/LSFET) → **SW → 2.2 µH → SYS** with **PMID** as the internal-node bypass and **BAT** through an **11 mΩ BATFET** (up to 9 A). I2C + NVDC power path: SYS regulates to `SYS_MIN` (3.0–3.7 V) while charging, so the system stays alive on a deeply discharged battery. Battery tracks VREG when above SYS_MIN.
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1, p36]`

Key figures: 5 A charge, 1.5 MHz buck, 93 % @2 A / 91 % @3 A; boost 4.5–5.5 V up to **3.1 A**; input current limit 100 mA–3.25 A in 50 mA steps; ±0.5 % V, ±5 % I, ±7.5 % input-I accuracy; 12 µA ship-mode leakage.
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1]`

### 3.3 I2C address and required pull-ups

- **7-bit slave address 0x6A** ("I2C Slave Address: 6AH", i.e. 1101010b + R/W).
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p33]`
- SDA/SCL are open-drain; the datasheet's application circuits carry **10 kΩ** on each of D+/D−/DSEL and a **2.2 kΩ** pull-up on STAT. `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p50]`
- `[INFERRED]` For a shared 4-wire I2C bus with the RK809 (0x20) and a fuel gauge (0x6C/0x62), one set of bus pull-ups is enough — use the RK809 reference's **4.7 kΩ** to the 3.3 V IO rail and do **not** add per-device pull-ups. Device-specific pull-ups are only for STAT (2.2 kΩ, LED or GPIO), ILIM (260 Ω), and D+/D−/DSEL (10 kΩ each) which are *not* I2C.
- INT is open-drain, active low → needs one pull-up, shared with the PMIC INT style.

### 3.4 OTG boost capability

- Boost output **4.5–5.5 V adjustable, up to 3.1 A**, switching 500 kHz–1.5 MHz, enabled by `OTG_CONFIG` (REG03 bit 5, **default = 1**). `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1, p36]`
- Thermal window for boost is set by `BHOT` (REG01 bits 7:6): 00 = 34.75 % default, 01 = 37.75 %, 10 = 31.25 %, 11 = disable; `BCOLD` bit 5 = 77 % default / 80 %.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p34]`
- `VOTG_OVP` pauses boost and sets BOOST_FAULT. `[VERIFIED: p27]`
- `[INFERRED]` 3.1 A is far more than a USB-C 5 V sink at 5 V/1.5 A needs; if OTG is only for a USB-A host port, the 2.4 A figure (40 µF PMID) is the cheaper part, and 60 µF + an NSR10F20NXT5G Schottky is what TI shows for 3.1 A.

### 3.5 NTC thermistor network

- "Connect a negative temperature coefficient thermistor. Program temperature window with a resistor divider from REGN to TS to GND. Charge suspends when either TS pin is out of range. **Recommend 103AT-2 thermistor**."
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1]`
- REGN is the bias rail for the TS divider; REGN needs **4.7 µF (10 V)** ceramic to analog GND, close to the IC.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1]`
- Design equation (Eq. 2) with worked values for the **0…45 °C** Li-ion window and a 103AT: `RTHCOLD = 27.28 kΩ`, `RTHHOT = 4.91 kΩ` → **RT1 = 5.21 kΩ** (REGN→TS), **RT2 = 29.87 kΩ** (TS→GND).
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p24]`
- The Figure 47 application circuit uses the corresponding E96 values **5.23 kΩ** and **30.1 kΩ**.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p50]`
- `[INFERRED]` For our pack: keep TI's 0…45 °C network (5.23 kΩ / 30.1 kΩ) since the cell is a 1S Li-ion with a 0–45 °C charge window; the third 10 kΩ in the Figure 47 net is the 103AT's 25 °C nominal (10 kΩ @25 °C), i.e. the thermistor itself, not a fixed part. **TS must not be left floating** — if the pack NTC is ever absent, fit a fixed 10 kΩ so the pin sits mid-window, or the charger declares an NTC fault and refuses to charge.
- Cold/hot thresholds (percentage of V(REGN)): cold rising 72.75/73.25/73.75 %, cold hysteresis 0.4 %, hot rising 47.75/48.25/48.75 %, cut-off falling 44.25/44.75 %.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p1]`

### 3.6 ILIM / ICHG / VREG calculations

**Input current limit (ILIM pin):**
- `IINMAX = KILIM / RILIM`, with **KILIM = 320 min / 355 typ / 390 max A·Ω**; the device regulates the ILIM pin at **0.8 V**. `EN_ILIM` (REG00 bit 6) **defaults to 1 = enabled**.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p27, p33]`
- "The actual input current limit is the lower value between ILIM setting and register setting (IINLIM). For example, if the register setting is 111111 for 3.25 A, and ILIM has a 260-Ω resistor (KILIM = 390 max.) to ground for 1.5 A, the input current limit is 1.5 A."
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p27]`
- Monitor form: `IIN = (KILIM × VILIM) / (RILIM × 0.8 V)`. Open ILIM → input current limited to zero; shorted ILIM → limit set by register only.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p27]`
- `[INFERRED]` **RILIM = 260 Ω** for a 1.5 A USB-C input budget: with typ KILIM (355) that yields 1.365 A and with min KILIM (320) 1.231 A — a **−18 % tolerance band** the USB PD/BC1.2 negotiation must absorb. Keep the register default 500 mA (`IINLIM = 0001000`) as the power-on floor and raise it in software only after source detection.
- `[INFERRED]` **Do not use ILIM below 500 mA** — "ILIM < 500 mA is not supported on the pin" (p27); use `IINLIM` register steps (50 mA) for anything under 500 mA.

**Charge current (ICHG, REG04):**
- bits 6:0, offset 0 mA, range **0 mA (0000000) – 5056 mA (1001111)**, bit weights **4096 / 2048 / 1024 / 512 / 256 / 128 / 64 mA**, default **2048 mA (0100000)**; `ICHG = 0000000` disables charge; larger codes are clamped.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p37]`
- `[INFERRED]` For our pack: program ICHG to the cell's datasheet 1C or 0.5C number, not to the IC maximum. The IC default of 2048 mA needs a cell rated ≥2 A charge; if the chosen cell is a 1.5 A-max part, set `ICHG` to code **0011100 = 1024 + 512 + 256 = 1792 mA**, or a lower code (each 64 mA step) to match the cell.

**Charge voltage (VREG, REG06):**
- bits 7:2, offset **3.840 V**, range **3.840–4.608 V**, bit weights **512 / 256 / 128 / 64 / 32 / 16 mV**, default **4.208 V (010111)**. `BATLOWV` bit 1: 0 = 2.8 V, 1 = 3.0 V (default). `VRECHG` bit 0: 0 = recharge when Vbat < VREG − 100 mV (default), 1 = −200 mV.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p39]`
- `[INFERRED]` For a 4.2 V 1S Li-ion: `VREG` = 3.840 V + code × 16 mV (code = bits 7:2). Default code 23 (010111) = **4.208 V**, which is 8 mV above a 4.20 V cell — program code 22 (010110) = **4.192 V** instead, or accept 4.208 V only if the cell tolerates 4.2 V + 0.2 %. **For a 4.35 V cell use code 32 (100000) = 3.840 + 32×16 mV = 4.352 V** — exactly TI's Table 29 design value. This must be matched to the actual cell datasheet.
- `BATLOWV` default 3.0 V is fine for 1S Li-ion; leave it.

**Other default-state facts worth knowing:** `CHG_CONFIG` (REG03 bit 4) defaults to **1 = charging enabled**; `SYS_MIN` (REG03 bits 3:1) defaults to 3.5 V, range 3.0–3.7 V.
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p36]`

### 3.7 Required inductor and capacitors — standard application circuit

Figure 47, "bq25895 with D+/D- Interface and 2.4 A Boost Mode Output" (Table 29 design parameters: input 3.9–14 V, input current limit 1.5 A, fast charge current 5000 mA, **VREG 4.352 V**):
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p50]`

| Ref | Value | Note |
|---|---|---|
| VBUS | **1 µF** ceramic | close to IC |
| PMID | **40 µF** | minimum 8.2 µF if OTG unused; 40 µF up to 2.4 A boost; **60 µF up to 3.1 A** (Fig 59, plus an `NSR10F20NXT5G` Schottky) |
| SYS | **10 µF** | system output cap |
| BAT | **10 µF** | close to BAT pin |
| REGN | **4.7 µF, 10 V** | TS-divider bias rail |
| BTST | **47 nF** | bootstrap |
| L (SW→SYS) | **2.2 µH** | saturation current > ICHG + ½ ripple |
| ILIM | **260 Ω** | 1.5 A input limit (see §3.6 tolerance) |
| TS divider | **5.23 kΩ / 30.1 kΩ** + 103AT 10 kΩ NTC | 0–45 °C window |
| D+ / D− / DSEL | **10 kΩ** each | BC1.2 detection |
| STAT | **2.2 kΩ** pull-up | open-drain status |

Datasheet sizing rules:
- Inductor: "Inductor saturation current should be higher than the charging current (ICHG) plus half the ripple current (IRIPPLE)"; ripple "designed in the range of (20–40 %) maximum charging current"; worst case at D ≈ 0.5.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p51]`
- Buck input cap: X7R/X5R, "25 V rating or higher … preferred for up to 14-V input voltage. **8.2-µF capacitance is suggested for typical of 3 A – 5 A charging current.**"
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p51]`
- Layout: inductor input terminal as close as possible to SW; minimise SW copper area; output cap near the inductor and IC; grounds tied to the IC ground.
  `[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p55]`

**⚠ Datasheet inconsistency — must be resolved before freezing the BOM.** §9.2.2.3 (System Output Capacitor) states "To get good loop stability, **1-µH** and minimum of 20-µF output capacitor is recommended", while *both* application circuits (Fig 47 p50 and Fig 59 p54) use **2.2 µH**. Two readings: (a) "1 µH" is an erratum for the minimum inductance, or (b) it is a different operating point. Do not silently pick one — either follow 2.2 µH (matches both reference circuits, the majority of evidence) or ask TI/bench-validate. **Flagged as an open question.**
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p51 vs p50/p54]`

### 3.8 Protections (relevant to the 1S safety design)

TREG 60–120 °C; thermal shutdown with `CHRG_FAULT = 10` + INT; BATOVP clamped at +4 % over VREG; over-discharge turns BATFET off below `VBAT_DPL` and recovery requires VBUS; ACOV stops switching with `CHRG_FAULT = 01`; SYSOVP clamps by stopping; boost `VOTG_OVP` pauses boost with `BOOST_FAULT`. `QON` held low for `tQON_RST` ≈ **15 s** with no input performs a BATFET full system reset.
`[VERIFIED: TI_BQ25895_LCSC_C80200.pdf, p27-28]`

---

## 4. TPS51200 DDR termination (LCSC C34771) — and the VTT verdict

### 4.1 Identification, price, stock

- LCSC **C34771 = TPS51200DRCR**. Stock **48,488**. Price USD: **0.4759 @1, 0.3652 @10, 0.3123 @30, 0.2644 @100, 0.2512 @500, 0.2429 @1000**.
  `[VERIFIED: raw/lcsc_C34771.html]`
- Datasheet SLUS812E (Feb 2008, revised Sep 2025), 40 pp, 10-pin VSON 3.00 × 3.00 mm. `[VERIFIED: TI_TPS51200_datasheet.pdf, p1]`

### 4.2 Required external components

From the "3.3 VIN, DDR3 Configuration" schematic and its BOM (Table 7-1), and the layout/design sections:
`[VERIFIED: TI_TPS51200_datasheet.pdf, p17, p18]`

| Ref | Value | Function |
|---|---|---|
| R1, R2 | **10 kΩ / 10 kΩ** | REFIN divider from VDDQ → VTTREF = VDDQ/2 (works for any VDDQ, so 1.35 V → 0.675 V needs no change) |
| R3 | **100 kΩ** | (shown in the DDR3 BOM) |
| C1, C2, C3 | **3 × 10 µF, 6.3 V** (GRM21BR70J106KE76L) | VTT bulk — **spec minimum is 20 µF total on VO** |
| C4 | **1000 pF** | VOSNS filter |
| C5 | **0.1 µF** | REFOUT to GND (mandatory: "The REFOUT pin can not be open"; total REFOUT capacitance ≤ 0.47 µF) |
| C6 | **4.7 µF, 6.3 V** (GRM21BR60J475KA11L) | VIN decoupling (spec 1–4.7 µF ceramic) |
| C7, C8 | **10 µF, 6.3 V** | VLDOIN / output support ("use one-half of the COUT value for input", i.e. ≥10 µF on VLDOIN) |

Pins: EN (7, tie to `SLP_S3`-equivalent — i.e. to a rail that is high only when DDR should be terminated), VIN (10), VLDOIN (2), VO (3), VOSNS (5, to the positive terminal of the output cap or the load), REFIN (1), REFOUT (6), PGOOD (9, open-drain), GND (8), PGND (4).
`[VERIFIED: TI_TPS51200_datasheet.pdf, p3]`

**For a 1.35 V DDR3L rail:** VLDOIN = VDDQ = 1.35 V (inside the 1.1–3.5 V spec), VIN = 3.3 V, REFIN divider unchanged 10 kΩ/10 kΩ → **VVTT = 0.675 V**. `[INFERRED from VERIFIED p1/p17]`

### 4.3 Is VTT needed for 32-bit single-rank DDR3L at 1600 MT/s?

**Answer: formally yes for the address/command/control group, but the current demand is small enough that a TPS51200-class part (or a resistor-divider termination) is sufficient. Rockchip does not populate a VTT rail on any RK3562 reference design, so this is a board-specific SI decision, not a copied reference block.**

Evidence:
- The SSTL termination mechanism: on a logic high "current flows from VDDQ via the termination resistor to VTT / VTT sinks current"; on a logic low "current flows from VTT via the termination resistor to GND / VTT sources current" — hence a *sink+source* regulator, and JEDEC tolerance `VVTTREF − 40 mV < VVTT < VVTTREF + 40 mV`.
  `[VERIFIED: TI_TPS51200_datasheet.pdf, p13]`
- Table 6-1 for **DDR3 and LOW POWER DDR3 (DDR3L)**:
  - "Termination" = **"On-die termination for data group. VTT termination for address, command and control signals"**
  - "**Only 34 signals (address, command, control) tied to VTT**"
  - "**ODT handles data signals**"
  - "**Less than 1 A of burst current**"
  - compared with first-gen DDR: "Motherboard termination to VTT for all signals" at 2.6–2.9 A bursts.
  `[VERIFIED: TI_TPS51200_datasheet.pdf, p14, Table 6-1]`
- TPS51200 holds **±25 mV over −2 A…+2 A**, well inside JEDEC's ±40 mV, and needs only the 20 µF minimum output bank.
  `[VERIFIED: TI_TPS51200_datasheet.pdf, p13-14]`

**Board-level evidence against a VTT rail:** a grep of every downloaded Rockfish RK3562 DTS for `vtt|VTT|vttref` returns **zero** nodes and **zero** consumers. The only DDR-related rails are `vcc_ddr` (BUCK3) and `vcc25_ddr` (fixed 2.5 V).
`[VERIFIED: rockchip_dts/*.dts* — no match]`

`[INFERRED]` Decision options for our 35×40 mm board:
- **(a) Fit TPS51200.** +$0.48, one VSON-10, ~7 passives, VTT copper for 34 nets. Guarantees JEDEC-compliant termination and is the lowest-risk path for 1600 MT/s on a dense 8–10 layer HDI. **Recommended if the DDR routing has any length/topology risk.**
- **(b) Omit VTT, use resistor-divider termination** (2 resistors per net, ~68 × 40 Ω, or a resistor pack) on the 34 AC/CMD nets — MIPI-style VTT-less designs are common at ≤1600 MT/s on short trace runs. Saves the IC and its cap bank but still draws DC current through the divider, and ODT still handles DQ.
- **(c) Omit VTT entirely.** Only defensible if the memory vendor and a signal-integrity simulation both clear it; **not supported by any evidence in this folder** — mark `[UNCONFIRMED]` if attempted.
→ Needs the DDR SI/stackup decision (open question). Note the RK809 `vcc_ddr` rail must stay **on-in-suspend** for self-refresh regardless of the VTT choice.

---

## 5. Fuel gauge for a 1S Li-ion pack

### 5.1 Candidates with verified LCSC price and stock

All rows parsed from saved LCSC product pages; price in USD at the listed quantity breaks.
`[VERIFIED: raw/lcsc_C881838.html, raw/lcsc_C2682616.html, raw/lcsc_C473374.html, raw/lcsc_C473397.html]`

| LCSC | MPN | Maker | Package | Stock | Price @1 | @10 | @100 | @1000 | I2C addr | Sense resistor |
|---|---|---|---|---|---|---|---|---|---|---|
| **C881838** | **CW2015CHBD** | Cellwise | TDFN-8-EP 2×3 mm | **4,008** | **0.8045** | 0.6608 | 0.5187 | 0.4493 (@3000) | **0x62** | **none** |
| C2682616 | MAX17048G+T10 | Maxim | DFN-8-EP 2×2 mm | **25,611** | 1.9624 | 1.7163 | 1.3859 | 1.1695 | **0x6C** | **none** |
| C473374 | BQ27441DRZR-G1B | TI | SON-12-EP 2.5×4 mm | **720** | 2.8503 | 2.4389 | 1.7763 | 1.6045 | **0x55** ("fixed as 1010101") | **10 mΩ 1 %** |
| C473397 | BQ27441DRZR-G1A | TI | SON-12-EP | **0** | 5.79 | — | — | — | — | — |
| C7497002 | MAX17048X+T10 | Maxim | WLP-8 0.9×1.8 mm | 138 | 3.4486 | — | — | — | 0x6C | none — **reject: stock 138** |

Rejected lookups (these LCSC codes are NOT fuel gauges and must not be cited as such): C54418 → "Page Not Found"; C136333 → JFC0603-1300FS fuse; C415715 → TQP7M9103 RF amp; C3277029 → TA9110K RF amp; C3019113 → CW32F030C8T6 MCU; C213159 → WPM2015-3/TR MOSFET.
`[VERIFIED: raw/lcsc_*.html]`

### 5.2 Device-level facts that decide the pick

**CW2015** (`Cellwise_CW2015_LCSC_C881838.pdf`):
- "**3 % maximum total SOC error**"; 14-bit ΣΔ ADC; "**No Sense Resistor Required**"; no full-to-empty learning cycles; SOC **and** RRT output; Normal 15 µA, Sleep <1 µA. `[VERIFIED: p1, p5]`
- External parts: SCL/SDA **4.7 kΩ**; VDD **1.0 µF**; VCELL series **470 Ω** + **100 nF** to GND; QSTRT to VDD. `[VERIFIED: p2 Fig 1]`
- **I2C address fixed 0x62** (0b1100010); read cmd 0xC5, write 0xC4. `[VERIFIED: p10]`
- No coulomb counter — SOC is an OCV + IR-model estimate ("FastCali"), so it is a *voltage-model* gauge. `[VERIFIED: p7]`
- Sleep entered automatically below 2.5 V battery. `[VERIFIED: p7]`

**MAX17048** (`Maxim_MAX17048_LCSC_C2682616.pdf`):
- ModelGauge; **no sense resistor**, no learn cycles; 3 µA hibernate, 23 µA active. `[VERIFIED: p1, p2]`
- **VDD 2.5–4.5 V**; voltage error **±7.5 mV/cell at 3.6 V**, ±20 mV over temp; resolution 1.25 mV/cell; time-base ±3.5 %. `[VERIFIED: p2]`
- **MAX17048 measures VCELL between VDD and GND → this is the 1S part; MAX17049 (CELL pin, 5–10 V) is the 2S part.** `[VERIFIED: p10]`
- **I2C 0x6C** ("The 7-bit slave address is fixed to 0x6C (write)/0x6D (read)"); **all registers are 16-bit words — 8-bit writes have no effect**. `[VERIFIED: p16, p10]`
- Bypass specified as only **0.1 µF** on VDD. `[VERIFIED: p2]`
- Temperature compensation (RCOMP, TempCoUp/Down) must be done **by the host**, at least once per minute — there is no thermistor input. `[VERIFIED: p8]`

**BQ27441** (`TI_BQ27441_LCSC_C473374.pdf`):
- Impedance Track, reports mAh + % + mV, state-of-health; 400 kHz I2C. `[VERIFIED: p1]`
- **I2C 7-bit address 0x55** ("The 7-bit device address (ADDR) … is fixed as 1010101"; write byte 0xAA, read byte 0xAB). `[VERIFIED: p13]`
- **Requires an external 10 mΩ 1 % high-side shunt** between SRP and SRN, Kelvin-sensed, pre-calibrated for it; "No calibration is required". `[VERIFIED: p4]`
- Support parts: BAT pin **1 µF**; VDD (1.8 V LDO out) **0.47 µF**; BIN **10 kΩ pulldown** (embedded battery) or 1.8 MΩ pull-up (removable pack); GPOUT **10 kΩ pull-up** (must not float); SDA/SCL **10 kΩ** pull-ups. `[VERIFIED: p4]`
- Stock 720 at C473374; the G1A variant is **stock 0**. `[VERIFIED: raw/lcsc_C473397.html]`

### 5.3 Pick and justification

**PICK: CW2015CHBD, LCSC C881838 — $0.8045 @1 (≈ ₹76 at ₹95/USD), stock 4,008, TDFN-8 2×3 mm, I2C 0x62.**

Why:
1. **Cheapest by a wide margin** — 0.80 vs 1.96 (MAX17048) vs 2.85 (BQ27441) at qty 1. Meets the brief's ₹150 fuel-gauge budget line with room for passives.
2. **No sense resistor.** That removes a 10 mΩ 1 % part, its Kelvin routing, and its IR drop — which matters on a 35×40 mm board carrying multi-amp charge current. (The BQ27441 *requires* the shunt.)
3. **Small package (2×3 mm TDFN) and ~6 passives**, all specified (4.7 kΩ ×2, 1 µF, 470 Ω, 100 nF).
4. **1S-native**: VDD 2.5–4.5 V matches a 1S pack with no divider; the MAX17048 is also 1S-native and would be the fallback if CW2015 stock evaporates.
5. **3 % total SOC error is adequate** for a device that shows a battery icon and does graceful shutdown — not for coulomb-accurate runtime prediction, which nothing at this price does well anyway.

**But: do not buy it yet.** The RK809-5 already contains a 16-bit voltage + 16-bit current fuel gauge with a 32-bit coulomb counter (§1.7) — strictly better instrumentation than the CW2015, and the RK809 exposes it over the I2C bus we already have. The only cost is the **10 mΩ** shunt and the **140 kΩ/20 kΩ** BATDIV divider plus a 100 nF cap.
`[INFERRED from VERIFIED Rockchip_RK809-5_LCSC_C2939628.pdf, p12, p43]`

`[INFERRED]` **Recommendation: use the RK809-5 internal gauge as the primary battery instrument (free, already on the bus, has a real coulomb counter), and keep the CW2015 as a documented fallback only if the RK809 gauge's accuracy proves inadequate in bring-up.** Reasons to keep the CW2015 design-in ready: (a) Rockchip's internal gauge needs per-cell OCV table calibration in the OTP/DT, which is a real integration task; (b) it needs a 10 mΩ shunt on the main current path, which is a layout/thermal cost; (c) if the pack is field-swappable, an external gauge on the pack side survives pack changes, whereas the RK809 gauge sees the pack only through its own shunt. **This is a proposal, not a locked decision** — flag for the lead.

---

## 6. Open questions (must be closed before freezing the schematic)

1. **No RK3562 vendor EVB schematic or hardware design guide obtained** (§0). The rail *assignment* is solid (Rockchip DTS), but per-rail **current budgets are INFERRED from PMIC capability**, not measured. Release gate 2 in the brief explicitly requires the design guide — this remains a blocker for the rail table sign-off, not for the topology.
2. **VDD_NPU sourcing is unresolved** (§2.3). Reference = external PWM regulator; PMIC-only alternative = share BUCK4 with VDD_GPU (matching 0.81–0.99 V windows). Needs a decision plus the RK3562 NPU OPP table.
3. **VTT (TPS51200) fit/no-fit** (§4.3). No Rockchip reference populates it; DDR3L formally needs it for 34 AC/CMD nets at <1 A burst. Needs a DDR SI/stackup decision.
4. **BQ25895 inductor: 2.2 µH (both app circuits) vs "1-µH" (p51 §9.2.2.3 text).** Datasheet internal inconsistency; resolve by bench or TI confirmation.
5. **Actual cell specification** (capacity, max charge current, 4.20 V vs 4.35 V, NTC β) is not in the brief. This sets `ICHG` and `VREG` codes and the TS divider — all currently at TI defaults.
6. **RK809 crystal spec** (ESR, CL, drive level) is not in the extracted datasheet text; the 22 pF/22 pF values are the reference but the crystal itself is unchosen.
7. **BQ27441 I2C address** (0x55) is now confirmed from its own datasheet (p13); the earlier `[UNCONFIRMED]` tag is resolved.
8. **Buck-boost necessity** (brief requirement): the RK809 input floor is 2.7 V and a 1S pack ends at ~3.0 V, so the PMIC can run directly off SYS in principle — but the reference runs a 3.3 V intermediate. Whether a buck-boost stage is needed from min battery to max charge voltage was **not answered by any document obtained here**; it depends on the 3.3 V stage's dropout at 3.0 V battery, which is a design calculation, not a datasheet value.
9. **`vcc25_ddr` (2.5 V) deletion** for DDR3L: inferred to be DDR4 VPP-only; confirm against the chosen memory vendor datasheet before removing.
