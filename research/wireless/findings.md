# Wireless design-in research — RK3562 board

**Scope.** (A) AMPAK **AP6256** 1T1R 802.11ac + BT 5.4 module (LCSC **C5248079**) — full design-in.
(B) Taixin **TXW8301 / TX-AH-Rx00P** 802.11ah (HaLow) module — optional, with a USB-vs-SDIO verdict.
(C) Antenna connectors, 2.4/5 GHz FPC antenna, 868 MHz antenna, with real prices/stock.
(D) India 865–868 MHz regulatory constraints.

**Tagging.** `[VERIFIED: <file>, p<page>]` = read directly out of the cited file, page = **PDF page**.
`[INFERRED]` = engineering conclusion drawn from verified facts (arithmetic / standard practice).
`[UNCONFIRMED]` = could not be established from any primary source; do not design against it.

**Bottom line.**
1. AP6256 is fully designable today: all rails, pins, clock, enable polarity and antenna port are in the
   public datasheet, and the missing passive values are recoverable from Radxa's published RK3566
   reference schematics. The one hard requirement people get wrong: it needs an **external 37.4 MHz
   crystal**, not 26 MHz, and not a host-supplied clock.
2. TXW8301 **over USB is designable** — the vendor Linux driver contains a real, registered USB driver
   (0xA012:0x4002/0x4104/0x8400), and Taixin's own dev board documents a USB bring-up path. The catch is
   throughput: the module's USB is **Full-Speed only (~5 Mbps typical)**, so USB throws away most of the
   HaLow PHY. SDIO is the better host interface.
3. **LCSC C9900047589 (the "TXW8301" code in the brief) does not exist** — LCSC returns "Page Not Found".
   The TXW8301 must be bought from Taixin or a distributor; it is not an LCSC line item.

---

## 1. AMPAK AP6256

### 1.1 Which document is authoritative

Two copies of the datasheet are in `pdf/`:

| File | Doc no. / rev | Verdict |
|---|---|---|
| `AP6256_datasheet_EN_AMPAK.pdf` (45 pp) | **C-RD-047H, REVISION 5.0(WEB), July 24th 2026** | **authoritative, cite this** |
| `AP6256_LCSC_datasheet.pdf` (42 pp) | C-RD-047F, REVISION 2.8, Jul 15th 2021 | superseded — do **not** use |

Rev 2.8 is actively misleading: it quotes VBAT max **4.8 V** (rev 5.0: **4.4 V**), Bluetooth **5.2**
(rev 5.0: **5.4**), and it contains **zero** occurrences of "37.4" because the 37.4 MHz crystal
specification was only added in rev 3.3 (2023/09/01). See the rev-5.0 revision history,
`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p3]`.

### 1.2 Supply rails and current

| Parameter | Min | Typ | Max | Source |
|---|---|---|---|---|
| VBAT | **3.0 V** | 3.3 V | **4.4 V** | `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p9 §2.2.2]` |
| VDDIO (I/O rail) | 1.6 V | 1.8 V or 3.3 V | 3.6 V | same |
| VBAT current | — | **1 A peak** @ VBAT = 3.3 V | — | same |
| Operating / RF-guaranteed temp | −30 °C module | — | +85 °C; RF only guaranteed −20…+75 °C | `[VERIFIED: …p9 note 3]` |

The datasheet note reads verbatim: *"The optimal RF performance specified in the data sheet, however, is
guaranteed only −20 °C to +75 °C and 3.2V < VBAT < 4.4V without derating performance."*
`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p9]`

**Current-draw gap (documented, not a guess).** The 1 A peak figure is the **only** current number in all
45 pages. A full-text scan of every page finds no average, RX, TX, or sleep current table.
`[VERIFIED: absence — full-text scan of AP6256_datasheet_EN_AMPAK.pdf, all 45 pp]`
→ For the power budget you must either measure, or ask AMPAK under NDA. Do not publish an "average
current" for AP6256 from public data.

**Logic levels.** VDDIO = 1.8 V: VIL/VIH = 0.35×/0.65× VDDIO. VDDIO = 3.3 V: VIL 0.80 V / VIH 2.0 V.
VOL/VOH = 0.4 V / VDDIO − 0.4 V at 2 mA, either rail.
`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p9]`

**Consequence `[INFERRED]`:** 1 A peak on 3.3 V means the rail needs bulk capacitance and a low-DCR path,
not a 0402 bead — see the verified reference filter in §1.9. Also, because the module buck-converts VBAT
internally (pins 21/23 `VIN_LDO` / `VIN_LDO_OUT`, "Internal Buck voltage generation pin"), do **not**
back-feed those pins from an external 1.1 V supply.

### 1.3 Host interfaces

| Interface | Detail | Source |
|---|---|---|
| Wi-Fi | **SDIO v3.0** (compatible SDIO v2.0 host) | `[VERIFIED: …p7 §1.2]` |
| BT HCI | **UART, up to 4 Mbps** | `[VERIFIED: …p7, p36 §8.4]` |
| BT audio | **PCM** | `[VERIFIED: …p7, p33–35 §8.3]` |
| Bluetooth version | **Core 5.4**, Class 1 or Class 2 TX, eSCO, AFH | `[VERIFIED: …p7 §1.2]` |

There is **no USB and no SPI** on AP6256. `[VERIFIED: pin table, p16–17 — no USB/SPI pins exist]`

### 1.4 SDIO

- SDIO 3.0. At 1.8 V: 4-bit UHS-I, SDR50 (100 MHz), SDR104 (208 MHz), DDR50 (50 MHz).
  At 3.3 V: default 25 MHz, high-speed 50 MHz. `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p23 §8.2]`
- Functions: F0 max block 32 B, F1 backplane 64 B, F2 WLAN 512 B. `[VERIFIED: …p23]`
- Pins 14–19 = `SDIO_DATA_2 / DATA_3 / CMD / CLK / DATA_0 / DATA_1`. DATA_1 may double as **interrupt**
  and DATA_2 as **read-wait**; the module also supports mapping its interrupt to a GPIO ("out-of-band").
  `[VERIFIED: …p23]`
- **Series resistors: not specified anywhere in the public datasheet.** `[VERIFIED: absence — full-text
  scan for "resistor"/"series" yields nothing on the SDIO path]`
  Reference design uses **0 Ω** on SDIO_CLK (Radxa ROCK 3A) — see §1.9. `[VERIFIED: radxa_rock_3a_v1310_schematic.pdf, p18]`
  **Recommended `[INFERRED]`:** lay out 0 Ω/22 Ω dual-footprint series pads on CLK/CMD/DATA0-3 so EMI can
  be tuned at the bench, and 10 kΩ pull-up footprints on CMD/DATA0-3.
- **Pull-ups (the only public AMPAK numbers).** `[VERIFIED: AP625X_EVB_AMPAK.pdf, p3]` verbatim:
  *"Using external pull up resistors depends on the SDIO supply voltage. For 1.8V, the resistance range is
  30KΩ~82KΩ. For 3.3V, its range from 21 KΩ~41 KΩ on the four data lines and the CMD line."*
  The EVB populates 30 kΩ (R6, R7, R10, R28, R29) and notes pull-ups are unnecessary during verification.
