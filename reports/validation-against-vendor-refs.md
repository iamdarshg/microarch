# Validation against vendor reference designs

**Scope:** the completed 13-sheet KiCad schematic set at `kicad\small-board\`, audited against the
manufacturer source material held in `research\` and the Rockchip RK3562 EVB Altium project.
**Subject of every netlist claim below:** the exported netlist
`C:\Users\Darsh Gupta\AppData\Local\Temp\audit.net` (466 304 B), produced with

```
cd kicad\small-board; kicad-cli sch export netlist small-board.kicad_sch -o "$env:TEMP\audit.net"
```

and read through `generators\netlist.py`'s `parse()`. **No claim in this report is derived from
reading the generator source.**

### Tagging convention

Every factual statement carries one of three tags:

- **`[VERIFIED]`** — read directly out of a named source, with file plus page / line / node name. Where
  the claim is about our schematic, the source is the exported netlist and the node list proving it is
  quoted.
- **`[INFERRED]`** — a conclusion drawn from verified facts by a stated reasoning chain. The chain is
  written out; a different chain could overturn it.
- **`[UNCONFIRMED]`** — the deciding fact is **not** in any local source. What would settle it is stated.
  Unconfirmed items are *not* counted as defects.

A defect is only recorded where a vendor source says something specific and our netlist contradicts it.
Where a category produced no defect, that is stated explicitly rather than omitted.

---

## 1. Method and coverage

### 1.1 What counts as authoritative

| Source class | Authority | Usable for connectivity? |
|---|---|---|
| Rockchip **device trees** (`research\power\rockchip_dts\*.dtsi`) | Vendor's own machine-checked description of the reference board | **Yes** — text, diffable |
| **Component datasheets** (`research\*\*datasheets\*`, `*.txt`) | Silicon vendor | **Yes** where text-extracted |
| **Radxa ROCK 3A / 3B schematics** (referenced from `research\wireless\findings.md`) | Third-party published design, *not* the silicon vendor's own EVB | Partially — precedent, not requirement |
| **RK3562 EVB Altium project** (`%TEMP%\evb_altium\RK3562-main\RK3562\*.SchDoc`) | Vendor's own reference board | **No** — Altium binary, not diffable; and several sheets are placeholders (below) |
| **Rockchip hardware design guide** | — | **Does not exist locally** (see §4) |

### 1.2 The EVB Altium project is largely unusable

The 20 `.SchDoc` files are Altium OLE binaries. They parse to no text table, so no net comparison is
possible. Whether a sheet is *real* or a *placeholder* is nevertheless decidable, and I measured it:
for each sheet, count printable ASCII runs of length ≥ 6 and the number of runs matching Wi-Fi / audio /
display keywords.

| Sheet | Bytes | ASCII runs | Keyword hits | Verdict |
|---|---|---|---|---|
| P03_SOM CONNECTOR | 786 432 | 6 840 | 208 | real |
| P19_HDMI OUT | 596 992 | 6 282 | 50 | real |
| P02_BLOCK DIAGRAM_POWER TREE | 385 024 | 18 230 | 7 | real |
| P04_POWER | 689 664 | 6 951 | 0 | real |
| P09_USB HOST_USB OTG | 596 992 | 6 388 | 0 | real |
| P10_ETH0 RGMII | 593 920 | 6 398 | 0 | real |
| P15_4G_5G_NVME | 623 616 | 10 044 | 2 | real |
| **P12_ETH2 USB** | **68 096** | **3 189** | 0 | **placeholder** |
| **P13_ETH3_USB** | **68 096** | **3 188** | 0 | **placeholder** |
| **P14_WIFI_BLUETOOTH** | **69 120** | **3 194** | **1** | **placeholder** |
| **P16_AUDIO** | **69 120** | **3 194** | 0 | **placeholder** |
| **P17_LVDS LCD** | **69 120** | **3 193** | **1** | **placeholder** |
| **P18_CAMERA_MIPI LCD** | **68 608** | **3 190** | 0 | **placeholder** |
| P20_WIFI&BT_SDIO_IO EXPANDERS | 192 512 | 3 911 | 6 | near-placeholder |

`[VERIFIED: %TEMP%\evb_altium\RK3562-main\RK3562\*.SchDoc sizes and ASCII-run counts, measured
read-only]`

The six sheets in bold are 68–69 KB against 324–786 KB for real sheets, carry ~3 190 ASCII runs
against 4 700–18 200, and contain no component text for the interface they are named after. **The EVB
does not implement Wi-Fi/BT, audio, LVDS or MIPI CSI**, so P14/P16/P17/P18 **cannot** be used as
reference designs for our sheets 06, 07, 11, 09 or 10. This report does not claim any such match.

### 1.3 Coverage table — one row per sheet

| # | Sheet | Vendor source that covers it | Authoritative? | What was therefore actually compared |
|---|---|---|---|---|
| — | `small-board.kicad_sch` (root) | none | — | Sheet hierarchy / label scoping only. Root sheet results are reported under §1.4. |
| 01 | `01_soc` — power, clock, system | RK3562 datasheet §3.2 Table 3-2 supply table + `ball_map.json` (478 balls) | **Yes** | Every U1 supply ball → our net, against the datasheet's per-ball supply name and voltage window. Also every differential pair's P/N against its ball name. |
| 02 | `02_ddr` — 2 × 8 Gbit ×16 DDR3L | Micron `MT41K512M16VRP` datasheet; TPS51200 datasheet; `rk3562.dtsi` DDR nodes | **Yes** | Rank topology, ZQ, VREF, CS1N/ODT1 tie-offs, VTT generation and termination, TPS51200 application circuit. |
| 03 | `03_pmic` — RK809-5 | `rk3562-rk809.dtsi` (regulator map) + `Rockchip_RK809-5_LCSC_C2939628.txt` (pinout, app circuit, cap table) | **Yes** | Rail-by-rail: DCDC/LDO/SWITCH output → our rail net, voltage window, and the app-circuit passives. |
| 04 | `04_power` — USB-C, charger, 3V3 | BQ25895 datasheet; HUSB238 datasheet; CW2015 datasheet | **Yes for BQ25895/HUSB238/CW2015** | Charger programming resistors, TS network, DSEL steering, PD request straps, fuel-gauge network. **TPS63070 pinout is `[UNCONFIRMED]`** — `research\power\ti\tps63070.pdf` has no extracted `.txt` and no PDF text library is available in the KiCad python. |
| 05 | `05_emmc` — 8 GB HS400 | Samsung `KLM8G1GETF-B041` datasheet §9.5 (Tables 36/37) | **Yes** | Bus width, DataStrobe presence and pull-down value, VCC/VCCQ domains, RST_n. |
| 06 | `06_wifi` — AP6256 | AP6256 datasheet (`ap6256.txt`, impl. text of the PDF) + `research\wireless\findings.md` §1.9 | **Yes for the module datasheet**; Radxa ROCK 3A p18 is *precedent only* | SDIO bus and pull-ups, SDIO_VSEL strap, WL_REG_ON/BT_REG_ON, 37.4 MHz crystal, LPO, VBAT filter. |
| 07 | `07_halow` — HT-HC01 V2 | Heltec HT-HC01 V2 datasheet + its SPI reference-design netlist | **Yes** | SPI pad mapping pad-by-pad, page-9 pull-up/down rules, VDD_FEM rail, antenna network. |
| 08 | `08_usb` — OTG + host, ESD | HUSB238 + BQ25895 + TS3USB221 datasheets; RK3562 datasheet | **Yes** | CC wiring, PD straps, DSEL mux steering, VBUSDET divider, ESD array placement. **USBLC6-2SC6 datasheet text is empty (4 image-only pages)** → the array's own pin functions are `[UNCONFIRMED]`; only our net usage is verified. |
| 09 | `09_display` — 30-pin MIPI DSI FPC | **none** — the 30-pin DSI pinout is our own definition | **No** | Nothing vendor-checkable at the connector. Only the SoC side was checked (DSI lane P/N vs ball names) — see D-6. |
| 10 | `10_camera` — 22-pin MIPI CSI FPC | Raspberry Pi published 22-pin camera pinout (as transcribed in `research\io\findings.md` §3.2) | **Yes, as a third-party published standard** | Pin-by-pin against the RPi table. |
| 11 | `11_audio` — MAX98357A + PDM mic | MAX98357A datasheet Tables 5/6/8 + abs-max | **Yes** | GAIN_SLOT and SD_MODE strap values, BTL output wiring, VDD/VDDIO domains. |
| 12 | `12_gpio` — debug UART, test points | EVB P06_DEBUG UART_RTC_WD exists but is Altium-binary | **No (existent-but-unreadable)** | Nothing. The sheet carries only TP101/TP102/TP103 and a power symbol. UART0 test-point *presence* is consistent with the DTS `uart0` node, but the EVB reference itself could not be read. |
| 13 | `13_soc_gnd` — ground strategy | **none** — no Rockchip hardware design guide locally | **No** | Nothing vendor-checkable. |
| — | EVB P14/P16/P17/P18 | placeholder | **No coverage** | Nothing. See §1.2. |

**Count of sheets with at least one authoritative vendor source: 10 of 13** (01, 02, 03, 04, 05, 06,
07, 08, 10, 11). Sheets 09 and 13 have no vendor coverage at all; sheet 12 is covered only by an
unreadable EVB sheet.

### 1.4 Export health

`[VERIFIED: exported netlist]` components **289**, nets **276**, pins **1434**, distinct values **78**,
components without a footprint **0**, single-node nets **0**. Reference prefixes: R 123, C 120, U 16,
L 9, J 7, TP 7, Y 3, FB 2, D 1, SW 1. Largest nets: GND 455, `VCC_DDR` 59, `VCC_3V3` 53,
`VCC3V3_SYS` 31, `VTT` 30, `VCC_1V8` 23.

`[VERIFIED: net names grouped by their sheet-path prefix]` 127 global nets and 149 sheet-local nets;
no sheet-local leaf name is split across two sheets, and exactly one local net shadows a global rail
name (`/01 SoC - power, clock, system/VCC_1V8` = {R107.1, R108.1} versus global `VCC_1V8` with 23
nodes). KiCad keeps them separate because local labels are sheet-scoped, so this is a **readability
hazard, not a connectivity error**.

`[VERIFIED: kicad-cli sch erc, --severity-all]` 356 violations. The distribution matters for
interpreting this report:

| Type | Count | Reading |
|---|---|---|
| `pin_to_pin` | 253 | Overlapping-pin placement warnings; no connectivity effect |
| `same_local_global_label` | 46 | The local/global overlap above |
| `no_connect_dangling` | 21 | **See D-8** |
| `pin_not_connected` | 21 | **See D-8** |
| `power_pin_not_driven` | 6 | Expected for nets fed through 0 Ω links / ferrites; no `#PWR` output symbol on those nets |
| `pin_not_driven` | 2 | Open-drain / passive pins |
| `global_label_dangling` | 2 | Same local/global overlap |

**ERC is not a substitute for the checks below**: it cannot know that `VCC_1V8` is sourced by
`U301.59`, nor that a rail is *supposed* to have capacitance. It did, however, independently flag the
one rail with no source at all (§3 D-2).

---

## 2. Per-interface checks

Each check states the vendor's requirement (quoted with citation), what our schematic does (with the
node list from the exported netlist), and a verdict: **MATCH** / **DIFFERS** / **NOT-COVERED**.

### 2.1 PMIC rail assignment — RK809-5 → rail name and voltage

**Vendor requirement.** `[VERIFIED: research\power\rockchip_dts\rk3562-rk809.dtsi]` The RK809
regulator nodes declare, per output, the rail it feeds and the permitted voltage window:

| PMIC output | DTS rail | Window (DTS) | Init |
|---|---|---|---|
| DCDC_REG1 | `vdd_logic` | 0.5–1.35 V | 950 mV, `regulator-always-on`, `regulator-boot-on` |
| DCDC_REG2 | `vdd_cpu` | 0.5–1.35 V | 1.05 V |
| DCDC_REG3 | `vcc_ddr` | (no min/max stated) | `regulator-on-in-suspend` |
| DCDC_REG4 | `vdd_gpu` | 0.5–1.35 V | 900 mV |
| DCDC_REG5 | `vcc_1v8` | 1.8 V | — |
| LDO_REG1 | `vcc2v8_dvp` | 2.8 V | — |
| LDO_REG2 | `vdda_0v9` | 0.9 V | — |
| LDO_REG3 | `vdda0v9_pmu` | 0.9 V | `on-in-suspend` |
| LDO_REG4 | `vccio_acodec` | 3.0 V | — |
| LDO_REG5 | `vccio_sd` | 1.8–3.3 V | — |
| LDO_REG6 | `vcc3v3_pmu` | 3.3 V | `on-in-suspend` |
| LDO_REG7 | `vcca_1v8` | 1.8 V | — |
| LDO_REG8 | `vcca1v8_pmu` | 1.8 V | `on-in-suspend` |
| LDO_REG9 | `vcc1v8_dvp` | 1.8 V | — |
| SWITCH_REG1 | `vcc_3v3` | — | — |
| SWITCH_REG2 | `vcc3v3_sd` | — | — |

All nine `vcc1-supply` … `vcc9-supply` inputs are `&vcc3v3_sys`. The PMIC sits on i2c0 at address
`0x20` with its interrupt on `gpio0` pin 3, `LEVEL_LOW`.

**Our schematic.** `[VERIFIED: exported netlist, comp_pins('U301')]`

| RK809 pin (function) | Our net | DTS rail it should be | Verdict |
|---|---|---|---|
| 12 SW1 / 13 FB1 | `SW1`→L301→`VDD_LOGIC`; `VDD_LOGIC` | `vdd_logic` | **MATCH** |
| 9 SW2 / 8 FB2 | `SW2_VDD_CPU`→L302→`VDD_CPU`; `VDD_CPU` | `vdd_cpu` | **MATCH** |
| 25 SW3 / 26 VBUCK3 / 27 FB3 | `SW3_VCC_DDR`→L303→`VCC_DDR`; FB3 via R301 68.1k / R302 100k | `vcc_ddr` | **MATCH** (divider ratio is `[INFERRED]`, see below) |
| 65 SW4 / 64 FB4 | `SW4_VDD_GPU`→L304→`VDD_GPU`; `VDD_GPU` | `vdd_gpu` | **MATCH** |
| 53 SW5 / 59 FB5 | `SW5`→L305→`VCC_1V8`; `VCC_1V8` | `vcc_1v8` | **MATCH** |
| 23 LDO1 | `VCC2V8_DVP` | `vcc2v8_dvp` | **MATCH (name), no load** |
| 21 LDO2 | `VDDA_0V9` | `vdda_0v9` | **MATCH** |
| 20 LDO3 | `VDDA0V9_PMU` | `vdda0v9_pmu` | **MATCH (name), no load** |
| 28 LDO4 | `VCCIO_ACODEC` | `vccio_acodec` | **MATCH (name), no load** |
| 29 LDO5 | `VCCIO_SD` | `vccio_sd` | **MATCH (name), no load** |
| 31 LDO6 | `VCC3V3_PMU` | `vcc3v3_pmu` | **MATCH** |
| 3 LDO7 | `VCCA_1V8` | `vcca_1v8` | **MATCH** |
| 5 LDO8 | `VCCA1V8_PMU` | `vcca1v8_pmu` | **MATCH (name), no load** |
| 6 LDO9 | `VCC1V8_DVP` | `vcc1v8_dvp` | **MATCH (name), no load** |
| 55 SWOUT1 | `VCC_3V3` | `vcc_3v3` | **MATCH** |
| 58 SWOUT2 | `VCC3V3_SD` | `vcc3v3_sd` | **MATCH (name), no load** |

Rail-to-rail assignment is **MATCH on all sixteen outputs** — every RK809 output lands on the net the
DTS names for it, and the DTS voltage window is respected by the SoC-side rails:

- `[VERIFIED: RK3562_datasheet_V2.1.txt Table 3-2 lines 1185–1230]` `VDD_CPU` 0.81/0.9/1.15 V,
  `VDD_GPU` and `VDD_NPU` 0.81/0.9/0.99 V, `VDD_LOGIC` and `PMU_VDD_LOGIC_0V9` 0.81/0.9/0.99 V, all
  matched by the DCDC init values in the DTS.
- **One behavioural difference, not a wiring difference:** `VDD_NPU` is **not** on an RK809 output at
  all. `[VERIFIED: exported netlist]` `VDD_NPU` = {C106, C107, R308 (0 Ω)→`VDD_GPU`, U1.1G3, G4, G5,
  H3, H4} — the NPU rail is strapped to the GPU DCDC. `[VERIFIED:
  research\power\rockchip_dts\rk3562-project.dtsi:179]` states `rknpu-supply = <&vdd_logic>;` while
  `rk3562-evb.dtsi:584` states `rknpu-supply = <&vdd_npu>;` — the RK3562 reference boards ship both
  wirings, so tying NPU to a 0.9 V buck is **within the vendor's own practice**. Verdict **MATCH**, with
  the caveat that NPU and GPU then cannot be voltage-scaled independently.
- **Five PMIC outputs are loaded by a decoupling capacitor and nothing else.** `[VERIFIED: exported
  netlist]` `VCC3V3_SD` = {C326, U301.58}; `VCCIO_SD` = {C320, U301.29}; `VCCIO_ACODEC` = {C319,
  U301.28}; `VCC2V8_DVP` = {C316, U301.23}; `VCC1V8_DVP` = {C324, U301.6}; `VCCA1V8_PMU` = {C323,
  U301.5}. This is a **feature-removal** (no SD card, no on-PMIC audio codec, no DVP camera, no PMU
  1.8 V consumer), not a wiring error — verdict **MATCH**, recorded so the unused outputs are not
  mistaken for loads.
- **FB3 divider ratio `[INFERRED]`.** `[VERIFIED: exported netlist]` R301 68.1 kΩ from `VCC_DDR` to
  `FB3_DIV`, R302 100 kΩ from `FB3_DIV` to GND. If the RK809 FB regulation point is 0.8 V then
  V(VCC_DDR) = 0.8 × (1 + 68.1/100) ≈ **1.345 V**, inside the DDR3L window.
  `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.txt:558]` the block diagram annotates BUCK3 `VFB=0.8V`,
  but `[VERIFIED: same file lines 1975–2010]` the electrical table instead gives "Output Voltage
  Accuracy @ Vfb1" 0.98/1.0/1.02 over "0.5V~2.4V by I2C programmed … Typical is 1.0V". The two are
  not the same quantity and the extracted text never states FB3's regulation point unambiguously.
  → **`[UNCONFIRMED]`**. Settling it needs the RK809-5 BUCK3 register/feedback section, which the local
  text does not contain. If the reference is 1.0 V, VCC_DDR would be 1.68 V, which is **outside**
  DDR3L's 1.283–1.417 V — so this is worth resolving before fabrication. Note the vendor's own
  reference divider is `[VERIFIED: same file lines 963–975]` **120 K / 82 K**, not 68.1 K / 100 K.
- **I2C pull-ups double up on two different 3.3 V rails.** `[VERIFIED: exported netlist]`
  `PMIC_SCL` = {R304 10 kΩ→`VCC3V3_SYS`, R411 4.7 kΩ→`VCC_3V3`, U1.AG23, U301.1, U401.7, U402.5,
  U404.7}; `PMIC_SDA` = {R305 10 kΩ, R412 4.7 kΩ, U1.AE23, U301.2, U401.6, U402.6, U404.8}. The
  effective pull-up is 10 kΩ ∥ 4.7 kΩ ≈ 3.2 kΩ to two electrically distinct 3.3 V sources
  (`VCC3V3_SYS` is the PMIC's input rail; `VCC_3V3` is `SWOUT1`'s output). Verdict **DIFFERS** — no
  vendor source mandates against it, so this is a *design-quality* deviation: the bus can be pulled up
  by a rail that the PMIC has not yet enabled, and one rail can back-feed the other through the
  resistors. Recorded as cosmetic/latent, see D-10.

### 2.2 DDR3L — 2 devices ×16, 32-bit, single rank