- **SDIO_VSEL (pin 29)** — datasheet rev 5.0 pin table: *"SDIO mode selection pin — **NC when VDDIO 1.8 V /
  Pull-down with 10K Ohm when VDDIO 3.3 V**"*. `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p17]`
  This is the only resistor value AMPAK prints in the datasheet. Get it wrong and the SDIO bus runs at the
  wrong signalling level.
- SDIO timing diagrams (default mode, high-speed mode) are **images only** — no extractable setup/hold
  numbers exist in the PDF text layer. `[VERIFIED: …p24–25, image-only]`
  → Take timing from the SDIO 3.0 spec / the SoC's controller limits, not from this datasheet.

### 1.5 UART (Bluetooth HCI)

Standard 4-wire RX/TX/RTS/CTS; 9600 bps – 4.0 Mbps; auto-baud; 1040-byte RX and TX FIFOs; H4, extended H4,
and H5 (3-wire, drops CTS/RTS); default 115.2 kbaud; XON/XOFF and SLIP; wake-on-activity on RX or CTS.
Pins 41–44 = `UART_RTS_N` (O), `UART_TXD` (O), `UART_RXD` (I), `UART_CTS_N` (I).
Clock tolerance: *"combined baud rate error of the two devices is within ±2%"*.
`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p36 §8.4, p16–17]`

### 1.6 PCM (BT audio)

Four pins 25–28: `PCM_OUT` (O), `PCM_CLK` (I/O), `PCM_IN` (I), `PCM_SYNC` (I/O). Three modes documented —
Long Frame Sync Slave, Short Frame Sync Burst, Long Frame Sync Burst — but all three timing figures are
images with no extractable numbers. `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p33–35 §8.3, image-only]`

### 1.7 Enable / reset — polarity and pull requirements

Datasheet p22 §8.1, verbatim:

> **WL_REG_ON** — *"Used by the PMU to power up or power down the internal regulators used by the WLAN
> section. When this pin is high, the regulators are enabled and the WLAN section is out of reset. When
> this pin is low the WLAN section is in reset."*
>
> **BT_REG_ON** — *"Used by the PMU to power up or power down the internal regulators used by the BT
> section. Low asserting reset for Bluetooth. This pin has no effect on WLAN and does not control any PMU
> functions. **This pin must be driven high or low (not left floating).**"*

`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p22 §8.1]`

- Both are **active-high enables** (high = out of reset). Pin 12 = WL_REG_ON, pin 34 = BT_REG_ON.
- **BT_REG_ON must never float** — it is an explicit datasheet requirement, and it is the single most
  common way to ship a board whose BT does not enumerate.
- The datasheet gives **no** pull-resistor value for either pin. `[VERIFIED: absence — full-text scan]`
- Verified reference practice: **BT_REG_ON gets a 22 Ω series resistor plus a 10 kΩ pull-up to the 3.3 V
  radio rail** (`R90650` 22 R in series with the SoC GPIO; `R90646` 22 R series and `R90645` 10 kΩ pull-up
  on the `BT_REG_ON_H_3V3` branch). `WL_REG_ON` is driven **directly** from the SoC GPIO with no series
  resistor. `[VERIFIED: radxa_rock_3a_v1310_schematic.pdf, p18 (E KEY_WIFI/BT/PCIE2.0, sheet 18/27)]`
- **Recommended `[INFERRED]`:** 10 kΩ pull-down on WL_REG_ON and BT_REG_ON (so the module is held in reset
  while the SoC pins are high-Z during boot), plus the 22 Ω series option. Fit the pull-**down**, because
  the risk is an undriven pin, not a floating-high pin.

### 1.8 Reference clock — the 37.4 MHz answer

This is the item most likely to be got wrong. **AP6256 does not take a host-supplied reference clock.**
Pins 10/11 are `XTAL_IN` ("Crystal input") / `XTAL_OUT` ("Crystal output"), and rev 5.0 §7 "External clock
reference" specifies the crystal:

| External 37.4 MHz X'TAL characteristic | Value |
|---|---|
| Nominal frequency | **37.4 MHz** |
| Frequency tolerance | ±10 ppm @ 25 ± 3 °C |
| Operating temperature | −30 … +85 °C |
| Frequency stability | ±10 ppm referenced to 25 °C |
| **Load capacitance CL** | **18 pF** |
| **ESR max** | **60 Ω** |
| Drive level | typ 50 µW / max 100 µW |
| Insulation resistance | min 500 MΩ @ 100 Vdc |

`[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p21 §7]`

So: **external 37.4 MHz crystal, CL = 18 pF, ESR ≤ 60 Ω.** It is **not** 26 MHz (26 MHz is the BCM4345x
family's other option and does not apply here), and it is **not** supplied by the RK3562.

**Load-capacitor sizing `[INFERRED]`** — standard formula CL = C1·C2/(C1+C2) + C_stray, with C1 = C2 and
C_stray ≈ 3 pF: **C1 = C2 = 2 · (18 − 3) ≈ 30 pF**. Use 27–33 pF NP0/C0G 1 % and trim at the bench; the
exact value depends on your layout parasitics, so leave the pads reworkable.

**LPO (pin 24)** is separate: an **input** requiring 32.768 kHz, ±30 ppm, duty 30–70 %, 400–3300 mV p-p,
square or sine, Zin > 100 kΩ / < 5 pF, integrated jitter < 1 Hz over 300 Hz–15 kHz, Voh 0.7·Vio…Vio,
amplitude referenced to VDDIO. `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p21 §7]`

**Verified board practice:** Radxa feeds LPO from the **RK809 PMIC's 32KOUT** through a **0 Ω** series
resistor (`RK809_32KOUT_WIFI` → `R126` 0 R → `WIFIBT_32KIN_1T1R`), with a DNP pull-down (`R128`) and DNP
cap (`C263`) as options. `[VERIFIED: radxa_rock_3a_v1310_schematic.pdf, p18]`
→ On an RK3562 board the same trick applies with whatever PMIC you use (RK809/RK817 family all expose a
32 kHz output). If your PMIC has no 32 kHz out, fit a 32.768 kHz oscillator; the datasheet does not state
that LPO may be left floating. `[UNCONFIRMED: whether LPO may float]`

### 1.9 Antenna port and matching

- **One single-ended 50 Ω RF port for both radios: pin 2 `WL_BT_ANT`** ("RF I/O port").
  `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p16–17]`
- The shared port is deliberate: rev 5.0 §1.2 says the module *"Supports 1 antenna with one for WLAN &
  Bluetooth shared port"* and that this *"eliminates the need for an external power splitter"*.
  `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p7 §1.2]`
- **Matching-network values are NOT published.** Full-text scan: no "matching", no π/T network, no
  component values, no keepout, no layout rules. `[VERIFIED: absence — all 45 pp]`
  This is AMPAK NDA "hardware integration / layout guide" material; it is **not** available publicly.
  Say this in any design review rather than inventing values.
- **`[INFERRED]` design rule:** 50 Ω controlled-impedance trace from pin 2 to the connector, and a
  **π (CLC) network with unpopulated pads** immediately before the antenna/connector, so the network can be
  tuned against the real antenna and enclosure. This is exactly what the TXW vendor requires explicitly
  (§2.7), and it is the only safe assumption where AP6256 is silent.
- Because the port is shared and covers 2.4 **and** 5 GHz, a **dual-band 2.4/5 GHz antenna is required** to
  use 5 GHz at all. A 2.4 GHz-only antenna silently caps you at 2.4 GHz. `[INFERRED]`
- Common practice on AP6256 boards is a chip antenna or u.FL + FPC; both are costed in §3.

### 1.10 Mechanical

- Module **12 × 12 mm typ**, height **1.65 mm max with shield**, **1.37 mm max without**.
  `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p7 §2.1]`
- §6.1 "Module Dimensions" and §6.2 "Recommended Footprint" are **drawings only** (no text), and the
  document contains **no keepout statement at all**. `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p19–20]`
  → Treat keepout as `[UNCONFIRMED]`; ask AMPAK, or copy the keepout from an RK3566/RK3568 EVB layout.
- Package is **QFN-44 (12×12)** per LCSC's encapsulation field; the datasheet pin table lists 47 numbered
  pads including the thermal/ground pads. `[VERIFIED: LCSC product record C5248079; datasheet p16–17]`
- Packing: 1500 pcs/reel, 13" W24.0 mm reel, 7500 pcs/outer carton, MSL label + desiccant.
  `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p42–45 §10.3]`

### 1.11 Required external components — AP6256

Values below are **verified** where a source is named; anything without a source is `[INFERRED]`.

| # | Item | Value / spec | LCSC part | Source |
|---|---|---|---|---|
| 1 | **37.4 MHz crystal** (mandatory) | CL **18 pF**, ESR ≤ 60 Ω, ±10 ppm, −30…+85 °C | **C20623606** (SX20Y037400BI1T001, SMD2016-4P, CL 18 pF, ESR 40 Ω) — stock 255, MOQ 5, **$0.0761 @5** | `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p21; LCSC C20623606]` |
| 1b | alt. 37.4 MHz crystal | CL 18 pF, ±10 ppm (ESR not stated → check) | C331577 (7M37470001, SMD3225-4P) — stock 530, **$0.1695 @5** | `[VERIFIED: LCSC C331577]`; ESR `[UNCONFIRMED]` |
| 2 | Crystal load caps ×2 | **~27–33 pF** NP0/C0G 1 % (calc. for CL 18 pF) | — | `[INFERRED]` standard CL formula |
| 3 | **VBAT filter** | **Ferrite bead** 60 Ω @100 MHz / 4 A + **2 × 22 µF/6.3 V** + **2 × 0.1 µF** | — | `[VERIFIED: radxa_rock_3a_v1310_schematic.pdf, p18 — R127 FB60R_4A, C259/C260 22 µF/6.3 V, C261/C262 0.1 µF]` |
| 3b | VBAT filter (alt. board) | FB120_2A ferrite + 22 µF/6.3 V + 2 × 0.1 µF + 2 × 100 nF | — | `[VERIFIED: Radxa_ROCK_3B_V1.51_SCH.pdf, p25 — R37 FB120_2A, C36 22 µF/6.3 V, C34/C35 0.1 µF, C90335/C90336 100 nF]` |
| 4 | SDIO pull-ups on CMD + DATA0-3 | **30 kΩ** (1.8 V; range 30–82 kΩ) / **21–41 kΩ** (3.3 V) | — | `[VERIFIED: AP625X_EVB_AMPAK.pdf, p3]` |
| 5 | SDIO series resistors | **0 Ω** fitted; provide 22 Ω option pads | — | `[VERIFIED: radxa_rock_3a_v1310_schematic.pdf, p18 — R116 0 R on SDIO_CLK]`; 22 Ω option `[INFERRED]` |
| 6 | **SDIO_VSEL strap (pin 29)** | **NC** if VDDIO = 1.8 V; **10 kΩ pull-down** if VDDIO = 3.3 V | — | `[VERIFIED: AP6256_datasheet_EN_AMPAK.pdf, p17]` |
| 7 | WL_REG_ON / BT_REG_ON pulls | 10 kΩ **pull-down** each (BT_REG_ON must not float); 22 Ω series option | — | pull-down `[INFERRED]`; must-not-float `[VERIFIED: …p22]`; 22 Ω + 10 kΩ pull-up precedent `[VERIFIED: radxa_rock_3a…p18]` |
| 8 | **LPO 32.768 kHz** | from PMIC 32KOUT via **0 Ω**; else 32.768 kHz oscillator/xtal, ±30 ppm | crystal alt.: **C97606** (SC-32S 32.768 kHz, 20 ppm, SMD3215-2P) — stock 325,414, **$0.1822** | `[VERIFIED: radxa_rock_3a…p18 (R126 0 R); LCSC C97606; datasheet p21 spec]` |
| 9 | Antenna matching | **π (CLC) with unpopulated pads** at the antenna end; 50 Ω trace | — | `[INFERRED]` (AP6256 publishes nothing) |
| 10 | UART (BT) | 4-wire straight to SoC; **1 kΩ series** option on TX/RX; VDDIO must match SoC IO | — | 1 kΩ is TXW's rule `[VERIFIED: AH_Module_Hardware_Design_Guide-V3.6.pdf, p19–20]`; `[INFERRED]` here |
| 11 | PCM (BT audio) | 4-wire; **0 Ω** series resistors in reference | — | `[VERIFIED: radxa_rock_3a…p18 — R117/R118/R119/R120 0 R on PCM CLK/SYNC/SIN/SOUT]` |
| 12 | VDDIO | **must equal the SoC GPIO bank voltage** (1.8 V or 3.3 V) | — | `[VERIFIED: AP625X_EVB_AMPAK.pdf, p3 — "VDDIO voltage level should be the same with GPIO voltage level of Host CPU"]` |

Note on item 12: this is the second classic failure mode. If the RK3562 SDIO/UART bank is 1.8 V and VDDIO
is tied to 3.3 V, you get level violations, not a clean "does not work".

### 1.12 Purchase — LCSC C5248079

| Field | Value |
|---|---|
| MPN / brand | **AP6256** / AMPAK Technology |
| Stock | **5,674** (all "ship immediately") — JLCPCB SMT API independently reported **5,815** |
| MOQ | **1** |
| Package | QFN-44 (12×12) |
| Orderable? | **Yes** — `isPreSale: false` |
| Price | **$8.3583 @1**, $7.3804 @10, $5.9764 @30, $5.3718 @100 (JLCPCB API quoted $8.2873 @1) |
| Reel | $3/pc equivalent at 1500 pcs (minPacketNumber 1500) |
| LCSC param table | 802.11b/g/n + **BT 5.2** (stale — rev 5.0 datasheet says **5.4**), 17 dBm, −96 dBm, SDIO/UART/PCM/GPIO, −30…+85 °C, BCM43456 inside |

`[VERIFIED: LCSC product-detail API, productCode C5248079; JLCPCB SMT parts API]`

---

## 2. Taixin TXW8301 / TX-AH-Rx00P (802.11ah / HaLow)

### 2.1 What the module is

- TXW83xx SoC, **730–950 MHz**, channel widths 1/2/4/8 MHz, PHY 150 kbps – 32.5 Mbps.
  `[VERIFIED: 802.11ah_TX-AH-Rx00P_Module_Tech_Spec-V6.4.1.pdf, p7 §1]`
- **17.00 ± 0.40 × 15.00 ± 0.25 × 2.40 ± 0.20 mm**, −20…+70 °C.
  `[VERIFIED: 802.11ah_TX-AH-Rx00P_Module_Tech_Spec-V6.4.1.pdf, p10 Table 1-1]`
- Sub-types: **TX-AH-R900P** 860–928 MHz (FCC/CE); **TX-AH-R900PTR** 902–928 MHz w/ 915 MHz SAW (FCC);
  **TX-AH-R900PNR-860M** **859–894 MHz** w/ 875 MHz SAW (CE). `[VERIFIED: …p11 Table 2-1]`
  → The **860M** variant is the only one whose band covers India's 865–868 MHz. Order that one.
- Integrates clock crystal, PA, SAW filter, antenna switch. `[VERIFIED: AH_Module_Hardware_Design_Guide-V3.6.pdf, p7 §1]`

### 2.2 Supply rails

| Rail | Pins | Voltage | Current | Source |
|---|---|---|---|---|
| VCC0 (system) | **7** | 3.1–3.3 V | ≥150 mA (spec); module total rated **600 mA @3.3 V @20 dBm TX** | `[VERIFIED: Module Tech Spec p10; AH HW Design Guide p8 §2.1.1]` |
| VCC1 / VCC2 (RF) | **6** / **4,5** | 3.1–3.3 V | RF rail ≥450 mA | `[VERIFIED: Module Tech Spec p10]` |
| SVCC (I/O) | **21** | **1.8–3.3 V**, must match host IO | — | `[VERIFIED: AH HW Design Guide p11 §2.1.2]` |
| VDD13A / VDD13D | **34 / 35** | **1.3–1.35 V** — external DCDC **only for low power** (quiescent < 20 µA, full-PWM ~40 mA @1.3 V); **leave floating otherwise** (module LDO derives 1.3 V internally) | — | `[VERIFIED: AH HW Design Guide p11–12 §2.1.3]` |

Design rules, all `[VERIFIED: AH_Module_Hardware_Design_Guide-V3.6.pdf]`:
- 3.3 V ripple **< 30 mV in RX**; ≥ 1 × 10 µF + 0.1 µF + 100 pF on the rail (p9).
- **"In the TX state, it is necessary to ensure that the power supply is not lower than 3.0V"** (p9) —
  a 3.3 V rail that sags under a 600 mA burst will fail PA linearity.
- Ferrite bead **in series on VCC1 near pin 6**; both VCC0 and VCC1 get beads if the rails are tied (p9–10).
- **1.3 V must come up AFTER 3.3 V**, and the host interface must not be powered before the module (p12).

### 2.3 Power draw — full verified table

| State | Current | Source |
|---|---|---|
| **Continuous TX**, 100 % duty, +20 dBm | **300 mA** | `[VERIFIED: Module Tech Spec p22 Table 6-2]` |
| **Continuous RX**, 1.3 V from internal LDO | **100 mA** | same |
| **Continuous RX**, 1.3 V external | **55 mA** | same |
| **Deep sleep** | **110 µA** | same |
| **DTIM10 / DTIM20 / DTIM30** | **195 / 160 / 145 µA** | same |
| **AP low power** | **5 mA** | same |
| STA keep-alive, shared supply | **~240 µA** | `[VERIFIED: AH HW Design Guide p22 §2.6.1]` |
| STA keep-alive, VCC1/VCC2 cut in sleep | **~200 µA** | same |
| AP low power, interfaces off / on | **~5 mA / ~10 mA** | `[VERIFIED: AH HW Design Guide p23 §2.6.2]` |
| Module rated supply (design the regulator to this) | **600 mA @ 3.3 V** | `[VERIFIED: AH HW Design Guide p8]` |

Caveats from the same table: the deep-sleep number assumes 2 MHz bandwidth with 1.3 V from a DCDC **and**
the RF rails auto-switched off by the module; if the RF rails stay powered you add up to ~200 µA of leakage.
DTIM numbers are also at 2 MHz bandwidth. `[VERIFIED: Module Tech Spec p22, notes]`
Max TX is **20 dBm to hold Tx-EVM ≤ −27 dB**; up to 25 dBm only if you accept worse EVM.
`[VERIFIED: Module Tech Spec p22 note 3]`

**`[INFERRED]`:** budget 600 mA on the 3.3 V rail (not 300 mA) plus regulator headroom, and expect the PA
burst to set your decoupling — the same discipline as AP6256's 1 A peak.

### 2.4 Host interfaces — what is actually supported

| Interface | Reality | Source |
|---|---|---|
| **SDIO (slave)** | **SDIO 2.0, up to 50 MHz, four-wire only** (one-wire unsupported); also supports SPI mode | `[VERIFIED: Module Tech Spec p15–16 Table 4-1]` |
| **USB (slave)** | **USB 2.0 Full-Speed**, *"typical interface communication rate is 5Mbps"* | `[VERIFIED: Module Tech Spec p16 Table 4-1]` |
| SPI0 | master, for **boot NOR flash** | `[VERIFIED: AH HW Design Guide p21 §2.5.5]` |
| SPI1 | slave data interface (pins 15–20) | same |
| RMII | 100 Mbps; PHYs IP101GR / RTL8201F | `[VERIFIED: Module Tech Spec p24 §7.2]` |
| UART0 / UART1 | data / debug | `[VERIFIED: AH HW Design Guide p19–20 §2.5.4]` |
| I2C | single master | `[VERIFIED: Module Tech Spec p10]` |

USB pins: **IOA12 = USB_DM (pin 32), IOA13 = USB_DP (pin 33)**.
`[VERIFIED: Module Tech Spec p14 pin table; AH HW Design Guide p19 §2.5.3]`

SDIO pin series/pull requirements (vendor-mandated, unlike AP6256):
- **10 kΩ pull-ups on CMD and DATA0-3** (CLK does **not** get one).
- **22 Ω series resistors close to the HOST** on CLK/CMD/DATA0-3.
- Choose **SDIO CLK 30 / 39 / 45 / 50 MHz** so harmonics avoid 863–868 and 902–928 MHz.
- If SDIO runs at 1.8 V, use a **fixed 1.8 V** rail, not 3.3 V-derived.
`[VERIFIED: AH_Module_Hardware_Design_Guide-V3.6.pdf, p15 §2.5.1]`

UART: **1 kΩ in series with TX and RX** to limit leakage current.
`[VERIFIED: AH HW Design Guide p19–20 §2.5.4]`

### 2.5 Reference clock — 32 MHz

**"TX-AH-Rx00P uses a 32M crystal oscillator."** `[VERIFIED: Module Tech Spec p15 §4.3]`
The crystal is **on the module** (the HW guide's block diagram lists "clock crystal oscillator" as an
integrated block, p7). **Nothing to supply externally, and no 32 MHz pin is brought out.**
This is the exact opposite of AP6256, which needs an external 37.4 MHz crystal.

### 2.6 Reset and interrupt / wake pins

| Signal | Pin | Behaviour | Source |
|---|---|---|---|
| **MCLR** (reset + wake) | **14** | **Active-low**; internal weak pull-up. Reset: low ≥ **2 ms**. Deep-sleep wake: **~500 µs low pulse** — a longer pulse **resets** instead of waking, so drive it through a transistor. Add an RC, keep the trace short. | `[VERIFIED: Module Tech Spec p15 §4.4; AH HW Design Guide p13–14 §2.3, p22 §2.6.1]` |
| **IOB0** (module → host wake) | **22** | **2 ms high pulse** wakes the host. Needs a **pull-down**, because the IOB group is undefined in deep sleep. | `[VERIFIED: AH HW Design Guide p22–23]` |
| IOA31 | — | optional antenna-select switch control for dual-antenna designs | `[VERIFIED: AH HW Design Guide p15 §2.4.2]` |
| IOA30 | — | controls RF rail switching for < 250 µA sleep | `[VERIFIED: AH HW Design Guide p10]` |

AP6256 by contrast has clean separate enables (WL_REG_ON, BT_REG_ON) plus dedicated wake pins
(BT_WAKE, BT_HOST_WAKE, WL_HOST_WAKE) and exposes an out-of-band interrupt.

### 2.7 RF port and matching

- **Pin 2 = RF.** `[VERIFIED: Module Tech Spec p14; AH HW Design Guide p14 §2.4.1]`
- Reserve a **π-type (CLC) matching network**; **default C2/C3 = NC and L2 = 0 Ω**; the vendor states the
  final values *"need to be determined based on testing with the actual antenna and PCB trace."*
  `[VERIFIED: AH HW Design Guide p14 §2.4.1]`
- PCB: 50 Ω single-ended referencing the full ground layer, **no layer changes**, 135° bends, no traces
  under RF, dense ground vias at 1–2 mm, π network near the antenna end, **≥ 9 ground vias under the
  module**, power trace ≥ 25 mil with ≥ 2 vias per layer change.
  `[VERIFIED: AH HW Design Guide p24–27 §3]`
- The vendor EVB carries matching silk notes: *"Pls reserve a 'PI' circuit for antenna matching"* and
  *"The RF trace need keep 50ohm impedance"*. `[VERIFIED: AH-EVB_Schematic-V1.6.pdf]`

### 2.8 The vendor Linux driver — and the USB verdict

**Repo: `https://github.com/TXW8301/TXW8301-FMAC-linux-driver`** (branch `main`, vendor baseline tag
`vendor-v2.2.1-43002`). Downloaded into `driver/`.

**USB is genuinely implemented, not a stub.** `driver/utils_if_usb.c` contains:

- `static const struct usb_device_id hgic_usb_wdev_ids[]` with `USB_DEVICE(HGIC_VENDOR_ID, HGIC_WLAN_4002)`,
  `…_4104`, `…_8400`, plus `MODULE_DEVICE_TABLE(usb, …)`
- `hgic_usb_probe()`, `hgic_usb_disconnect()`
- `struct usb_driver hgic_usb_driver = { .name = KBUILD_MODNAME, .probe = hgic_usb_probe,
  .disconnect = hgic_usb_disconnect, .id_table = hgic_usb_wdev_ids, .supports_autosuspend = 1 }`
  and a real `usb_register(&hgic_usb_driver)` call.
- 16 TX URBs / 32 RX URBs, `HGIC_PKT_MAX_LEN = 2*1024+512`, bulk `ep_in`/`ep_out`.

`[VERIFIED: driver/utils_if_usb.c]`

**USB IDs** (`driver/hgic_def.h`): `HGIC_VENDOR_ID = 0xA012`;
`HGIC_WLAN_4002 = 0x4002`, `HGIC_WLAN_4104 = 0x4104`, `HGIC_WLAN_8400 = 0x8400`
→ **0xA012:0x4002 / 0xA012:0x4104 / 0xA012:0x8400**. `[VERIFIED: driver/hgic_def.h]`
The SDIO side registers the **same three IDs** (`driver/utils_if_sdio.c` lines 75–77), so one ID set covers
both buses.

**Build:** `make fmac` builds USB+SDIO (`CONFIG_HGICF=m CONFIG_HGIC_USB=y CONFIG_HGIC_SDIO=y`);
`make fmac_usb` / `make fmac_sdio` restrict to one bus. `hgic_fmac/Makefile` conditionally links
`../utils/if_usb.o` / `../utils/if_sdio.o`. Runtime needs `hgicf.ko` + `/lib/firmware/hgicf.bin` +
`/etc/hgicf.conf`, then `ip link set hg0 up`. `[VERIFIED: driver/Makefile, driver/README.md]`

**Vendor documentation confirms both buses.** FMAC guide p6: *"The FMAC driver supports two interfaces:
SDIO and USB."* p41: firmware is downloaded *"via the SDIO/USB interface"* (needs `CONFIG_FW_LOADER`).
p40 §3.1.13: `insmod hgicf.ko if_test=1|2` gives sdio/usb interface stability test modes.
`[VERIFIED: Linux_WiFi_FMAC_Driver_Development_Guide-V2.1.8.pdf, p6, p40, p41]`

**Two USB-specific gotchas, both documented by the vendor:**
1. *"Some USB hosts do not support sending empty packets, which can cause firmware download failures…
   add `-DCONFIG_USB_ZERO_PACKET` to the Makefile."* `[VERIFIED: Linux_WiFi_FMAC_Driver_Development_Guide-V2.1.8.pdf, p42]`
   The repo's `Makefile` line 17 has this flag present but **commented out** — uncomment it if firmware
   download fails.
2. On the dev board, **SVCC must be locally tied to 3.3 V for USB**: *"When using USB/UART/SPI interface,
   R28 should be shorted with a 0R resistor. Otherwise IOA6~11 will not be powered."* (For SDIO, R28 stays
   empty and SVCC comes from the host.) `[VERIFIED: AH_Module_Development_Board_Guide-V1.4.pdf, p8]`