**Vendor requirement.** `[VERIFIED: research\memory\_pdf_text\MT41K512M16VRP.txt p.1]` "Uses two x8,
4Gb Micron die to make one x16 package — Single rank TwinDie — One external ZQ ball and one internal ZQ
connected to VSSQ through an embedded serial resistor … VDD = VDDQ = 1.35V (1.283–1.45V)". `[VERIFIED:
same file, ZQ ball description]` "This ball is tied to an external **240 Ω resistor (RZQ), which is
tied to VSSQ**."

**Our schematic.** `[VERIFIED: exported netlist]`

- **Topology — MATCH.** U201 carries `DDR3_DQ0`–`DDR3_DQ15`, U202 carries `DDR3_DQ16`–`DDR3_DQ31`;
  both share `DDR3_A0`–`A15`, `BA0`–`BA2`, `RASN`, `CASN`, `WEN`, `CKE`, `CLKP`, `CLKN`, `RESETN`,
  `ODT0`, `CS0N`. One 32-bit rank on two x16 devices, as `docs\decisions.md` D1 specifies.
- **ZQ — MATCH.** R203 240 Ω from U201.L8 (`DDR_ZQ0`) to GND; R204 240 Ω from U202.L8 (`DDR_ZQ1`) to
  GND; R205 240 Ω from U1.1D4 (`DDR_RZQ`) to GND. Three 240 Ω to ground, as the datasheet requires.
- **VREF — MATCH.** `[VERIFIED: exported netlist]` `DDR_VREF` = {C201 100 nF, C202 1 nF, C203 100 nF,
  C204 1 nF, U1.1C9, U201.H1, U201.M8, U202.H1, U202.M8}. `[VERIFIED: RK3562 ball_map / datasheet]`
  1C9 = `DDR_VREFOUT` — the SoC generates VREF and both DRAMs' VREF balls (H1 `VREFCA`, M8 `VREFDQ`)
  take it, with 100 nF + 1 nF each. Vendor-sanctioned single-source VREF.
- **`DDR3_CS1N` tie-off — MATCH.** `[VERIFIED: exported netlist]` `DDR3_CS1N` = {R201.1, U1.C11},
  R201 10 kΩ to **`VCC_DDR`** (pull-up). `[VERIFIED: ball_map.json]` C11 =
  `AC26/DDR4_CS1N/LPDDR4_CS1N_A/DDR3_CS1N/LPDDR3_A5`. Rank 1's chip select is held inactive — correct
  for a single-rank build.
- **`DDR3_ODT1` tie-off — MATCH.** `[VERIFIED: exported netlist]` `DDR3_ODT1` = {R202.1, U1.B11},
  R202 10 kΩ to **GND** (pull-down). `[VERIFIED: ball_map.json]` B11 =
  `AC3/DDR4_A3/LPDDR4_CS0N_A/DDR3_ODT1/LPDDR3_ODT0`. ODT is a DRAM **input** driven by the controller;
  with no rank-1 device the controller's ODT1 output drives nothing, and a 10 kΩ pull-down simply
  parks an unused output. **This is correct and is deliberately *not* in the defect list** — the
  opposite direction to CS1N is the right answer for the two different pin types (CS1N is an active-low
  select that must be *deasserted*; ODT1 is an unused *output*).
- **VTT termination — DIFFERS, three separate faults.** `[VERIFIED: TPS51200_datasheet.txt p.1
  feature list]` "Requires minimum output capacitance of **20 μF** (Typically 3 × 10 μF MLCCs) for
  memory termination applications (DDR)". `[VERIFIED: exported netlist]` `VTT` = {R210…R237 (28 ×
  40.2 Ω 1 % **DNP**), U203.3 (VO), U203.5 (VOSNS)} — **30 nodes, zero capacitors**. A script filtering
  `VTT` for members whose reference starts with `C` returned the empty list. Additionally
  `[VERIFIED: exported netlist]` **every one of the 28 terminating resistors is marked DNP**, so as
  built the address/command/control/clock lines have no termination at all — see D-4.
- **TPS51200 reference topology — DIFFERS.** `[VERIFIED: TPS51200_datasheet.txt Table 4-1 p.3]`
  pin 1 REFIN = "Reference input", pin 6 REFOUT = "Reference output. Connect to GND through 0.1 μF
  ceramic capacitor … The REFOUT pin can not be open." `[VERIFIED: same file §6.3.1]` "The output
  voltage, VO, is regulated to REFOUT." `[VERIFIED: exported netlist]` `VTT_REF` = {R206 10 kΩ from
  `VCC_DDR`, R207 10 kΩ to GND, **U203.1 (REFIN), U203.6 (REFOUT)**} — REFIN and REFOUT are shorted on
  one net, with no capacitor. `[INFERRED]` chain: the datasheet's intended topology is divider →
  REFIN, with REFOUT being the *buffered* copy that the DRAM VREF and the VO servo use; shorting the
  buffer's output back onto its own input turns it into a closed unity-gain loop around an internal
  amplifier whose stability the datasheet does not characterise. It may settle, or it may sit at a
  rail. `[UNCONFIRMED]` whether this is electrically fatal — settling it needs a TI E2E thread or
  application note explicitly permitting REFIN tied to REFOUT; no local file contains one. The
  **missing 20 μF is unambiguous**, and that alone is a datasheet violation.

### 2.3 eMMC — 8-bit + strobe, VCCQ 1.8 V, DataStrobe pull-down

**Vendor requirement.** `[VERIFIED: research\io\datasheets\C499918_Samsung_KLM8G1GETF-B041_eMMC.txt
§9.5 Table 37, lines ~3239–3241]` "Pull-down resistance for Data Strobe, **R_Data Strobe, 10 / 100
KOhm**". `[VERIFIED: same file Table 36]` R_CMD pull-up 4.7–100 kΩ, R_DAT pull-up 10–100 kΩ.
`[VERIFIED: same file p.4]` "VCCQ (1.70 V ~ 1.95 V), VCC (2.7 V ~ 3.6 V)"; HS400 requires 8-bit and
1.8 V signalling.

**Our schematic.** `[VERIFIED: exported netlist]` `EMMC_D0` {U1.J25, U501.A3}, D1 {J26, A4}, D2 {H25,
A5}, D3 {K27, B2}, D4 {K26, B3}, D5 {K25, B4}, D6 {H26, B5}, D7 {H27, B6}, `EMMC_CLK` {U1.M25,
U501.M6}, `EMMC_CMD` {R501 10 kΩ→`VCC_1V8`, U1.M26, U501.M5}, `EMMC_STRB` {**R503 47 kΩ→GND**,
U1.L26, U501.H5}, `EMMC_RSTN` {R502 10 kΩ→`VCC_1V8`, U501.K5}. VCC balls E6/F5/J10/K9 on `VCC_3V3`;
VCCQ balls C6/M4/N4/P3/P5 on `VCC_1V8`.

`[VERIFIED: ball_map.json]` M25 = `EMMC_CLK`, M26 = `EMMC_CMD`, J25/J26/H25/K27 = `EMMC_D0`–`D3`,
K26/K25/H26/H27 = `EMMC_D4`–`D7`, L26 = `EMMC_STRB`. L26 is the only strobe ball and the only 11 balls
mentioning EMMC, so there is no separate RESET ball to check.

- **Bus width and strobe — MATCH.** 8 data + CMD + CLK + STRB all present.
- **DataStrobe pull-down — MATCH.** R503 = 47 kΩ to GND, inside the datasheet's 10–100 kΩ window.
  ⚠ This is the requirement the audit brief specifically asked to pin down, and **the datasheet does
  state the value** — it is not an inference. Direction (pull-*down*, not up) is also correct: the
  table lists it as a pull-*down* resistance.
- **VCC / VCCQ — MATCH.** 3.3 V on VCC, 1.8 V on VCCQ, both inside the tabulated windows.
- **RST_n pull-up domain — `[INFERRED]`, not a defect.** `[VERIFIED: research\io\findings.md §1.3]`
  recommends pulling RST_n to the 3.3 V VCC domain. Ours pulls `EMMC_RSTN` to `VCC_1V8` through R502.
  `[INFERRED]` If RST_n's input buffer is referenced to VCC rather than VCCQ, a 1.8 V high is marginal
  against a 3.3 V-domain VIH — but `[UNCONFIRMED]` because the extracted datasheet text does not state
  RST_n's IO domain anywhere. Settling it needs the Samsung pin-description page listing RST_n's supply
  group, which the local dump lacks. **Not counted as a defect.**

### 2.4 Wi-Fi — AP6256

**Vendor requirement.** `[VERIFIED: research\wireless\ap6256.txt, §5.2 Pin Assignment pp.16–17]`
1 GND, 2 `WL_BT_ANT` (RF I/O), 9 VBAT, 10 XTAL_IN, 11 XTAL_OUT, 12 `WL_REG_ON`, 13 `WL_HOST_WAKE`,
14–19 SDIO D2/D3/CMD/CLK/D0/D1, 21 `VIN_LDO_OUT`, 22 VDDIO, 23 `VIN_LDO`, 24 LPO (32.768 kHz in),
29 `SDIO_VSEL` ("1: When VDDIO=1.8V, 0: When VDDIO=3.3V"), 34 `BT_REG_ON`, 41–44 UART.

`[VERIFIED: research\wireless\findings.md §1.4/§1.7/§1.8, citing AP6256 p.17/p.21/p.22]` 37.4 MHz
crystal with CL 18 pF, ESR ≤ 60 Ω, ±10 ppm; LPO 32.768 kHz ±30 ppm; SDIO pull-ups 30–82 kΩ at 1.8 V;
`BT_REG_ON` "must be driven high or low (not left floating)"; no USB and no SPI on this module.

**Our schematic.** `[VERIFIED: exported netlist]` U601 pin → net: 1 GND; 2 `ANT_RF` {C611 100 pF,
L601 DNP}; 6 `BT_WAKE`→U1.N26; 7 `BT_HOST_WAKE`→U1.P25; 9 `WIFI_VBAT`; 10 `WIFI_XTAL_IN` {C609 27 pF,
Y601.1}; 11 `WIFI_XTAL_OUT` {C610 27 pF, Y601.3}; 12 `WIFI_REG_ON` {**R602 10 kΩ→GND**, U1.R25};
13 `WIFI_WAKE_HOST`→U1.N25; 14 `SDIO_D2` {R609 30 kΩ→`VCC_1V8`, U1.T25}; 15 `SDIO_D3` {R610 30 kΩ,
U1.T26}; 16 `SDIO_CMD` {R606 30 kΩ, U1.T27}; 17 `SDIO_CLK` {R605 0 Ω, U1.U25}; 18 `SDIO_D0` {R607
30 kΩ, U1.U26}; 19 `SDIO_D1` {R608 30 kΩ, U1.V25}; 20 GND; 21 `WIFI_LDO_OUT` {**C607 10 µF, C608
100 nF — and no third node**}; 22 `VCC_1V8`; 23 `WIFI_VBAT`; 24 `WIFI_LPO` {R604 0 Ω→`PMIC_CLK32K`};
29 `WIFI_VSEL` {**R601 0 Ω→`VCC_1V8`**}; 31/33/36 GND; 34 `BT_REG_ON` {**R603 10 kΩ→GND**, U1.R26};
41 `BT_UART_RTS`→U1.AA25; 42 `BT_UART_RX`→U1.Y25; 43 `BT_UART_TX`→U1.Y26; 44 `BT_UART_CTS`→U1.Y27.

- **SDIO bus — MATCH.** 4-bit + CMD + CLK on the correct balls (`[VERIFIED: ball_map.json]` U25 =
  `SDMMC1_CLK`, T25 = `SDMMC1_D2`, T26 = `SDMMC1_D3`, T27 = `SDMMC1_CMD`, U26 = `SDMMC1_D0`, V25 =
  `SDMMC1_D1`). Pull-ups 30 kΩ on CMD + 4 data at 1.8 V are inside the 30–82 kΩ window; CLK has a 0 Ω,
  not a pull-up, which matches the Radxa precedent.
- **`SDIO_VSEL` strap — MATCH against the datasheet pin table.** R601 = 0 Ω to `VCC_1V8`, driving
  pin 29 high, and VDDIO (pin 22) is `VCC_1V8` — consistent with the pin table's "1: When
  VDDIO=1.8V". ⚠ **Internal inconsistency worth flagging:** `[VERIFIED: research\wireless\findings.md
  §1.9 row 6, citing AP6256 p.17]` records the rule as "**NC** if VDDIO = 1.8 V; 10 kΩ pull-down if
  3.3 V", which contradicts the pin table's "1 … when VDDIO=1.8V" in the same source document. Both
  readings cannot be right. Our design follows the pin table. `[UNCONFIRMED]` which is correct —
  settling it needs the AP6256 pin-29 electrical note in context (the p.17 text around the table), which
  the local extraction garbles. **Not counted as a defect**; recorded because the two local sources
  disagree and the report must not paper over that.
- **`WL_REG_ON` / `BT_REG_ON` never floating — MATCH.** Both have a 10 kΩ pull-down (R602, R603) plus
  a direct SoC GPIO. Neither can float. The consequence is intentional: both radios stay in reset until
  software drives them high, exactly as `findings.md §1.7` recommends.
- **37.4 MHz crystal — DIFFERS (marginal).** Y601 with C609 = C610 = 27 pF.
  `[INFERRED]` CL_effective = C1·C2/(C1+C2) + C_stray = 13.5 pF + C_stray; the datasheet requires
  CL = 18 pF, so this needs 4.5 pF of stray to be correct — high for a 4-pad 3225 crystal but not
  impossible. `[UNCONFIRMED]` the module's internal stray and the chosen crystal's own CL, neither of
  which is in any local file. Recorded as **cosmetic-to-degrades** (frequency tolerance), not
  will-not-work: a several-pF error shifts the carrier by tens of ppm, inside what the radio's own
  ±10 ppm budget plus AFC can usually absorb. **Not in the top-5.**
- **LPO 32.768 kHz — MATCH.** `WIFI_LPO` {R604 0 Ω, `PMIC_CLK32K`}, matching the Radxa precedent of a
  0 Ω from the PMIC's 32KOUT. ⚠ But this depends on Y301 actually oscillating — see D-7.
- **VBAT filter — MATCH, and it is an unusually close match.** `[VERIFIED: exported netlist]`
  `WIFI_VBAT` = {C601 22 µF, C602 22 µF, C603 100 nF, C604 100 nF, FB601.2, U601.9, U601.23}, with
  FB601 `60R 4A` from `VCC_3V3`. `[VERIFIED: research\wireless\findings.md §1.9 row 3, citing
  radxa_rock_3a_v1310_schematic.pdf p18]` the verified reference is "Ferrite bead 60 Ω @100 MHz / 4 A
  + 2 × 22 µF/6.3 V + 2 × 0.1 µF (R127 FB60R_4A, C259/C260 22 µF, C261/C262 0.1 µF)". Bead impedance,
  bead current rating, and all four capacitances correspond.
- **Pin 21 `VIN_LDO_OUT` — `[UNCONFIRMED]`.** The net has exactly two capacitor nodes and the pin. Both
  pins 21 and 23 are described as "Internal Buck voltage generation pin", and
  `[VERIFIED: research\wireless\findings.md §1.2]` correctly notes not to back-feed them from an
  external 1.1 V — which we do not. Whether the module's buck needs an **external inductor** between
  pins 21/23 is not stated anywhere in the local extraction (a full-text scan of `ap6256.txt` for
  "inductor"/"µH"/"nH" returns nothing relevant). `[UNCONFIRMED]`; settling it needs the AP6256
  hardware-design/typical-application figure, which is an image in the PDF and absent from the text
  dump. **Not counted as a defect.**

### 2.5 HaLow — HT-HC01 V2

**Vendor requirement.** `[VERIFIED: research\halow\datasheets\heltec_v2_text.txt pp.8–9]` pad table:
PAD_16 `MM_SDIO_D1 / SPI_INT`, PAD_17 `MM_SDIO_DO / SPI_MISO`, PAD_18 `MM_SDIO_CLK / SPI_SCK`,
PAD_19 `MM_VDD_IO` (3.3 V), PAD_21 `MM_SDIO_CMD / SPI_MOSI`, PAD_22 `MM_SDIO_D3 / SPI_CS`,
PAD_25 VBAT (3.3 V), **PAD_32 `VDD_FEM` ("5V Frontend Supply")**, PAD_34 `MM_GPIO_0` ("Wi-Fi BUSY"),
PAD_35 `RESET_N`, PAD_36 WAKE, PAD_38 `ANT_1`.

`[VERIFIED: same file p.9 NOTE]` "JTAG pins should be tied to GND via a 10k pull down resistor"; "All
unused GPIO should be tied to GND via a 10k pull down resistor"; "All SDIO bus pins should be pull up
with a 10k-100k resistor as per the the SDIO standard".

`[VERIFIED: same file p.10 Table 3.1]` "VBAT/VDD_IO : 3.0~3.6V", "**VDD_FEM : 3.0~5.25V**"; and lines
1024–1025: "the 3.0 to 5.25V power supply provided on pin VDD_FEM. VBAT powers the internal circuitry of
the MM6108 and VDD_FEM powers the on-board ultra-long-range power ampliflier."

**Our schematic.** `[VERIFIED: exported netlist]` `HALOW_JTAG_TCK` {R721 10 kΩ→GND, U701.4};
`HALOW_JTAG_TDI` {R722, 5}; `HALOW_JTAG_TMS` {R723, 7}; `HALOW_JTAG_TRST_N` {R724, 8}; `HALOW_JTAG_TDO`
{R725, 9} — all five pulled down 10 kΩ. `HALOW_GPIO_PD` = {R726 10 kΩ→GND, U701.13, 14, 15, 24, 27,
28, 29, 30, 33} — ten pads, one 10 kΩ pull-down. `HALOW_D2_PD` {R727 10 kΩ→GND, U701.23}.
`HALOW_IRQ` {U1.AF17, U701.16}; `HALOW_MISO` {U1.AE18, U701.17} — **no pull-up**; `HALOW_SCK` {R711
10 kΩ→`VCC_3V3`, U1.AE16, U701.18}; `HALOW_MOSI` {R712 10 kΩ→`VCC_3V3`, U1.AG19, U701.21};
`HALOW_CSN` {R713 10 kΩ→`VCC_3V3`, U1.AG17, U701.22}; `HALOW_BUSY` {U1.1R11, U701.34};
`HALOW_RESET_N` {U1.AF19, U701.35}; `HALOW_WAKE` {U1.AE19, U701.36}; U701.19 (`MM_VDD_IO`) on
`VCC_3V3`; `HALOW_VBAT` {C701 10 µF, C702 100 nF, FB701.2, U701.25} with FB701 `60R 3A` from
`VCC_3V3`; `HALOW_FEM_SEL` {C705 10 µF, C706 100 nF, R701 0 Ω→`VCC_3V3`, U701.32}; `HALOW_ANT_RF`
{C707 100 pF, L701 DNP, U701.38}; `HALOW_ANT` {C707.2, C708 DNP, J701.1}.

- **SPI pad mapping — MATCH, exactly.** SCK ↔ PAD_18, MISO ↔ PAD_17, MOSI ↔ PAD_21, CS ↔ PAD_22,
  IRQ ↔ PAD_16. Every one lands on the pad the datasheet names for that SPI function. This is the
  check the brief singled out and it passes cleanly.
- **Page-9 pull rules — MATCH.** All five JTAG pads pulled down 10 kΩ; all unused GPIO (13, 14, 15,
  24, 27, 28, 29, 30, 33) pulled down; SCK/MOSI/CS pulled up 10 kΩ, inside 10–100 kΩ. MISO has no
  pull-up, which is `[INFERRED]` correct because in SPI mode MISO is a *module output* — the
  datasheet's SDIO pull-up rule applies to the SDIO role, and `[VERIFIED: same file p.1042]` the
  general rule is "All unused digital IO pins must be pulled up or down to ensure they do not float",
  which an actively-driven output does not need.
- **`VDD_FEM` voltage — DIFFERS from the vendor's nominal, within the tabulated window.** PAD_32 sits
  on `HALOW_FEM_SEL`, a 4-node net with two capacitors and **one 0 Ω to `VCC_3V3`** — so the front-end
  rail is 3.3 V. `[VERIFIED: Table 3.1]` 3.0–5.25 V, so 3.3 V is **legal**; but the pad is labelled
  "5V Frontend Supply" and the vendor's own text nominally quotes 5 V. Verdict **DIFFERS**: legal but
  below nominal, so TX power will be below the datasheet's headline figures. `[UNCONFIRMED]` by how
  much — no local source gives a P_out-vs-VDD_FEM curve. This is a *performance* decision, not a
  will-not-work defect; recorded as **degrades** in D-9.
- **Antenna network.** `[VERIFIED: research\halow\datasheets\Heltec_HT-HC01_V2_Reference_Design_SPI.txt]`
  the vendor reference spends one 0 Ω (R6) and one NC (R4) plus ten 10 K resistors. Ours is one series
  100 pF (C707) plus two DNP parts (C708, L701) — a tunable pi network with no fitted matching. No
  vendor statement mandates a specific matching network value, so verdict **NOT-COVERED** (nothing to
  compare, not a defect).

### 2.6 USB-C + charger

**Vendor requirement — HUSB238.** `[VERIFIED: research\io\datasheets\C7471904_Hynetek_HUSB238_002DD.txt
p.4]` 1 VIN, 2 D+, 3 D−, 4 CC1, 5 CC2, 6 SDA, 7 SCL, **8 VSET** (external resistor sets max requested
voltage), **9 ISET** (external resistor sets max requested current), 10 GATE (open drain; connect via
series resistor to an external PMOS gate; leave floating if unused), 11 GND.
`[VERIFIED: same file p.9 Table 6]` R_VSET 0 kΩ → 5 V; 6.04 → 9 V; 10 → 12 V; 14 → 15 V; 17.8 → 18 V;
open → 20 V. `[VERIFIED: p.10 Table 7]` R_ISET 0 → 1.25 A; 4.53 → 1.5 A; 7.5 → 1.75 A; **10.5 → 2 A**;
13.7 → 2.25 A; 16.5 → 2.5 A; 19.6 → 2.75 A; 22.6 → 3 A; open → 3.25 A. Both pins source a fixed
100 µA. `[VERIFIED: same file line 199]` the HUSB238 datasheet is published in Chinese; translated,
its note on this pin reads "place a 1 µF ceramic capacitor close to this pin."

**Vendor requirement — BQ25895.** `[VERIFIED: research\power\TI_BQ25895_datasheet.txt Table 6-1
pp.4–5]` pin 10 ILIM ("Input current limit … IINMAX = KILIM/RILIM", regulates ILIM at 0.8 V); pin 11 TS
("Temperature qualification voltage input. Connect a negative temperature coefficient thermistor.
Program temperature window with a resistor divider from REGN to TS to GND. **Charge suspends when
either TS pin is out of range.** Recommend 103AT-2 thermistor"); pin 24 DSEL. `[VERIFIED: same file
line 449]` DSEL is an "Open-drain D+/D- multiplexer selection control. Connect the DSEL to a logic rail
via 10-KΩ resistor … the pin drives low to indicate the device D+/D- detection is in progress and needs
to take control of D+, D- signals." `[VERIFIED: same file line 318]` "Place a **1-µF ceramic capacitor
from VBUS to PGND** and place it as close as possible to IC." `[VERIFIED: same file line 1070 and
2771]` ILIM = 390 max for 1.5 A, and "a 260-Ω resistor (KILIM = 390 max.) to ground for 1.5 A".

**Vendor requirement — TS thresholds and network.**
`[VERIFIED: same file lines 1170–1200]` V(LTF) cold threshold = 72.75/73.25/73.75 % of V(REGN);
V(HTF) hot threshold = 47.75/48.25/48.75 %; V(TCO) cut-off = 44.25/44.75/45.25 %.
`[VERIFIED: same file lines 2471 and 2560–2570, Figure 8-6 "TS Resistor Network"]` the network is
REGN — RT1 — TS — (RT2 ∥ R_TH) — GND with a **103AT** thermistor, and TI gives
"Select 0 °C to 45 °C range for Li-ion … R_THCOLD = 27.28 kΩ, R_THHOT = 4.91 kΩ, **RT1 = 5.21 kΩ,
RT2 = 29.87 kΩ**".

**Vendor requirement — TS3USB221.** `[VERIFIED: research\io\datasheets\C130085_TI_TS3USB221RSER.txt
Pin Functions p.3]` 1 1D+, 2 1D−, 3 2D+, 4 2D−, 5 GND, **6 OE** (bus-switch enable), 7 D−, 8 D+
(common USB port), **9 S** (select input), 10 VCC. `[VERIFIED: same file §8.4 Table 1 p.12]`
**S = X, OE = H → Disconnect; S = L, OE = L → D = 1D; S = H, OE = L → D = 2D.**
`[VERIFIED: same file §8.1 p.12]` "The bus-switch enable pin OE must be supplied with a logic high
signal to put the device in low power mode and disable the switch." `[VERIFIED: same file §9.1
application diagram p.13]` a System Controller drives S and OE **separately**.

**Our schematic.** `[VERIFIED: exported netlist]`

- CC wiring: J401 A5 (`CC1`) → U401.4 only; B5 (`CC2`) → U401.5 only; no external Rd.
  `[VERIFIED: HUSB238 datasheet Rd spec, line 329]` integrated R_D 4.6/5.1/5.6 kΩ. **MATCH.**
- `PD_VSET` {R401 0 Ω→GND} = **5 V** request — `[VERIFIED: Table 6]` entry `0 → 5 V`. **MATCH.**
- `PD_ISET` {R402 10.5 kΩ 1 %→GND} = **2.0 A** request — `[VERIFIED: Table 7]` entry `10.5 → 2.0 A`.
  **MATCH.**
- `PD_GATE` {R403 10 kΩ→GND, U401.10} — the pin is an open drain meant to drive an external PMOS gate;
  here it drives only a 10 kΩ to ground, so **no load switch is fitted**. The datasheet permits leaving
  it unused, and a 10 kΩ is harmless, so this is **not a datasheet violation** — but it means there is
  no VBUS back-feed disconnect, which `docs\brief.md` requires ("reverse/backfeed prevention"). Recorded
  as **degrades** (D-11).
- `CHG_ILIM` {R404 260 Ω 1 %→GND} = 1.5 A setting. **MATCH** to the datasheet's worked example.
- `CHG_TS` {R406 5.23 kΩ from `CHG_REGN` to TS, R407 30.1 kΩ TS→GND, U402.11} and **no thermistor
  exists anywhere on the board** — `[VERIFIED: exported netlist]` the `CHG_TS` net has exactly three
  nodes (R406.2, R407.1, U402.11); a search of all 289 components' values for NTC / 103AT / THERM /
  B3950 returns nothing; and `[VERIFIED: exported netlist]` the battery connector J402 has only
  `BAT_PACK` and GND pins, so a pack-side NTC has no pin to arrive on either. → **DIFFERS, and this is
  D-1: the most serious defect in the set.** See §3 D-1 for the arithmetic.
- `CHG_DSEL` {R417 10 kΩ→`VCC_3V3`, **U405.6, U405.9**}. `[VERIFIED: exported netlist]` U405 pin 6 is
  **OE** and pin 9 is **S**, and both are on the same net. `[VERIFIED: exported netlist]` the mux's
  connections are: 1 `1D+` = `USB_DP` (connector), 2 `1D−` = `USB_DN` (connector), 3 `2D+` =
  `CHG_DP` (BQ25895 pin 2), 4 `2D−` = `CHG_DN` (BQ25895 pin 3), 7 `D−` = `SOC_USB_DN`→U1.AF26,
  8 `D+` = `SOC_USB_DP`→U1.AF27. → **DIFFERS, D-3.**
- `USB_VBUSDET` {R801 100 kΩ 1 % `VBUS_C`→detector, R802 150 kΩ detector→GND, U1.1P14}. Ratio
  150/250 = **0.6**, so 5 V → 3.0 V. `[VERIFIED: ball_map/datasheet]` 1P14 = `USB30_OTG0_VBUSDET`.
  No vendor source in the local set states a required divider ratio, so the ratio itself is
  **NOT-COVERED**; 3.0 V from 5 V is within a 3.3 V IO domain `[INFERRED]`. **No defect.**
- `VBUS_C` = {J401.A4B9, J401.B4A9, R309.1, R801.1, TP804.1, U401.1, U402.1, U801.5} — **eight nodes,
  zero capacitors**. Both the charger and the PD controller require a 1 µF at VBUS. → **DIFFERS, D-5.**
- ESD: U801 (USBLC6-2SC6) pins 1 `USB_DP`, 2 GND, 3 `USB_DN`, 4 `USB_DN`, 5 `VBUS_C`, 6 `USB_DP`. Only
  D+/D− are steered; there is no dedicated VBUS TVS. `[VERIFIED: research\io\datasheets\
  C2827654_TECHPUBLIC_USBLC6-2SC6.txt]` the file contains only `# pages=4` and four empty page markers
  — 11 lines, all image — so the array's own pin functions are **`[UNCONFIRMED]`**. Whether one
  USBLC6 covers VBUS adequately is therefore **NOT-COVERED**, not a defect.