**Not mainline.** The driver is a vendor out-of-tree package rooted at `drivers/net/wireless/hugeic`,
installed by hand: copy the tree, `cp Makefile.in Makefile`, add
`source "drivers/net/wireless/hugeic/Kconfig"` and `obj-$(CONFIG_HGICF) += hugeic/`, then `make menuconfig`.
`[VERIFIED: driver/how_to_build_with_kernel.txt, driver/Kconfig]`
Mainline absence could **not** be re-verified programmatically (GitHub code-search returned HTTP 401,
raw Kconfig fetch returned HTTP 429) — so state it as *vendor out-of-tree, no mainline driver found in any
searched source*, not as proof. `[UNCONFIRMED: exhaustive mainline absence]`

**Non-OS/RTOS driver does not do USB.** `Non-OS_WiFi_Driver_Development_Guide-V2.2.pdf` (54 pp) covers
SPI/SDIO and UART only, with **no USB section**. `[VERIFIED: absence — full-text scan, all 54 pp]`
→ TXW8301-over-USB on RK3562 means **Linux only**.

### 2.9 VERDICT — is TXW8301 over USB designable today?

**Yes, it is designable — with one serious performance caveat and one procurement problem.**

Evidence *for*:
1. The vendor Linux driver ships a **complete registered USB driver** (id table, probe/disconnect,
   `usb_register`), not a stub. `[VERIFIED: driver/utils_if_usb.c]`
2. The vendor's FMAC guide states USB support explicitly and documents USB firmware download plus a USB
   interface test mode. `[VERIFIED: …V2.1.8.pdf, p6, p40, p41]`
3. The vendor dev board documents a real USB bring-up procedure ("Use the USB connector for USB
   interface", jumper A10/A11, and the SVCC 0 Ω strap). `[VERIFIED: AH_Module_Development_Board_Guide-V1.4.pdf, p6–8]`
4. The hardware guide gives USB pin mapping (IOA12/IOA13) and layout guidance. `[VERIFIED: …V3.6.pdf, p19]`

Evidence *against / caveats*:
1. **The module's USB is USB 2.0 Full-Speed, ~5 Mbps typical.** `[VERIFIED: Module Tech Spec p16 Table 4-1]`
   The HaLow PHY does up to 32.5 Mbps, and SDIO 2.0 at 50 MHz 4-bit gives far more headroom. USB therefore
   caps you near ~5 Mbps — fine for sensors/telemetry, wrong for anything needing the link's throughput.
2. **Firmware download can fail on hosts that do not send zero-length packets** — you may need
   `-DCONFIG_USB_ZERO_PACKET`. `[VERIFIED: …p42]`
3. **Out-of-tree driver**, manually patched into the kernel tree; no mainline support found.
4. **No LCSC part number.** The brief's **C9900047589 does not exist on LCSC** ("Page Not Found" /
   empty product record, cross-checked against valid control codes). Source from Taixin or a distributor.