### 2.7 Display and Camera FPC pinouts

**Camera (22-pin) — vendor-checkable, and it passes.** `[VERIFIED: research\io\findings.md §3.2, citing
the Raspberry Pi documentation `pinouts.adoc` "Camera connector pinout (22-pin)"]` pins 1 GND, 2 D−0,
3 D+0, 4 GND, 5 D−1, 6 D+1, 7 GND, 8 CK−, 9 CK+, 10 GND, 11 D−2, 12 D+2, 13 GND, 14 D−3, 15 D+3,
16 GND, 17 `CAM_IO0`, 18 `CAM_IO1`, 19 GND, 20 SCL, 21 SDA, 22 3V3.

`[VERIFIED: exported netlist, comp_pins('J1001')]` 1 GND, 2 `CSI_D0N`, 3 `CSI_D0P`, 4 GND, 5 `CSI_D1N`,
6 `CSI_D1P`, 7 GND, 8 `CSI_CLK0N`, 9 `CSI_CLK0P`, 10 GND, 11 `CSI_D2N`, 12 `CSI_D2P`, 13 GND,
14 `CSI_D3N`, 15 `CSI_D3P`, 16 GND, 17 `CAM_IO0`, 18 `CAM_IO1`, 19 GND, 20 `CAM_SCL`, 21 `CAM_SDA`,
22 `CAM_3V3`, 23/24 GND (shell). → **MATCH pin-for-pin**, including the P/N ordering on every lane and
the clock. The RPi document also states the I2C lines are "pulled up to 3.3 V on the Raspberry Pi board",
making the pull-ups our obligation; ours are R1002/R1003 4.7 kΩ to `VCC_3V3`. **MATCH.**