5. USB is Linux-only (Non-OS driver has no USB).

**Recommendation:** put **SDIO on the design**, and lay out USB as an unpopulated alternative (or a
test/debug path) — SDIO is what the vendor's own EVB defaults to, gives you the full PHY rate, and shares
the exact same driver ID set. Choose USB only if you are pin-starved on the SDIO controller and accept
~5 Mbps.

### 2.10 Required external components — TXW8301

| # | Item | Value / spec | LCSC part | Source |
|---|---|---|---|---|
| 1 | **SPI NOR flash** (no on-module flash) | **≥ 8 Mbit**; vendor EVB uses **W25Q16 (16 Mbit)** | **C131025** W25Q16JVSSIQ — JLCPCB stock 7,547, **$1.2153**; cheaper alt. **C2693492** GD25Q16ESIG (GigaDevice, stock 3,154, $0.5372) | `[VERIFIED: AH HW Design Guide p12–13 §2.2; AH-EVB_Schematic-V1.6.pdf (U2 = W25Q16JVSSIG); JLCPCB SMT API]` |
| 2 | VCC0/VCC1/VCC2 decoupling | **10 µF + 0.1 µF + 100 pF**, ferrite bead in series on VCC1 (and VCC0 if tied) | — | `[VERIFIED: AH HW Design Guide p9–10]` |
| 3 | RF-rail bead | ferrite on VCC1 near pin 6; ripple ≤ 30 mV | — | `[VERIFIED: AH HW Design Guide p9, p11]` |
| 4 | **1.3 V DCDC** (only if you want low power) | 1.3–1.35 V, **quiescent < 20 µA**, full-PWM ~40 mA; must not drop into PFM/PSM; 1.3 V ramps **after** 3.3 V | — | `[VERIFIED: AH HW Design Guide p11–12 §2.1.3]`; leave pins 34/35 **floating** otherwise |
| 5 | **SVCC** (pin 21) | 1.8–3.3 V, **matched to host SDIO IO**; 10 µF near pin. **On USB: 0 Ω to 3.3 V.** | — | `[VERIFIED: AH HW Design Guide p11; AH_Module_Development_Board_Guide-V1.4.pdf, p8]` |
| 6 | SDIO pull-ups | **10 kΩ** on CMD + DATA0-3 (not CLK) | — | `[VERIFIED: AH HW Design Guide p15 §2.5.1]` |
| 7 | SDIO series resistors | **22 Ω**, placed close to the **host** | — | `[VERIFIED: AH HW Design Guide p15]` |
| 8 | UART series | **1 kΩ** on TX and RX | — | `[VERIFIED: AH HW Design Guide p19–20]` |
| 9 | USB (if used) | series resistors + ground caps; **TVS** if the connector is exposed | — | `[VERIFIED: AH HW Design Guide p19 §2.5.3]` |
| 10 | MCLR reset/wake | RC network; drive through a transistor for the ~500 µs wake pulse | — | `[VERIFIED: AH HW Design Guide p13–14, p22]` |
| 11 | IOB0 (host wake) | **pull-down** resistor required | — | `[VERIFIED: AH HW Design Guide p22–23]` |
| 12 | RF matching | **π (CLC)**: default C2/C3 = NC, L2 = **0 Ω**; 50 Ω trace | — | `[VERIFIED: AH HW Design Guide p14 §2.4.1]` |
| 13 | Antenna | 868 MHz, 50 Ω — see §3.3 | C115720 / C381193 | see §3.3 |

### 2.11 India regulatory (865–868 MHz) — vendor does NOT cover it

**Finding:** `AH_Frequency_Setting_Instructions-V2.1.pdf` (15 pp) has explicit country sections for
**AU, CN, EU, ID, HK, JP, KR, MY, NZ, SG, TH, TW, US, VN** (TOC p4, bodies p6–14) and **no India section**.
A full-text scan of every downloaded TXW PDF for "India" / "WPC" / "IS 179" returns **zero hits**.
`[VERIFIED: absence, all TXW PDFs]`
→ The Indian limits must come from the brief / WPC rules, not from Taixin. Do not claim vendor compliance.

Brief's limits to design to: **865–868 MHz, 25 mW (14 dBm) ERP, bandwidth > 600 kHz and ≤ 1 MHz,
10 % duty cycle for AP, 2.8 % for other devices.**

How to hit them with this hardware:

| Requirement | Mechanism | Evidence |
|---|---|---|
| 865–868 MHz | `FREQ_START` / `FREQ_END`, or `CHAN_LIST` (centre freq in units of **100 kHz**). EU's 1 MHz IoT list is `[8635, 8645, 8655, 8665, 8675]` — same mechanism, different numbers. | `[VERIFIED: AH_Frequency_Setting_Instructions-V2.1.pdf, p7 (EU); driver/hgic.h — freq_start/freq_end/chan_list[16], HGIC_CMD_SET_CHAN_LIST = 39]` |
| ≤ 1 MHz BW (> 600 kHz) | `BSS_BW = 1M` | `[VERIFIED: driver/hgic.h — HGIC_CMD_SET_BSS_BW = 34]` |
| 25 mW = 14 dBm ERP | `hgpriv hg0 set txpower=xx` (6–20 dBm, 1 dB step; out-of-range reverts to **20**). **Also must disable `super_pwr`** (it raises TX to 25 dBm / 22 dBm). | `[VERIFIED: Linux_WiFi_FMAC_Driver_Development_Guide-V2.1.8.pdf, p15]` |
| 10 % / 2.8 % duty cycle | **No driver support exists.** Grep of every driver `.c/.h` for duty/dwell/airtime/txop yields only `utils_utils.h:93 u8 rx_duty_cycle;` (an RX stat) and `hgic.h:92 unsigned short txop;` (a protocol field). | `[VERIFIED: absence — driver source scan]` |

**`[INFERRED]` duty-cycle consequence:** the airtime cap must be enforced **in the application** (e.g. a
token-bucket that gates transmit opportunities, or an AP scheduler that leaves the medium idle 90 % of the
time). There is no firmware knob to hand this to. Budget real engineering time for it, and remember the
module's own beacons count against your duty cycle.

Also note **`set txpower` is quoted in dBm at the module's port, and the regulatory limit is ERP** — you
must subtract antenna gain and cable loss before choosing the number.

---

## 3. Antenna connectors and antennas

### 3.1 u.FL / IPEX MHF1 vs MHF4

| | **MHF1 / u.FL** — Hirose **U.FL-R-SMT-1(80)**, LCSC **C88374** | **MHF4** — TE **CONMHF4-SMD-G-T**, LCSC **C18221168** |
|---|---|---|
| Frequency range | **DC–6 GHz** `[VERIFIED: C88374_UFL-R-SMT-1_80.pdf, p2 ratings]` | 6 GHz (LCSC param field) `[VERIFIED: LCSC C18221168]` |
| Mated height | **1.9 / 2.3 / 2.4 mm** (max 2.0 / 2.4 / 2.5 mm) `[VERIFIED: …p1]` | lower than MHF1 (smaller part) |
| Footprint | **7.7 mm²**, 15.7 mg `[VERIFIED: …p1]` | smaller |
| Stock / price | **248,285 pcs**, MOQ **5**, **$0.1039 @5**, $0.0836 @50, $0.0732 @150 | 4,647 pcs, MOQ 1, **$0.6636 @1**, $0.5519 @10 |
| Verdict | **Use MHF1.** 6 GHz-rated, 6× cheaper, huge stock; AP6256's 1.65 mm shield means MHF1's 1.9–2.5 mm mated height is not a clearance problem. | Only if the enclosure forces a lower profile. |

Also checked: **C52917956** XKB `XMHF4-PT05-A` (MHF4) — stock 450, $0.7321 via JLCPCB; not price-verified
on LCSC. **C434820** `W.FL2-R-SMT-1(80)` — **stock 0**, not orderable. `[VERIFIED: LCSC]`

### 3.2 Cheap 2.4/5 GHz FPC antenna (for AP6256's shared port)

**Best pick: LCSC `C22467615` — MyAntenna `AIWF022`, dual-band Wi-Fi FPC with IPEX1.**
`[VERIFIED: C22467615_AIWF022_dualband_FPC.pdf, p1]`

| Parameter | Value |
|---|---|
| Bands | **2400–2500 MHz** and **4900–7200 MHz** |
| VSWR max | **1.6:1 @ 2.4 G**, **2.2:1 @ 5.8 G** |
| Peak gain | **up to 2.89 dBi @ 2.4 G**, **up to 5.46 dBi @ 5.8 G** |
| Impedance / power | 50 Ω / 10 W @ 25 °C |
| Beam width / polarisation | 60° azimuth / linear |
| Size | **FPC 40.0 × 8.0 × 0.2 mm**, cable **Φ1.13 × 110 mm**, **IPEX1**, 3M adhesive |
| Temp | −40 … +85 °C, REACH/RoHS |
| **Price / stock** | **$0.4654 @1**, $0.3664 @10, $0.3252 @30, $0.2723 @100, $0.2492 @500 — **stock 3,938**, MOQ 1 |

Note the vendor's own datasheet headline says "2.80 dBi @ 2.4 G" while the spec table says "up to 2.89 dBi"
— quote it as **"up to 2.89 dBi @ 2.4 GHz, up to 5.46 dBi @ 5.8 GHz"** and don't average the two.

Alternatives (all `[VERIFIED: LCSC]`):

| LCSC | Part | Type | Notes | Price @1 |
|---|---|---|---|---|
| **C496564** | BW2.4FNX42-12B1 | 2.4 GHz FPC, IPEX | 3 dBi, VSWR 1.5, 42 mm; stock 2,277 | **$0.5881** |
| **C496563** | BW2.4FNX26-10B1 | 2.4 GHz FPC, IPEX | 0.8 dBi, 25.4 mm; stock 11,328 | $0.5654 |
| **C152350** | 1461530100 | dual-band 2.4/5 GHz cable ant. | 93.3 mm, 1.13 mm cable; params sparse (no gain claim); stock 5,290 | $1.6407 |
| **C56127461** | KH-FPC2.4G-1.13IPEX1-80mm | 2.4 GHz FPC, IPEX1 | 80 mm; **stock only 105** — thin, flag it | $0.2982 @5 |
| **C1693673** | HJ-2.4G-IPEX1-L=80mm | 2.4 GHz FPC, IPEX | 2.45 GHz, 100 MHz BW, VSWR 2, 50 Ω; stock 376 | $0.5744 |
| **C99665** | AN9520-245 | 2.45 GHz **ceramic chip** SMD | 9.5 × 2.1 × 1.0 mm, 1.5 dBi, VSWR 2, BW 200 MHz; **stock 52,602**; no connector — mount on board | **$0.395** |

Caveat: **C496569 `BW4GFNX39-15B1`** is listed with a 2.7 GHz bandwidth but is a **4G/LTE** part, not a
Wi-Fi 5 GHz antenna — do not substitute it for dual-band Wi-Fi. `[VERIFIED: LCSC params]`