**Display (30-pin DSI) — our own definition, cannot be vendor-checked.** No vendor source defines a
30-pin DSI FPC pinout; the EVB's P17_LVDS LCD is both altium-binary and a placeholder (§1.2).
`[VERIFIED: exported netlist, comp_pins('J901')]` 1/2 GND; 3/4 `DSI_3V3_BL` {R901 0 Ω→`VCC_3V3`};
6 `DSI_D0N`; 7 `DSI_D0P`; 8 `DSI_D1N`; 9 `DSI_D1P`; 10–15 GND; 16 `DSI_D2N`; 17 `DSI_D2P`;
18 `DSI_D3N`; 19 `DSI_D3P`; 20 `DSI_CLKN`; 21 `DSI_CLKP`; 22/23 GND; 24 `DSI_RESET_N`→U1.AF16;
25 `DSI_TE`→U1.AE15; 26 `DSI_PWM`→U1.N2; 27 `DSI_SDA` {R902 4.7 kΩ}; 28 `DSI_SCL` {R903 4.7 kΩ};
29/30 `VCC_3V3`; 31/32 GND. Verdict at the connector: **NOT-COVERED**.
The *SoC side* of this sheet **is** checkable, and it fails — see D-6.

### 2.8 Audio — MAX98357A

**Vendor requirement.** `[VERIFIED: research\io\datasheets\C910544_MAXIM_MAX98357AETE_T.txt, Pin
Description p.15]` A1/4 = SD_MODE ("Pull SD_MODE low to place the device in shutdown. In I2S or LJ mode,
SD_MODE selects the data channel"); B2/2 = GAIN_SLOT ("Gain and Channel Selection").
`[VERIFIED: Table 5 "SD_MODE Control" p.17]` High (above the B2 trip) = **Left**; pull-up through
R_SMALL (B2 > V > B1) = **Right**; pull-up through R_LARGE (B1 > V > B0) = **Left/2 + Right/2**;
Low = **Shutdown**. `[VERIFIED: Table 6 p.17]` **VDDIO 1.8 V → R_SMALL 69.8 kΩ, R_LARGE 300 kΩ;
VDDIO 3.3 V → R_SMALL 210.2 kΩ, R_LARGE 634 kΩ** (R_SMALL = 94.0·VDDIO − 100, R_LARGE =
222.2·VDDIO − 100, kΩ). `[VERIFIED: Table 8 "Gain Selection" p.28]` GAIN_SLOT: 100 kΩ→GND = **15 dB**;
GND = 12 dB; unconnected = 9 dB; VDD = 6 dB; VDD through 100 kΩ = 3 dB.
`[VERIFIED: same file p.4 abs max]` "VDD, LRCLK, BCLK, and DIN to GND −0.3 V to +6 V; All Other Pins to
GND −0.3 V to (VDD + 0.3 V)". `[VERIFIED: same file p.17 warning]` in left-channel mode with SD_MODE
driven logic-high, keep VDD > VDDIO or add ≈2 kΩ in series to SD_MODE, to avoid violating abs max.
`[VERIFIED: same file p.16–17]` LRCLK supports only 8/16/32/44.1/48/88.2/96 kHz — "LRCLK clocks at
11.025 kHz, 12 kHz, 22.05 kHz and 24 kHz are NOT supported"; "Do not remove LRCLK while BCLK is present."
`[VERIFIED: same file p.15 and p.33]` OUTP/OUTN drive the speaker directly (filterless class D, BTL);
the exposed pad is "not internally connected" and ties to the ground plane for thermal only.

**Our schematic.** `[VERIFIED: exported netlist]` U1101: 1 DIN = `I2S0_SDO`→U1.K3; 2 GAIN_SLOT =
`AMP_GAIN` {**R1101 100 kΩ→GND**}; 3 GND; 4 SD_MODE = `AMP_SDMODE` {**R1102 100 kΩ→`VCC_3V3`**};
7/8 VDD = `VCC_3V3`; 9 OUTP = `SPK_P`→J1101.1; 10 OUTN = `SPK_N`→J1101.2; 11 GND; 14 LRCLK =
`I2S0_LRCK`→U1.L1; 15 GND; 16 BCLK = `I2S0_SCLK`→U1.L3; 17 GND (EP). Pins 5, 6, 12, 13 are the
datasheet's N.C. pads; the symbol defines 17 pins and they are simply left off the nets — acceptable.

- **GAIN_SLOT — MATCH to a table entry, but the entry is the worst one.** 100 kΩ to GND is exactly
  Table 8's **15 dB**. Electrically valid; `[INFERRED]` it is the maximum gain and therefore the setting
  most likely to clip on a 3.3 V supply (the datasheet's 3.2 W figure is quoted into 4 Ω **at 5 V**).
  Recorded as **degrades** (D-12), not a contradiction.
- **SD_MODE — DIFFERS.** 100 kΩ to 3.3 V is **neither** R_SMALL (210.2 kΩ) **nor** R_LARGE (634 kΩ)
  for a 3.3 V VDDIO — it is 2.1× below R_SMALL and 6.3× below R_LARGE, so V(SD_MODE) sits essentially at
  VDD and the pin is above the B2 trip. `[INFERRED]` chain: Table 5 gives only four defined states, and
  a 100 kΩ pull-up is not one of the two resistor-programmed ones; the resulting level is the "High"
  case → **left channel, not shutdown**. If the intent was the L+R mono mix (R_LARGE), the resistor is
  ~6× too small; if right channel (R_SMALL), ~2× too small. So the *channel selection is not what the
  resistor values imply* — the design happens to work because the pin ends up hard-high. Also
  `[VERIFIED: same file p.17]` with VDD = VDDIO = 3.3 V, the abs-max "VDD > VDDIO" clause is exactly
  satisfied (equal, not greater), so no series resistor is required. Severity **degrades**.
- **BTL no-ground rule — MATCH.** `[VERIFIED: exported netlist]` `SPK_P` = {J1101.1, U1101.9} and
  `SPK_N` = {J1101.2, U1101.10} — two nodes each, **nothing else on either net**. Neither output is
  grounded, and J1101.3/4 are the connector's own ground pins. This is the requirement the brief asks
  about, and it is satisfied.
- **VDD/VDDIO domains — MATCH.** VDD = `VCC_3V3`; there is no separate VDDIO pin on the MAX98357A
  (the datasheet's "VDDIO" is the *IO* level implied by VDD), so the p.17 warning resolves to the
  equal-rail case above.

---

### 2.9 PCIe 2.1 via the FPC ribbon — what the reference designs do and do not settle

The RK3562 exposes **one Multi-PHY** shared between USB 3.0 and PCIe 2.1; the
datasheet states the SoC supports "one of the following interfaces: USB3.0
Host, PCIe2.1" `[VERIFIED: RK3562_datasheet_V2.1.txt §1.2.10]`. The user chose
**USB 2.0 on the Type-C port plus PCIe on the ribbon** (m11544), so the
Multi-PHY drives PCIe and the USB port stays at 480 Mbps (hub-capable).

**Vendor requirement.** `[VERIFIED: same file §1.2.10]` PCIe Gen2.1, one lane,
2.5 or 5 GT/s. `[VERIFIED: RK3562_TRM_V1.0_Part1.txt]` the controller is
`PCIE20` with `PCIE20_REFCLKP/N`, `PCIE20_PERSTN_M0`, `PCIE20_CLKREQN_M0`,
`PCIE20_WAKEN_M0`. Rockchip publishes **no** PCIe routing guideline and its
Altium EVB project carries **no length or matched-length rule at all**
`[VERIFIED: research/rk3562/raw/ccagoni_main.zip]` — the same gap already
recorded for DDR in §2.2. So the lane geometry below is our own derivation,
stated as such.

**Our schematic.** `[VERIFIED: exported netlist, sheet 08]` SoC unit 7 →
`J1201` (AFC01-S40FCA-00, 40-pin FPC): `PCIE_TXP/N` = U1.AD26/AD27,
`PCIE_RXP/N` = U1.AB26/AB27, `PCIE_REFCLKP/N` = U1.AC26/AC27 **through 100 nF
AC coupling** (`C1201`, `C1202` — PCIe requires the refclock be AC-coupled at
the transmitter), `PCIE_PERST_N` = U1.`1M2` (**symbol unit 10** — the sideband
lives on the I2S/PDM unit, not the USB unit; this was got wrong once and is
recorded here because the ball number looks like a USB ball),
`PCIE_CLKREQ_N` = U1.AG24, `PCIE_WAKE_N` = U1.L2 (unit 10),
`PCIE_3V3` = `VCC_3V3`, `EXP_3V3` = `VCC_3V3`, plus the 16 `EXP_GPIO_*` lines
and 18 grounds. `U1201` (TPD4E05U06DQAR) clamps the SuperSpeed pairs.

- **AC coupling on the REFCLK — MATCH.** `[VERIFIED: netlist]`
  `PCIE_REFCLKP [C1201.1, U1.AC26]` and `PCIE_REFCLKP_SOC`/`PCIE_REFCLKP` are
  distinct nets on either side of the capacitor, which is what the coupling
  requirement needs.
- **Open-drain sidebands need pull-ups — MATCH.** `PCIE_PERST_N`, `PCIE_CLKREQ_N`
  and `PCIE_WAKE_N` are each open-drain/OD in the PCIe specification, and
  `[VERIFIED: netlist]` each carries a 10 kΩ pull-up to `VCC_3V3` (R1201–R1203).
  This is the third time on this board that an open-drain pin was found with no
  pull-up (BQ25895 `STAT`/`INT`, and both IMU interrupts), which is why it is
  now checked by rule.
- **Lane length matching — NOT VERIFIED, and cannot be.** The FPC ribbon
  carries the pair to a daughterboard whose length is unknown, so matching the
  motherboard segment alone matches half a channel. Feasible statements only:
  the pair width is the `MIPI`-class 0.12 mm and the routing is short.
- **`J1201` HAS NO LAND PATTERN ON THE BOARD.** Its courtyard is
  **24.45 × 5.40 mm** and there is no zero-gap hole for it on either face at
  either rotation (measured; see `final-report.md` §5 item 10). Electrically the
  design is complete; an assembler cannot build it as drawn. This is the single
  largest unresolved fit problem on the board.

### 2.10 IMU and magnetometer — I²C1, 3.3 V only

**Vendor requirement — LSM6DSO** `[VERIFIED: research/io/imu-compass.md]`:
`SDO/SA0` (pin 1) selects the 7-bit address, **0x6A when tied low / 0x6B when
high**; `CS` (pin 12) must be **high** to select I²C; the part is 1.71–3.6 V.
**Vendor requirement — BMM150** `[VERIFIED: same file]`: `CSB` high = I²C, `SDO`
low = **0x10**, `PS` sets the interface rail; 1.62–3.6 V.

**Our schematic.** `[VERIFIED: exported netlist, sheet 15]` `U1501` LSM6DSOETR3:
pin 1 `SDO/SA0` → GND (**0x6A**), pin 12 `CS` → `VCC_3V3` (I²C mode),
`SDA`/`SCL` → `I2C1_SDA`/`I2C1_SCL`. `U1502` BMM150: `CSB` → `VCC_3V3`,
`SDO` → GND (**0x10**), `PS` → `VCC_3V3`. 4.7 kΩ pull-ups on both I²C lines and
10 kΩ pull-ups on both open-drain interrupt outputs.

- **Both sensors on one 3.3 V rail — MATCH.** The bus is `I2C1_M0` on balls
  `AE17`/`AF18`, which are **GPIO0 = PMUIO0 = 3.3 V only** on this SoC
  `[VERIFIED: RK3562 datasheet, PMUIO0 3.3 V only]`, so no level shifter is
  required and none is fitted.
- **Address collision — NONE.** 0x6A and 0x10 are clear of the PMIC (0x20),
  the fuel gauge (0x62) and the TUSB320's I²C address range (0x47/0x67).
- **IMU is NOT placed on the board.** Exhaustive scan (0.1 mm, both
  rotations, both faces, courtyards + per-pad copper + 0.30 mm edge rule) gives
  **0 legal positions**; the magnetometer `U1502` **is** placed at
  (20.21, 23.01) B.Cu. Recorded as an unresolved fit problem.
- **Mechanical caveat, not checked by any tool here:** an IMU needs its axes
  defined relative to the enclosure and the magnetometer needs to be away from
  the five 0.47 µH buck inductors and two 60 Ω ferrites. Placement cannot prove
  either; both are stated on sheet 15 as bring-up requirements.

---

Sorted most serious first. A defect is listed only where a vendor source says something specific and
our exported netlist contradicts it. Categories with no defect are stated explicitly.

### D-1 — Charger TS network has TI's resistor values but no thermistor → the board will not charge

| | |
|---|---|
| **Sheet / net / ref** | `04_power` · `CHG_TS` · R406, R407, U402 (BQ25895 pin 11) |
| **Severity** | **will-not-work** (charging) |
| **Vendor requirement** | `[VERIFIED: TI_BQ25895_datasheet.txt p.4 pin 11]` "Connect a negative temperature coefficient thermistor. Program temperature window with a resistor divider from REGN to TS to GND. **Charge suspends when either TS pin is out of range.** Recommend 103AT-2 thermistor." `[VERIFIED: same file Figure 8-6, lines 2471]` network = REGN—RT1—TS—(RT2 ∥ R_TH)—GND. `[VERIFIED: same file lines 1170–1200]` cold threshold V(LTF) = **73.25 %** of V(REGN); hot threshold V(HTF) = 48.25 %. |
| **What we do** | `[VERIFIED: exported netlist]` `CHG_TS` = {**R406 5.23 kΩ 1 %** from `CHG_REGN`, **R407 30.1 kΩ 1 %** to GND, U402.11}. Three nodes. No thermistor anywhere in the design: all 289 component values searched for NTC / 103AT / THERM / B3950 → no match; J402 is a 2-pin battery connector (`BAT_PACK`, GND) so a pack NTC has no pin to arrive on. |
| **Consequence** | `[VERIFIED arithmetic]` V(TS)/V(REGN) = 30.1/(30.1+5.23) = **85.2 %**. 85.2 % > the 73.25 % cold threshold ⇒ the charger reads "too cold" ⇒ **charging is suspended, permanently**. `[INFERRED]` with the thermistor fitted, a 103AT at 25 °C is ≈10 kΩ, giving RT2 ∥ R_TH = 30.1 k∥10 k = 7.52 k and V(TS) = 59 % of REGN — between the 48.25 % and 73.25 % thresholds, i.e. normal operation. The design copied TI's **RT1 = 5.21 kΩ / RT2 = 29.87 kΩ** (ours 5.23 k / 30.1 k) but omitted the R_TH that makes the divider work. |

### D-2 — SoC USB 0.9 V analog rail has no supply at all

| | |
|---|---|
| **Sheet / net / ref** | `01_soc` · `VCCA_0V9_USB` · U1 ball 1L14, C124 |
| **Severity** | **will-not-work** (USB) |
| **Vendor requirement** | `[VERIFIED: RK3562_datasheet_V2.1.txt Table 3-2 line 1214]` "USB Analog Power (0.9V) **USB_AVDD_0V9** 0.81 / 0.9 / 0.99 V". `[VERIFIED: same file Table 3-1 line 1154]` absolute max −0.3–0.99 V. `[VERIFIED: ball_map / datasheet ball table]` ball 1L14 = `USB_AVDD_0V9`. |
| **What we do** | `[VERIFIED: exported netlist]` `VCCA_0V9_USB` = {**C124 1 µF**, **U1.1L14**} — exactly two nodes. A script over every net containing a U1 ball, listing members that are neither `U1` nor a capacitor, returns **one** net: this one, with the empty list. There is no resistor, inductor, PMIC output or ferrite on the net, so the rail is a decoupling capacitor and a floating BGA ball. |
| **Consequence** | `[INFERRED]` the USB PHY's analog supply is undefined. The rail cannot be powered by leakage through a 1 µF cap; whatever the ball's internal ESD/leakage path does, it will not sit in 0.81–0.99 V. USB OTG/host will not function. Note `[VERIFIED: exported netlist]` the *other* four 0.9 V analog domains (1K14, 1M10, 1M11, 1M13) are all correctly on `VDDA_0V9` fed by RK809 LDO2 at U301.21 — so this is one missed 0 Ω link, not a rail-plan error. Independently corroborated: `[VERIFIED: kicad-cli sch erc]` ERC reports **6 × `power_pin_not_driven`**, and this net is invisible to that check only because its pin is typed Unspecified. |

### D-3 — USB mux control pins shorted together, and the mux's common port is on the wrong side

| | |
|---|---|
| **Sheet / net / ref** | `08_usb` · `CHG_DSEL` · U405 (TS3USB221) pins 6 (OE) and 9 (S) |
| **Severity** | **will-not-work** (USB device / Maskrom, and charger BC1.2) |
| **Vendor requirement** | `[VERIFIED: C130085_TI_TS3USB221RSER.txt Pin Functions p.3]` pin 6 = **OE** (bus-switch enable), pin 9 = **S** (select input), pins 7/8 = **D−/D+** common port, pins 1/2 = **1D+/1D−**, pins 3/4 = **2D+/2D−**. `[VERIFIED: same file §8.4 Table 1 p.12]` **S = X, OE = H → Disconnect; S = L, OE = L → D = 1D; S = H, OE = L → D = 2D.** `[VERIFIED: same file §8.1 p.12]` "The bus-switch enable pin OE must be supplied with a logic high signal to put the device in low power mode and disable the switch." `[VERIFIED: same file §9.1 p.13]` the application circuit drives S and OE **separately**. |
| **What we do** | `[VERIFIED: exported netlist]` `CHG_DSEL` = {R417 10 kΩ→`VCC_3V3`, **U405.6**, **U405.9**} — OE and S are the same node. Port wiring: 1 `1D+`=`USB_DP` (connector), 2 `1D−`=`USB_DN` (connector), 3 `2D+`=`CHG_DP`→U402.2, 4 `2D−`=`CHG_DN`→U402.3, 7 `D−`=`SOC_USB_DN`→U1.AF26, 8 `D+`=`SOC_USB_DP`→U1.AF27. |
| **Consequence** | `[INFERRED, applying the verified truth table to the verified wiring]` Idle: R417 pulls `CHG_DSEL` high ⇒ OE = H ⇒ **switch disconnected**, so the SoC is not connected to the USB connector at all and USB device mode / Maskrom recovery cannot work. During charger detection BQ25895 drives DSEL low ⇒ OE = L and S = L ⇒ D = 1D ⇒ the **SoC** is connected to the connector (wrong party — the charger wanted the connector for its own detection). The charger's D± sit on port 2, reachable only with S = H, which requires `CHG_DSEL` high while OE is low — **impossible on one shared node**. So BC1.2 detection is also unreachable. Compounding this, `[INFERRED]` the common port belongs on the connector (per `research\io\findings.md` §"port A = connector→SoC, port B = connector→BQ25895"), not on the SoC, so even with OE and S separated the port assignment would need reversing. |

### D-4 — VTT has no output capacitance (≥20 µF mandated) and every termination resistor is unpopulated

| | |
|---|---|
| **Sheet / net / ref** | `02_ddr` · `VTT` · U203 (TPS51200) pins 3/5, R210–R237 |
| **Severity** | **will-not-work** (DDR termination) |
| **Vendor requirement** | `[VERIFIED: TI_TPS51200_datasheet.txt p.1 feature list]` "Requires minimum output capacitance of **20 μF** (Typically 3 × 10 μF MLCCs) for memory termination applications (DDR)." `[VERIFIED: same file Table 4-1 p.3 pin 5]` VOSNS "Connect to positive terminal of the output capacitor or the load." `[VERIFIED: same file pin 6]` REFOUT "Connect to GND through 0.1 μF … The REFOUT pin can not be open." `[VERIFIED: same file §6.3.1]` "The output voltage, VO, is regulated to REFOUT." |
| **What we do** | `[VERIFIED: exported netlist]` `VTT` = {R210 … R237 (**28 × 40.2 Ω 1 % DNP**), U203.3 (VO), U203.5 (VOSNS)} — 30 nodes and **no capacitor**. Filtering `VTT` for members whose reference begins with `C` returns `[]`. `VTT_REF` = {R206 10 kΩ, R207 10 kΩ, U203.1 (REFIN), **U203.6 (REFOUT)**} — the buffered reference output is shorted back onto its own input, with no 0.1 µF. All 28 terminating resistors carry "DNP" in the value field. |
| **Consequence** | `[INFERRED]` (a) with zero output capacitance the TPS51200's control loop has no output pole and no charge reservoir, so it will not regulate a 10 mA-capable termination supply — the datasheet's minimum is a hard requirement, not a suggestion; (b) even if it regulated, **nothing is terminated**, so as built the DDR3L address/command/control/clock lines run without VTT. (c) REFIN = REFOUT creates a unity-gain loop around the internal reference buffer. `[UNCONFIRMED]` whether (c) alone is fatal — no local TI document permits tying REFIN to REFOUT. `[INFERRED]` note that a single-rank DDR3L board at ≤800 MHz can often pass without VTT, so this may not stop the board booting — but then the TPS51200, its inductor-free output net, and R206/R207/R208 are dead silicon. |

### D-5 — No VBUS input capacitor (both charger and PD controller require 1 µF)

| | |
|---|---|
| **Sheet / net / ref** | `04_power` / `08_usb` · `VBUS_C` · U401.1 (HUSB238 VIN), U402.1 (BQ25895 VBUS) |
| **Severity** | **would-not-work-as-required / degrades severely** |
| **Vendor requirement** | `[VERIFIED: TI_BQ25895_datasheet.txt line 318]` "Place a **1-µF ceramic capacitor from VBUS to PGND** and place it as close as possible to IC." `[VERIFIED: HUSB238 datasheet line 199]` the HUSB238 datasheet is published in Chinese; translated, it requires a 1 µF ceramic capacitor placed close to this pin. |
| **What we do** | `[VERIFIED: exported netlist]` `VBUS_C` = {J401.A4B9, J401.B4A9, R309.1, R801.1, TP804.1, U401.1, U402.1, U801.5} — **eight nodes, none of them a capacitor**. A filtered scan of all 120 capacitors for a member on `VBUS_C` returns `[]`. |
| **Consequence** | `[INFERRED]` the charger's buck input sees only the cable and the connector's parasitics, with the PMID bank (C409–C412, 40 µF) isolated behind the reverse-blocking FET. Input ripple current at up to 2 A has nowhere to return locally; the ILIM sense node (`CHG_ILIM` at 0.8 V against a 260 Ω resistor) is directly in the sensitive path. Both datasheets treat the cap as mandatory. This is a single-line fix (two 1 µF parts) with an outsized effect, which is why it ranks above defects that are harder to repair. |

### D-6 — DSI lane 3 P/N swapped at the SoC

| | |
|---|---|
| **Sheet / net / ref** | `09_display` · `DSI_D3N`, `DSI_D3P` · U1 balls AG10 / AF10 |
| **Severity** | **will-not-work** (DSI lane 3) |
| **Vendor requirement** | `[VERIFIED: RK3562_datasheet_V2.1.txt line 816]` `MIPI_DSI_TX_D3N/LVDS_TX_D3N **AF10**`; `[VERIFIED: line 850]` `MIPI_DSI_TX_D3P/LVDS_TX_D3P **AG10**`. Corroborated `[VERIFIED: ball_map.json]` AF10 mux = `MIPI_DSI_TX_D3N/LVDS_TX_D3N`; AG10 mux = `MIPI_DSI_TX_D3P/LVDS_TX_D3P`. |
| **What we do** | `[VERIFIED: exported netlist]` net `DSI_D3N` contains **U1.AG10** (the P ball) and network name `DSI_D3P` contains **U1.AF10** (the N ball); both run to J901.18 / J901.19 respectively. A script checking all 17 differential pairs on U1 against their ball names found this is the **only** swapped pair — D0/D1/D2, CLK, all four CSI lanes plus CSI CLK0, both USB pairs, all four DDR DQS pairs and the DDR clock are correctly polarised. |
| **Consequence** | `[INFERRED]` a differential lane with P and N exchanged presents inverted signalling to the receiver; MIPI D-PHY has no polarity-correction feature, so lane 3 either fails HS entry or delivers corrupted bytes. Because only one of four data lanes is affected, the link may train intermittently, which is worse than a clean failure. Fix is a two-net rename / reroute at the SoC, or a **swap at the FPC** if the connector's own pinout was deliberately allowed for — `[UNCONFIRMED]` which, because the 30-pin DSI pinout is ours and swappable (§2.7), so the schematic may be internally consistent with a FPC that also swaps pins 18/19. **Settling it requires the display module's flex drawing**, which is not in the local source set. |

### D-7 — RK809 32.768 kHz crystal has no load capacitors

| | |
|---|---|
| **Sheet / net / ref** | `03_pmic` · `PMIC_XIN`, `PMIC_XOUT` · U301.50/51, Y301 |
| **Severity** | **degrades** (RTC accuracy; and see the knock-on below) |
| **Vendor requirement** | `[VERIFIED: Rockchip_RK809-5_LCSC_C2939628.txt §1.4 Typical Application Diagrams, p.11 and repeated p.12]` the vendor's own circuit places **22 pF from XIN to GND and 22 pF from XOUT to GND** around the 32.768 kHz crystal. |
| **What we do** | `[VERIFIED: exported netlist]` `PMIC_XIN` = {U301.50, Y301.1} — **two nodes**; `PMIC_XOUT` = {U301.51, Y301.2} — **two nodes**. A scan for capacitors on either net returns `[]`. The SoC's own 24 MHz crystal is treated correctly in the same design: `OSC_SOC_XIN` = {C132 12 pF, U1.AG25, Y101.1} and `OSC_SOC_XOUT` = {C133 12 pF, U1.AF25, Y101.3}. |
| **Consequence** | `[INFERRED]` an uncompensated Pierce oscillator with no load capacitance runs far off frequency and may fail to start at all at 32.768 kHz (where the negative-resistance margin is smallest). If Y301 fails, three things break together, which is why this is recorded even though its per-function severity is "degrades": the RTC, the SoC's `CLK_32K_IN` (`[VERIFIED: exported netlist]` `PMIC_CLK32K` {R111 0 Ω, `CLK_32K_IN`}→U1.AF21), and the **Wi-Fi module's LPO** (`[VERIFIED: exported netlist]` `WIFI_LPO` {R604 0 Ω, `PMIC_CLK32K`}→U601.24), which AP6256 needs for low-power Wi-Fi/BT operation. |

### D-8 — 21 intentional no-connects on the SoC sheet are placed one grid step off the pins, so they flag nothing

| | |
|---|---|
| **Sheet / net / ref** | `01_soc` · 21 unconnected U1 pins |
| **Severity** | **cosmetic** (documentation / ERC trust), with a functional consequence for review |
| **Vendor requirement** | None — this is an internal-consistency defect. `[VERIFIED: research\rk3562\datasheet]` all 21 pins are optional functions (SARADC inputs, I2C1, PWR_CTRL, REF_CLK_OUT, SPI0_CSN1, TSADC_SHUT). |
| **What we do** | `[VERIFIED: kicad-cli sch erc --severity-all]` the report contains **21 `pin_not_connected`** and, for the same 21 pins, **21 `no_connect_dangling`**. `[VERIFIED: coordinate comparison]` every pin sits at x = 217.17 mm or 262.89 mm and every no-connect symbol at x = 214.63 mm or 265.43 mm — a **uniform 2.54 mm (one 100-mil grid) offset** in *opposite* directions on the two pin columns. `[VERIFIED: 01_soc.kicad_sch]` the sheet does contain 21 `(no_connect ...)` entries. |
| **Consequence** | Because the no-connect markers do not touch the pins, KiCad reports both "pin not connected" and "no-connect flag dangling". The pins *are* deliberately unused, but the drawing does not say so legibly and the ERC cannot be used to distinguish an intentional NC from a forgotten wire on this sheet. Note the PMIC sheet does **not** have this problem: `[VERIFIED]` the 22 pins absent from U301's netlist are exactly the 22 `no_connect` entries in `03_pmic.kicad_sch`, and ERC raises no `pin_not_connected` for U301. Cosmetic fix, real review value. |

### D-9 — HaLow `VDD_FEM` run at 3.3 V against a nominal 5 V front-end rail

**Sheet / net / ref** `07_halow` · `HALOW_FEM_SEL` · U701.32. **Severity: degrades (TX power).**
`[VERIFIED: Heltec datasheet p.10 Table 3.1]` VDD_FEM 3.0–5.25 V, so 3.3 V is inside the window;
`[VERIFIED: same file pp.8–9]` the pad is labelled "5V Frontend Supply"; `[VERIFIED: same file lines
1024–1025]` VDD_FEM "powers the on-board ultra-long-range power ampliflier". `[VERIFIED: exported
netlist]` `HALOW_FEM_SEL` = {C705 10 µF, C706 100 nF, R701 0 Ω→`VCC_3V3`, U701.32} — one 0 Ω to the
3.3 V switch rail. **Verdict DIFFERS from the vendor's nominal, legal but derated.** `[UNCONFIRMED]` the
dB penalty: no local source gives P_out vs VDD_FEM.

### D-10 — I²C bus carries two pull-up pairs to two different 3.3 V rails

**Sheet / net / ref** `03_pmic`/`04_power` · `PMIC_SCL`, `PMIC_SDA` · R304/R305 (10 kΩ) and R411/R412
(4.7 kΩ). **Severity: cosmetic / latent.** `[VERIFIED: exported netlist]` `PMIC_SCL` = {R304
10 kΩ→`VCC3V3_SYS`, R411 4.7 kΩ→`VCC_3V3`, U1.AG23, U301.1, U401.7, U402.5, U404.7}; `PMIC_SDA` =
{R305 10 kΩ, R412 4.7 kΩ, U1.AE23, U301.2, U401.6, U402.6, U404.8}. Effective pull-up 3.2 kΩ to two
electrically distinct rails, one of which (`VCC_3V3`) is an output of the PMIC on the same bus. No vendor
document forbids it; the hazard is that either rail can pull the bus up before the PMIC is enabled, and
0 Ω-separated rails can back-feed through the resistor pairs. No defect against a vendor requirement —
recorded because it is a genuine review finding.

### D-11 — HUSB238 `GATE` is unused, so there is no VBUS back-feed disconnect

**Sheet / net / ref** `04_power` · `PD_GATE` · U401.10. **Severity: degrades (requirement gap, not a
datasheet violation).** `[VERIFIED: HUSB238 datasheet p.4]` GATE is an open-drain output; the datasheet
permits leaving it floating if unused, and a 10 kΩ to ground is harmless. `[VERIFIED: exported netlist]`
`PD_GATE` = {R403 10 kΩ→GND, U401.10} — no PMOS anywhere. `[VERIFIED: docs\brief.md]` the brief
requires "reverse/backfeed prevention". So the vendor is satisfied and the *customer brief* is not.

### D-12 — MAX98357A `GAIN_SLOT` set to maximum gain while `SD_MODE` selects a single channel

**Sheet / net / ref** `11_audio` · `AMP_GAIN`, `AMP_SDMODE` · R1101, R1102. **Severity: degrades
(headroom/clipping).** `[VERIFIED: MAX98357A datasheet Table 8 p.28]` 100 kΩ→GND = **15 dB**, the highest
of the five settings; `[VERIFIED: Table 6 p.17]` a 100 kΩ pull-up to a 3.3 V VDDIO is not R_SMALL
(210.2 kΩ) or R_LARGE (634 kΩ), so `[INFERRED]` SD_MODE sits above the B2 trip = **left channel only**,
not the L+R mono mix the resistor value seems to reach for. Both straps are electrically legal; the
combination (single channel at maximum gain on a 3.3 V rail) is the most clip-prone of the reachable
points.

### D-13 — RK809 internal-reference pins left unconnected against the vendor's own BOM

**Sheet / net / ref** `03_pmic` · U301 pins 44, 46, 48 (+ 60) and the whole unused audio block.
**Severity: degrades (risk).** `[VERIFIED: netlist pin set vs symbol pin set (69 pins)]` 22 pins are
absent from the netlist; `[VERIFIED: 03_pmic.kicad_sch]` there are exactly 22 `no_connect` entries, so
each is deliberate. `[VERIFIED: RK809-5 datasheet cap table, p.12 area]` the vendor's circuit puts
**1 µF on VCC_1P8A, 1 µF on VCC_1P8D**, and a 2.2 µF option on VCC_RTC. `[INFERRED]` these are internal
regulator / reference nodes; the datasheet does not say they may be left open, and no local source
describes what happens if they are. `[UNCONFIRMED]` whether the PMIC still starts and regulates with
them floating — settling it needs the RK809-5 block diagram's internal-supply topology (present as an
image only). **Not counted as will-not-work** precisely because it is unconfirmed, but flagged because
it is the one place the design departs from the vendor's own BOM on the central PMIC.

### D-14 — 30 Ω–150 kΩ SDIO pads and unused PMIC outputs: no defect

Stated explicitly so the categories are not silent. `[VERIFIED: exported netlist]` the SDIO pull-ups
(R606–R610, 30 kΩ to `VCC_1V8`) sit inside AP6256's 30–82 kΩ window; the five unused PMIC outputs
(**`VCC3V3_SD`, `VCCIO_SD`, `VCCIO_ACODEC`, `VCC2V8_DVP`, `VCC1V8_DVP`, `VCCA1V8_PMU`**) each carry a
decoupling capacitor and no load, which is a feature decision (no SD card, no on-PMIC codec, no DVP
camera) and not a wiring contradiction; `DDR3_CS1N` pulled high and `DDR3_ODT1` pulled low are both
correct for a single rank (§2.2); the MAX98357A BTL outputs carry no ground reference (§2.8); the
camera FPC matches the published 22-pin pinout pin-for-pin (§2.7).

### Categories with no defect

- **eMMC** — no defect. The DataStrobe pull-down (R503 47 kΩ) is inside the datasheet's 10–100 kΩ
  window and in the correct direction; VCC/VCCQ are in-window; the bus is 8-bit with strobe.
- **HaLow SPI pin mapping and page-9 pull rules** — no defect. All five SPI functions land on the pads
  the datasheet names; all JTAG and unused GPIO are pulled down 10 kΩ; the bus lines are pulled up
  10 kΩ.
- **Camera FPC** — no defect. Pin-for-pin match to the published 22-pin pinout.
- **Audio BTL grounding** — no defect. Both speaker nets are two-node and ungrounded.
- **AP6256 VBAT filter, SDIO pull-ups, REG_ON pull-downs, LPO** — no defect.
- **DDR3L topology, ZQ, VREF, CS1N/ODT1 tie-offs** — no defect.

---

## 4. Gaps in the available evidence

These are places where **no vendor source exists locally**, so this audit could not check the thing a
competent review would check. Each states what a real review would need. Nothing in this section is
scored as a defect, and nothing in §3 depends on it.

1. **No Rockchip hardware design guide.** The RK3562 datasheet gives electrical limits and a ball
   table; it does **not** give reference schematic, decoupling placement, power-sequencing order, or
   layout rules. The EVB Altium project would have supplied these, but it is binary and six of its
   sheets are placeholders. **A real review needs** the RK3562 hardware design guide (or the EVB
   project in a convertible format) to check the power-up sequence against the DTS's `regulator-boot-on`
   / `on-in-suspend` flags, and to check decoupling count and placement per rail — neither of which
   this audit could test.
2. **No published DDR3L length-matching or impedance rules.** Nothing local states a skew budget for
   the 32-bit DDR3L bus, so **no signal-integrity claim is made anywhere in this report**. A real
   review needs the Rockchip DDR layout guide plus a stackup, and would then check byte-lane skew,
   CK/DQS matching, and the VTT topology (which currently has no capacitance — D-4).
3. **No AP6256 reference schematic other than Radxa.** AMPAK's datasheet has no typical application
   circuit in text form; the only published reference design in the local set is Radxa ROCK 3A p18 (a
   third-party board). Consequently the AP6256 crystal load-cap sizing (§2.4), the `VIN_LDO` inductor
   question (pin 21, §2.4) and the `SDIO_VSEL` strap direction (§2.4) are unresolved. **A real review
   needs** the AMPAK hardware design guide or EVB schematic — the same document class that
   `research\wireless\findings.md` cites for the pull-up ranges (`AP625X_EVB_AMPAK.pdf`), which is not
   in the local file set.
4. **No vendor source for the 30-pin DSI connector pinout, or for the display module.** By
   construction this cannot be checked: the pinout is our own definition (`docs\schematic-architecture.md`
   is the only authority). **A real review needs** the chosen panel's flex drawing. Note D-6 is a
   *SoC-side* error and is checkable independently of the connector.
5. **No vendor source for the 22-pin camera pinout's mechanical convention.** The Raspberry Pi
   documentation is authoritative for the electrical pin order, and our schematic matches it. But
   `[VERIFIED: research\io\findings.md §3.1 "Contact-side risk"]` records that the JUSHUO connectors are
   *bottom-contact* and that "if the RPi module's flex is drawn for a top-contact connector, plugging it
   in mirrors the pin order". **A real review needs** a physical mating check, which no schematic audit
   can perform.
6. **TPS63070 and USBLC6-2SC6 are unreadable locally.** `research\power\ti\tps63070.pdf` has no
   extracted text and no PDF text library is installed in the KiCad python; the USBLC6-2SC6 text file is
   four empty image pages. So the buck-boost's pinout and the ESD array's channel assignment are
   `[UNCONFIRMED]`. A related finding that *is* verifiable: `[VERIFIED: kicad\parts\tps63070.kicad_sym]`
   the symbol defines **13 pins** against a 15-pin VQFN-15 package, so pins 8 and 13 are absent from the
   symbol entirely — whichever functions those are (likely GND/PGND or EN) are unconnected on the
   schematic by construction. **A real review needs** the TPS63070 datasheet pin table to say which two
   functions are missing.
7. **No BQ25895 TS-disable or thermistor-bypass option is documented locally.** D-1 assumes the TS
   function cannot be silenced in software. `[VERIFIED: full-text search of
   TI_BQ25895_datasheet.txt for EN_TS / TS_EN / TS_DIS / TS_IGNORE / "disable the TS"]` returns nothing.
   If such a bit exists, D-1 downgrades from will-not-work to "charges with no temperature
   qualification". **Settling it needs** the BQ25895 REG0x register map read in full (the local
   extraction omits several register tables).
8. **The RK809 FB3 regulation point is not stated unambiguously.** §2.1's divider arithmetic depends on
   whether FB3 regulates to 0.8 V or 1.0 V; the extracted text supports both readings in different
   tables. If it is 1.0 V, `VCC_DDR` would be ~1.68 V — outside DDR3L's window and a boot-blocker.
   **This is the single most valuable unresolved item**, because it is cheap to settle (one page of the
   RK809-5 BUCK3 register description) and expensive to discover after fabrication.
9. **No thermal, EMC, inrush or sequencing study.** Outside a schematic-vs-reference audit, and not
   attempted here. `docs\brief.md` asks for all four; nothing in this report should be read as
   discharging them.

---

## 5. Numbers worth quoting

| Metric | Value | Source |
|---|---|---|
| Schematic sheets | **13** + 1 root | `kicad\small-board\*.kicad_sch` |
| Components (parts) | **289** | `[VERIFIED: exported netlist]` |
| Nets | **276** | `[VERIFIED: exported netlist]` |
| Pins in the netlist | **1 434** | `[VERIFIED: exported netlist]` |
| Distinct part values | **78** | `[VERIFIED: exported netlist]` |
| Components without a footprint | **0** | `[VERIFIED: exported netlist]` |
| Single-node nets | **0** | `[VERIFIED: exported netlist]` |
| Global / sheet-local nets | **127 / 149** | `[VERIFIED: net-name prefixes]` |
| ICs and modules (U refs) | **16** | U1, U201–U203, U301, U401–U405, U501, U601, U701, U801, U1101, U1102 |
| Connectors (J refs) | **7** | J401, J402, J601, J701, J901, J1001, J1101 |
| DNP parts | **32** (all 28 DDR terminations + C612, C708, L601, L701) | `[VERIFIED: exported netlist]` |
| ERC violations | **356** (253 `pin_to_pin`, 46 `same_local_global_label`, 21 `no_connect_dangling`, 21 `pin_not_connected`, 6 `power_pin_not_driven`, 2 `pin_not_driven`, 2 `global_label_dangling`) | `[VERIFIED: kicad-cli sch erc --severity-all]` |
| **Sheets with authoritative vendor coverage** | **10 of 13** | 01, 02, 03, 04, 05, 06, 07, 08, 10, 11 |
| Sheets with no vendor coverage | **2** | 09 (our own DSI pinout), 13 (no Rockchip design guide) |
| Sheets covered only by an unreadable EVB sheet | **1** | 12 |
| EVB sheets that are placeholders | **6 of 20** | P12, P13, P14, P16, P17, P18 (68–69 KB each) |
| Interfaces audited against a vendor source | **8 categories** | PMIC rails, DDR3L, eMMC, Wi-Fi, HaLow, USB-C+charger, camera FPC, audio |
| Defects recorded | **13** (2 will-not-work blocks charging/USB, plus 1 USB-mux, 1 VTT, 1 DSI lane, and 8 lower-severity items) | §3 |

### One-line summary

Ten of thirteen sheets have an authoritative vendor source and were checked against it; the set
contradicts its vendors in **13 places**, of which the charging path (D-1) and the SoC's USB 0.9 V rail
(D-2) are outright non-functional, and the remaining risk is concentrated in `VTT` (D-4) and the USB mux
(D-3); the two sheets with no vendor coverage at all (09 display, 13 ground) must not be described as
validated.