### 3.3 868 MHz antenna (for TXW8301)

| LCSC | Part | Type | Spec | Price @1 | Stock |
|---|---|---|---|---|---|
| **C115720** | RainSun **AN1603-868** | SMD multilayer chip | **16.0 × 3.0 × 1.7 mm**; "868MHz ISM Band"; omni in azimuth; LCSC: 0.5 dBi, VSWR 2, **BW 10 MHz** — covers 863–873, i.e. India's 865–868 | **$1.6159** ($1.0034 @100) | 2,069 |
| **C381193** | T3-868M | spring / THT | 3 dBi, VSWR 1.5, BW 10 MHz | **$0.2429 @5** ($0.193 @50) | 590 |
| **C496555** | BW868SNX20-5Z6 | THT spring | 2 dBi, BW 40 MHz, **VSWR 5.3** (poor match) | **$0.1608 @5** | 945 |
| **C3284550** | Johanson 0868AT43A0020E | SMD 7 × 2 mm | 1 dBi, BW 20 MHz | **$1.7185** | 1,172 |
| **C515701** | Pulse W3000 | ceramic, 868 MHz + 2.4 GHz dual | SMD 7 × 1.6 mm; gains listed −1.4 / 2 / 2.5 dBi | $1.0687 | 1,968 |

**Recommendation:** C115720 (AN1603-868) for a compact SMD design — it is the only one with a real
manufacturer datasheet in hand, and its 10 MHz bandwidth spans 863–873 MHz so it covers 865–868.
C381193 is the cheap 3 dBi option if a wire/spring antenna fits mechanically.
Whichever you pick, **the π network still has to be tuned against it** — the vendor says so explicitly.

A dual-band 868 MHz + 2.4 GHz antenna (C515701) would in principle let one part serve both radios, but its
listed gains are low/negative at 868 MHz and the two radios need separate feeds anyway; not recommended.

---

## 4. Files — everything cited, downloaded and verified

All in `D:\codeporjects\small-board\research\wireless\pdf\`, all confirmed > 20 KB with a `%PDF-` header.

**AP6256 / AMPAK**
| File | Bytes |
|---|---|
| `AP6256_datasheet_EN_AMPAK.pdf` (rev 5.0, **authoritative**) | 2,478,836 |
| `AP6256_LCSC_datasheet.pdf` (rev 2.8, superseded) | 2,975,245 |
| `AP625X_EVB_AMPAK.pdf` (EVB user manual, the pull-up values) | 459,011 |

**TXW8301 / Taixin** (from `https://docs.txw.ac/assets/files/`)
| File | Bytes |
|---|---|
| `802.11ah_TX-AH-Rx00P_Module_Tech_Spec-V6.4.1.pdf` (52 pp) | 4,016,721 |
| `AH_Module_Hardware_Design_Guide-V3.6.pdf` (34 pp, **English**) | 3,279,292 |
| `Linux_WiFi_FMAC_Driver_Development_Guide-V2.1.8.pdf` (44 pp) | 2,413,805 |
| `Non-OS_WiFi_Driver_Development_Guide-V2.2.pdf` (54 pp) | 2,388,218 |
| `TXW830x_AH-SDK_Development_Guide-V2.3.pdf` | 2,966,049 |
| `AH_Frequency_Setting_Instructions-V2.1.pdf` (15 pp) | 2,258,326 |
| `AH_Module_Development_Board_Guide-V1.4.pdf` (9 pp) | 2,263,045 |
| `AH-EVB_Schematic-V1.6.pdf` (4 sheets) | 122,886 |
| `AH-NetBridge_Schematic_IP101GR-V1.6.pdf` | 106,119 |

**Rockchip-family reference schematics** (from `https://dl.radxa.com/rock3/docs/hw/`)
| File | Bytes | Why |
|---|---|---|
| `radxa_rock_3a_v1310_schematic.pdf` (27 pp, RK3566) | 1,180,509 | p18/27 "E KEY_WIFI/BT/PCIE2.0": VBAT ferrite + cap bank, SDIO 0 Ω, 32 kHz from RK809, BT_REG_ON 22 Ω + 10 kΩ |
| `Radxa_ROCK_3B_V1.51_SCH.pdf` (36 pp) | 1,033,166 | p25/36 "WIFI/BT-M.2-KEY-E": second-source confirmation of the same filter and 22 Ω practice |

**Antenna / connector datasheets**
`C88374_UFL-R-SMT-1_80.pdf` 500,362 · `C18221168_CONMHF4-SMD-G-T.pdf` 3,727,174 ·
`C22467615_AIWF022_dualband_FPC.pdf` 1,443,258 · `C115720_AN1603-868.pdf` 360,698 ·
`C381193_T3-868M.pdf` 448,168 · `C99665_AN9520-245.pdf` 282,019 ·
`C56127461_KH-FPC2.4G-1.13IPEX1-80mm.pdf` 6,355,927

**Driver source** in `driver/` (from `github.com/TXW8301/TXW8301-FMAC-linux-driver`):
`hgic_fmac_core.c` 35,992 · `hgic.h` 22,038 · `utils_if_usb.c` 13,143 · `utils_if_sdio.c` 28,990 ·
`hgic_def.h` 8,761 · `hgic_fmac_hgicf.h` 2,417 · `hgic_fmac_ctrl.c` 3,570 · `Makefile` 4,272 ·
`Makefile.in` 123 · `Kconfig` 161 · `README.md` 4,735 · `how_to_build_with_kernel.txt` 419

**Prices** `lcsc_prices.csv` (16 rows, all LCSC part numbers verified via the `wmsc.lcsc.com/ftps` product
API; JLCPCB SMT API used where LCSC's own search was unavailable).

---

## 5. Open items / what could not be established

1. **AP6256 average / RX / TX / sleep current — not published.** Only "1 A peak" exists. Measure or get
   under NDA. `[UNCONFIRMED]`
2. **AP6256 keepout, series-resistor values, RF matching network, layout rules — not published.** These
   are AMPAK's NDA hardware-integration/layout guide. `[UNCONFIRMED]` — copy from an RK3566/RK3568 EVB
   layout or ask AMPAK; do not invent.
3. **Whether AP6256's LPO may be left floating** if no 32.768 kHz source is available. `[UNCONFIRMED]`
4. **TXW8301 vendor documents are English** — no Chinese translation was needed for the guides used
   (the AH-EVB *schematic* text layer is GBK-mojibake, but the silk notes and title blocks are readable).
5. **TXW8301 is not on LCSC.** C9900047589 → "Page Not Found". Get it from Taixin / a distributor.
6. **Mainline Linux status for TXW8301 not proven** — vendor out-of-tree only as far as any searchable
   source shows; GitHub code-search (401) and raw fetch (429) were rate-limited, so this is strong evidence,
   not proof. `[UNCONFIRMED: exhaustive]`
7. **No India section in any TXW document** — compliance must be engineered and declared by you, not
   inherited from the vendor. `[VERIFIED absence]`
