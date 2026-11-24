# RK3562 small board — storage & external I/O research

Rev 0.1 · 2026-11-25 · sources in `datasheets/`, helper scripts in `tools/`

**Currency:** all INR figures = USD × **92.92** (Frankfurter reference rate, 2026-11-24,
<https://api.frankfurter.dev/v1/latest?base=USD&symbols=INR>). The board brief used INR 95/USD,
so budget-table INR figures in `docs/brief.md` run ~2.2 % high relative to this document at the same
USD price. Prices are **ladder price at the quoted quantity**, not an average; stock is LCSC
`stockNumber`.

**Read the quantity rung before comparing to the brief.** The eMMC is the one place where this
matters materially: C499918 is **INR 1,961 at qty 1** but **INR 1,581 at the 112-pc Tray rung**
(USD 17.0146 × 92.92), and minPacket is 112. The brief's INR 1,701 sits between those two and
matches neither exactly, so treat it as a planning figure rather than a quote.

**Tag legend**
`[VERIFIED: file, p<page>]` — read out of the local file named; page = PDF page index (1-based) or line
`[INFERRED]` — my engineering conclusion from verified inputs; not stated by any single document
`[UNCONFIRMED]` — could not be sourced in this session; do not treat as a design fact

---

## 0. Headline corrections to the brief

1. **C499918 is NOT Longsys/FORESEE, Biwin or Kingston. It is Samsung `KLM8G1GETF-B041`.**
   [VERIFIED: C499918_SAMSUNG_KLM8G1GETF-B041.pdf, p1] The brief's manufacturer guess was wrong on
   all three candidates. The *specification* in the brief (8 GB, 8-bit, eMMC 5.1, FBGA-153 11.5×13)
   is correct and the part is in stock — so this is a naming correction, not a sourcing problem.
2. **C499918 stock is thin and its price is high for 8 GB.** Stock 546 pcs at USD 21.10 (INR 1,961),
   minPacket 112 Tray. For ~the same money, **C499919 `KLMAG1JETD-B041` is the 16 GB sibling in the
   same package and same ballout** — double the capacity for the same price. If capacity is not
   contractually fixed at 8 GB, take C499919 and delete the "16 GB upgrade" future SKU.
3. **Neither FORESEE nor Kingston is a viable alternate.** Every FORESEE eMMC on LCSC
   (C520991 / C719922 / C719923) is stock 0; Kingston `EMMC08G-*` variants are stock 0 except
   single-digit remnants. Micron `MTFC8GAKAJCN-*` and SK hynix `H26M41204HPR` are stock 0.
   The only real in-stock 8 GB alternates are C2987689 (MK, ~2× the price) and C577445
   (SanDisk industrial, ~3.3× the price).
4. **CH224K (C970725) is stock 0 at LCSC** — do not design it in despite the attractive price.
   HUSB238 is the in-stock equivalent for the same job.
5. **The RK3562 public datasheet contains no Maskrom / recovery strap pin.** grep for
   `MASKROM|MaskROM|maskrom|RECOVERY` over the whole 3,410-line text dump returns **0 hits**
   [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt]. Any "Maskrom button per Rockchip reference
   design" claim would be invented. §5 gives a defensible strap instead.

---

## 1. eMMC — 8 GB, 8-bit, HS400

### 1.1 Identity

| field | value | source |
|---|---|---|
| LCSC | C499918 | LCSC detail API |
| MPN | `KLM8G1GETF-B041` | [VERIFIED: C499918_SAMSUNG_KLM8G1GETF-B041.pdf, p1] |
| Mfr | Samsung | same |
| Package | 153-FBGA, 11.50±0.10 × 13.00±0.10 × 0.70±0.10 mm, ball Ø0.30±0.05, **0.50 mm pitch**, 13×13 array, #A1 index | [VERIFIED: …p6] |
| Density / organisation | 8 GB, "64Gb × 1" NAND, eMMC 5.1 | [VERIFIED: …p1, p4] |
| Datasheet | Rev 1.21, Jul 2017, 28 pp, 430,790 B | local file |
| MSL / ECCN | MSL 3 / 3A991b1a | LCSC detail API |
| Stock / price | **546** / USD 21.10 @1 → 19.14 @10 → 18.43 @30 → 17.01 @112 | LCSC detail API |
| INR @1 | **1,961** | ×92.92 |

Family (same datasheet, different densities): `KLM8G1GETF-B041` 8 GB, `KLMAG1JETD-B041` 16 GB,
`KLMBG2JETD-B041` 32 GB, `KLMCG4JETD-B041` 64 GB [VERIFIED: …p1].

### 1.2 Supplies — confirmed

- **VCCQ (memory controller / I/O) = 1.70–1.95 V** → the 1.8 V rail. [VERIFIED: …p4]
  Exact text: *"Power : Interface power → VCCQ(1.70V ~ 1.95V) , Memory power → VCC (2.7V ~ 3.6V)"*.
- **VCC / VDDF (NAND array) = 2.7–3.6 V** → the 3.3 V rail. [VERIFIED: …p4]
- `VDDi` is *"Internal power node to stabilize regulator output to controller core logics"*
  [VERIFIED: …p5]. **The datasheet does not state a VDDi bypass capacitor value** — grep for
  `1uF|1 µF|0.1uF|capacitor` returns **0 hits** across the document. Use **1 µF X7R to GND at each
  VDDI ball**, per JEDEC eMMC practice. [INFERRED — JEDEC/industry practice, not this datasheet]
- **Rails are 1.8 V Q + 3.3 V C, not "1.8 V for both".** The brief's "VCC 3.3 V, VCCQ 1.8 V" is
  correct. Do **not** run VCCQ at 3.3 V: the part is a 1.8 V-signalling eMMC, and HS400 requires it.
- HS400 needs 8-bit **only** and 1.8 V signalling [VERIFIED: …p4 key features].

### 1.3 Bus, pull-ups and the data-strobe subtlety

Signal descriptions [VERIFIED: …p5]:
- `CLK` — clock input, 0–200 MHz (boot 0–52 MHz).
- `CMD` — *"bidirectional signal … Command operates in two modes, **open-drain for initialization**
  and **push-pull for fast command transfer**."*
- `DAT0-7` — *"Bidirectional data channels. It operates in push-pull mode."*
- `Data Strobe` — *"generated from **eMMC to host**. In HS400 mode, read data and CRC response are
  synchronized with Data Strobe."*
- `RST_n` — *"H/W reset signal pin"*; function selected by `RST_n_FUNCTION` = EXT_CSD[162],
  default `0x00` (i.e. reset enabled) [VERIFIED: …p21].

Bus load table [VERIFIED: …p28, Tables 36 & 37]:

| line | parameter | value | note in source |
|---|---|---|---|
| CMD | `RCMD` pull-up | **4.7 – 100 kΩ** | *"to prevent bus floating"* |
| DAT0–DAT7 | `RDAT` pull-up | **10 – 100 kΩ** | *"to prevent bus floating"* |
| DAT1–DAT7 | `Rint` internal pull-up | 10 – 150 kΩ | already inside the part |
| **Data Strobe** | **`RData Strobe` pull-DOWN** | **10 – 100 kΩ** | HS400 table — this is a **pull-down to GND** |
| all | `CDEVICE` | 12 pF (36) / 6 pF (37, HS400) | sum of host+bus must be < 20 pF |
| all | `CL` HS400 | 13 pF | single device |
| all | max signal-line inductance | 16 nH | fPP ≤ 52 MHz |

**The single most commonly botched item on this bus: DS (EMMC_STRB) needs a 10–100 kΩ pull-DOWN to
GND, not a pull-up.** Pulling DS up breaks HS400 read timing. Use **22 kΩ to GND** — inside the
window, and low enough to define the level when the eMMC is not driving. [value INFERRED]

Recommended external set (all 1 %, 0201 or 0402) [values INFERRED within the verified windows]:

| net | R | to |
|---|---|---|
| `EMMC_CMD` | 47 kΩ | VCCQ 1.8 V |
| `EMMC_D0` … `EMMC_D7` (D0 only if you want an external one; D1–D7 have internal pull-ups) | 47 kΩ on **D0** (and optionally D1–D7) | VCCQ 1.8 V |
| `EMMC_STRB` | **22 kΩ** | **GND** |
| `EMMC_RST_n` | 47 kΩ | 3.3 V (VCC domain — RST_n is a NAND-side input) |
| `VDDI` | 1 µF X7R | GND |

Caution: Samsung explicitly assigns the pull-up choice and value to the host —
*"Host is responsible to choose the external pull-up and open drain resistance value"*
[VERIFIED: …§8.4.1]. So the above is a host-side decision the datasheet delegates, not a
contradiction of it.

### 1.4 Is it in Rockchip's "supported list"?

There is **no per-MPN supported-memory list for RK3562**. What exists is a controller-capability
statement, and the part sits inside it:

> *"Compatible with standard iNAND interface; Compatible with eMMC specification 4.41, 4.51, 5.0 and
> 5.1; Support three data bus width: 1bit, 4bits or 8bits; Support up to HS200 and HS400"*
> [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt, §eMMC]

KLM8G1GETF-B041 is eMMC 5.1, 8-bit, HS400-capable ⇒ within the stated envelope. [INFERRED]
The `rkbin` release notes (`RK3562_EN.md`, 26,819 B) cover only DDR init / BL31 / BL32 / SPL blobs
and say nothing about eMMC vendors — there is no vendor whitelist to consult. [VERIFIED by inspection]

**Board-level caution:** whether HS400 is usable at all depends on signal integrity through the
FCCSP478L fanout on 8–10 layers. Populate `EMMC_STRB` even if you first release at HS200 — the
pull-down is the only cost, and it is required the moment HS400 is enabled. [INFERRED]

### 1.5 RK3562 pin assignment for the eMMC

[VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt — pin/ball list]

| eMMC | RK3562 pin name | Ball |
|---|---|---|
| D0 | `EMMC_D0/FSPI_D0/GPIO1_A0_u` | 1N14 |
| D1 | `EMMC_D1/FSPI_D1/GPIO1_A1_u` | 1N15 |
| D2 | `EMMC_D2/FSPI_D2/GPIO1_A2_u` | 1M9 |
| D3 | `EMMC_D3/FSPI_D3/GPIO1_A3_u` | 1N6 |
| D4 | `EMMC_D4/GPIO1_A4_u` | 1N5 |
| D5 | `EMMC_D5/GPIO1_A5_u` | 1N4 |
| D6 | `EMMC_D6/GPIO1_A6_u` | 1N1 |
| D7 | `EMMC_D7/GPIO1_A7_u` | 1N10 |
| CLK | `EMMC_CLK/FSPI_CLK/GPIO1_B1_d` | 1P13 |
| CMD | `EMMC_CMD/FSPI_CSN0/GPIO1_B0_u` | 1P14 |
| STRB (DS) | `EMMC_STRB/FSPI_CSN1/GPIO1_B2_d` | 1P10 |

All 11 balls exist and are dedicated (no conflict with the boot-SPI option if we do not populate SPI
flash). [VERIFIED — same table]

### 1.6 Alternates, ranked

| rank | LCSC | MPN | Mfr | Cap | Pkg | Stock | USD@1 | INR | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 0 | **C499919** | `KLMAG1JETD-B041` | Samsung | **16 GB** | FBGA-153 | 274 | 21.11 | 1,962 | **best value — same price, 2× density, same ballout** |
| 1 | C499918 | `KLM8G1GETF-B041` | Samsung | 8 GB | FBGA-153 | **546** | 21.10 | 1,961 | the specified part; in stock |
| 2 | C2987689 | `MKEV008GCB-SC510` | MK | 8 GB MLC | FBGA-153 | 354 | 40.54 | 3,767 | drop-in electrically, **~1.9× cost**; LCSC lists it as C499918's alternate |
| 3 | C19185994 | `THGBMNG5D1LBAIT` | KIOXIA | 8 GB | WFBGA-153 | 44 | 23.71 | 2,203 | stock too thin for production |
| 4 | C577445 | `SDINBDG4-8G-XI1` | SanDisk | 8 GB | BGA-153 | 1,640 | 69.41 | 6,450 | industrial temp only justification |

Not viable: all FORESEE, all Kingston `EMMC08G-*`, all Micron `MTFC8GAKAJCN-*`, SK hynix
`H26M41204HPR` — stock 0. [VERIFIED via LCSC/JLC queries, see §7]

---

## 2. USB-C — receptacle, CC logic, and the VBUS/ID problem

### 2.1 What the board actually needs from this connector

Two functions only:
(a) take 5 V at up to **2 A** to charge a 1S cell;
(b) present the RK3562 as a **USB2 device** so Maskrom download works with a host PC.

RK3562 side: *"Support system code download by the following interface: USB OTG interface (Device
mode)"* [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt, p6–7], and the USB block is a
*"USB 3.0 Dual-Role Device (DRD) Controller — USB3.0/USB2.0 OTG A device and B device basing on ID"*
[VERIFIED: same]. Relevant balls: `USB30_OTG0_DM` (1E4), `USB30_OTG0_DP` (1E5),
`USB30_OTG0_VBUSDET` (**M25**), `USB30_OTG0_ID` (**M26**).

Nothing on this board needs SuperSpeed, DisplayPort alt-mode, or source/OTG-VBUS-out beyond what the
BQ25895 boost provides internally.

### 2.2 Recommendation

> **16-pin receptacle + HUSB238 PD-sink requestor + BQ25895 (already in BOM) with a TS3USB221 D+/D−
> mux steered by the BQ25895 `DSEL` pin.**

Parts:

| role | LCSC | MPN | Mfr | Pkg | Stock | USD | INR |
|---|---|---|---|---|---|---|---|
| receptacle | **C165948** | `TYPE-C-31-M-12` | Korean Hroparts | SMD right-angle, 16P, 7.35 mm | 429,825 | 0.19 @5 | 18 |
| PD sink controller | **C7471904** | `HUSB238_002DD` | Hynetek | DFN-10L 3×3 | 15,201 | 0.59 | 55 |
| charger (existing) | C80200 | `BQ25895RTWR` | TI | QFN-24-EP 4×4 | 6,310 | 1.74 | 161 |
| D+/D− mux | C130085 | `TS3USB221RSER` | TI | UQFN-10 1.5×2 | 15,515 | 0.30 @5 | 28 |
| ESD on D+/D− & CC | C2827654 | `USBLC6-2SC6` | TECH PUBLIC | SOT-23-6 | 183,300 | 0.05 @10 | 5 |

**Total added cost for the USB-C chain (BQ25895 already in the BOM, so excluded):
INR 18 + 55 + 28 + 4 + 7 = INR 112** (receptacle + PD sink + mux + 2-ch ESD + gating P-FET).
The brief's USB-C allowance is INR 45 — that allowance is **not achievable** if both a PD contract
and a D+/D− data mux are required. INR ~115 is the honest number; state it to whoever owns the BOM.
If the product is declared **sink-only** and a plain DCP is acceptable, drop the HUSB238 and the
HUSB238 `GATE` FET (INR −62) and Option A below becomes viable at INR ~51.

### 2.3 Why not the two alternatives

**Option A — 5.1 kΩ `Rd` on CC1/CC2 + BQ25895 D+/D− detection (the "free" option).**
Mechanically this works: two 5.1 kΩ pull-downs advertise a sink, a Type-C source then applies 5 V,
and the BQ25895's own BC1.2 / DCD / MaxCharge state machine identifies SDP vs CDP vs DCP and sets
`IINLIM` accordingly [VERIFIED: C80200_TI_BQ25895RTWR.pdf, §D+/D− detection, `AUTO_DPDM_EN`].
Its cost is essentially zero.
But it has three defects here:
- **No explicit current contract.** Without PD, draw is whatever the source's `Rp` implies, capped by
  the BQ25895 `ILIM`/`IINLIM`. You cannot ask for exactly 2 A; you discover the limit after the fact.
  Fine on a DCP, unreliable on a PC port or a multi-port charger that shares current.
- **`5.1 kΩ` is the wrong value for a *host*.** If the board is ever the source (BQ25895 boost mode
  is present and `PMID` can source 4.5–5.5 V at 3.1 A [VERIFIED: C80200, §Boost Mode]), `Rd` on both
  CC pins is a sink-only signature and must be replaced by an `Rp` — i.e. a real controller or an
  explicit sink-only declaration. Declaring the port **sink-only in the product spec** is the cheap
  way out; then Option A is defensible.
- **The D+/D− conflict is not solved.** `D+`/`D−` must serve *both* the BC1.2 detector *and* the
  RK3562 USB2 PHY. They cannot be hard-wired to both.

**Option B — FUSB302B (C132291, onsemi, WFQFN-14, stock 42,169, USD 0.82 / INR 76).**
This is a full Type-C TCPC with PD BMC PHY, `CC1`/`CC2`, and a `VBUS` sense input rated to 28 V
[VERIFIED: C132291_onsemi_FUSB302BMPX.pdf]. 7-bit I2C address **0x22** (write 0x44 / read 0x45) per
Table 4 p20 for `FUSB302BMPX` — the address *is* in the datasheet, contrary to an earlier doubt in
this project. It is **overkill** for a 5 V/2 A sink: it needs firmware in the boot path, adds an I2C
bus, and still requires an external VBUS switch. Choose it only if the product later needs
DRP/source role or PPS. **Do not choose CH224K (C970725): stock 0.**

### 2.4 Exact configuration

**HUSB238 strap resistors** [VERIFIED: C7471904_Hynetek_HUSB238_002DD.pdf, Table 6 p9 / Table 7 p10;
both pins are driven by an internal 100 µA current source, so the resistor *sets* a voltage]:

- `VSET` (pin 8) → **0 Ω to GND** ⇒ requests **5 V** (table entry `0 → 5 V`).
- `ISET` (pin 9) → **10.5 kΩ to GND** ⇒ requests **2.0 A** (table entry `10.5 → 2.0`).
- `VIN` (pin 1) → VBUS at the connector, with **1 µF X7R to GND placed at the pin** (datasheet
  instruction: *"建议将此引脚连接到VBUS 的Type-C 连接器，并靠近此引脚近距离摆放1 μF 瓷片电容"*).
- `CC1`/`CC2` (pins 4/5) → straight to the receptacle `CC1`/`CC2`. No external `Rd`.
- `GATE` (pin 10, open-drain) → through a series resistor to the gate of an external **P-MOSFET**
  used as the VBUS inrush/back-feed disconnect. Parts: `AO3401A` (C15127, stock 1,088,774, USD 0.08)
  or the UMW equivalent C347476 (USD 0.03). Datasheet: *"如不使用，请保持此引脚浮空"* — leave floating
  if unused.
- `SDA`/`SCL` (6/7) → optional to the SoC for reading the negotiated PDO; **not required** if the
  strap resistors are fixed.

The HUSB238 RDO algorithm takes the **lower** of the VSET/ISET-derived request and its factory
default (20 V / 3.25 A), then walks source PDOs from the highest voltage down and picks the first with
`V_PDO ≤ V_RDO` **and** `I_PDO ≥ I_RDO` [VERIFIED: …p10]. With 5 V/2.0 A strapped, a 5 V/3 A charger
yields a 5 V/2 A contract and a 5 V/1.5 A charger yields 5 V/1.5 A — no negotiation failure either way.

**D+/D− handoff (this is the part that is usually got wrong).**
BQ25895 `DSEL` (pin 24) is purpose-built for exactly this:
> *"Open-drain D+/D− multiplexer selection control. Connect the DSEL to a logic rail via 10-kΩ
> resistor. The pin is normally float and pull-up by external resistor. During Input Source Type
> Detection, the pin drives low to indicate the device D+/D− detection is in progress and needs to
> take control of D+, D− signals. When detection is completed, the pin keeps low when DCP or
> MaxCharge is detected. The pin returns to float and pulls high by external resistor when other
> input source type is detected."*
> [VERIFIED: C80200_TI_BQ25895RTWR.pdf, pin table]

Wire `DSEL` as the select input of a **TS3USB221** (C130085): port A = RK3562 `USB30_OTG0_DP/DM`,
port B = BQ25895 `D+`/`D−`. `DSEL` low during detection ⇒ charger owns the pins; `DSEL` released ⇒
the SoC owns them. Add the 10 kΩ pull-up to 1.8 V (or 3.3 V) on `DSEL` as the datasheet requires.
Result: BC1.2 detection and Maskrom both work, and they never fight.

**VBUS / ID handling.**
- `USB30_OTG0_ID` (M26) — this port is a **permanent B-device** (peripheral) on this board, so strap
  `ID` to GND through **10 kΩ** and do not route it to the connector. A 16-pin Type-C has no ID pin
  at all (CC replaces it), so there is nothing to route. [INFERRED from the verified "A device and B
  device basing on ID" description + USB OTG convention]
- `USB30_OTG0_VBUSDET` (M25) — needs a divider from the *connector* VBUS to a SoC-safe level. The
  RK3562 public datasheet gives **no** `VBUSDET` threshold or divider ratio (Table 3-10/3-11 cover
  only MIPI AC parameters) ⇒ **divider values [UNCONFIRMED]**. Start from 100 kΩ / 100 kΩ (÷2, giving
  2.5 V at 5 V VBUS) and confirm against the RK3562 TRM, which is not reachable from this machine
  (`opensource.rock-chips.com` → *"No such host is known"*).
- `VBUS` isolation for battery operation: **the BQ25895 already provides it.** Its integrated
  power path regulates `SYS` from whichever of VBUS / BAT is valid, so the board runs from battery
  with no VBUS present and no extra ideal-diode or load switch. [VERIFIED: C80200, §Boost Mode /
  power-path description] The only back-feed risk is the external P-MOSFET on the HUSB238 `GATE`, and
  reverse-blocking it is the reason to fit that FET at all.
- Add `USBLC6-2SC6` on `D+`/`D−` (and, if the SoC has no internal CC protection, on `CC1`/`CC2`).
  Verified ratings: 12 V clamp, 6 A Ipp, `Vrwm` 5 V, 2 channels [VERIFIED: C2827654_TECHPUBLIC_USBLC6-2SC6.pdf].

### 2.5 Receptacle choice — 16-pin vs 24-pin

Read the actual pin tables off the manufacturer drawings:
[C165948 rendered drawing, `tools/tc16_p1.png`; C129018 `tools/tc24_p1.png`]

16-pin `TYPE-C-31-M-12` signal table:
`A1 GND · A4 VBUS · A5 CC1 · A6 DP1 · A7 DN1 · A8 SBU1 · A9 VBUS · A12 GND`
`B1 GND · B4 VBUS · B5 CC2 · B6 DP2 · B7 DN2 · B8 SBU2 · B9 VBUS · B12 GND`

24-pin `TYPE-C-31-M-04` adds, besides the above, `A2 SSTXp1 · A3 SSTXn1 · A10 SSRXn2 · A11 SSRXp2 ·
B2 SSTXp2 · B3 SSTXn2 · B10 SSRXn1 · B11 SSRXp1`.

**Decisive point: the 16-pin part already carries `DP1/DN1` *and* `DP2/DN2`, i.e. both plug
orientations are wired.** So USB2 works either way round without a mux on the data lines, and the
16-pin part costs ~3.8× less than the 24-pin (INR 18 @5 vs INR 68 @1 — note the differing
quantity rungs) while being 2.5 mm shorter (7.35 vs 9.87 mm).
→ **Recommend 16-pin C165948.**

Ratings, verified off the drawing: 16-pin is **5 A / 20 V, −30…+80 °C, insertion 0.5–2.0 kgf,
durability 10,000 cycles**; 24-pin is **5 A / 100 V AC, −30…+85 °C, 5–20 N insertion, 10,000 cycles**.
Both comfortably cover 2 A charging. Note the LCSC detail API publishes **no qty-1 price rung** for
C165948 — lowest is qty 5 @ USD 0.19 — so single-unit pricing must come from the assembly quote.

---

## 3. MIPI DSI display and MIPI CSI camera FPC

### 3.1 Connectors (0.5 mm pitch, right-angle SMD, 0.3 mm FFC)

| role | LCSC | MPN | Mfr | Pos | Contact | Lock | Stock | USD@5 | INR | rating |
|---|---|---|---|---|---|---|---|---|---|---|
| **CSI camera** | **C262668** | `AFC01-S22FCA-00` | JUSHUO | 22 | **bottom** | flip-top | 13,280 | 0.13 | 12 | 500 mA / 50 V, −45…+85 °C |
| **DSI display** | **C262671** | `AFC01-S30FCA-00` | JUSHUO | 30 | **bottom** | flip-top | 30,895 | 0.12 | 11 | 500 mA / 50 V, −45…+85 °C |
| alt display | C11095 | `AFC07-S30ECC-00` | JUSHUO | 30 | **top** | slide | 18,972 | 0.16 @9 | 15 | 400 mA / 50 V, −25…+85 °C |

Datasheet wording for the recommended series [VERIFIED: C262668_… / C262671_…]: *"FPC连接器
0.5mm间距翻盖下接H2.0"* — 0.5 mm pitch, flip-top lock, **bottom contact**, 2.0 mm mated height.
`…FCA-00` is the **reel** variant; `…FCC-00` is the same part in tube (*"小批可用管装 / 批货推荐卷装"*).
H2.0 flip-lock is the low-profile choice for a 35×40 mm board.

**⚠ Contact-side risk — read before layout.** The Raspberry Pi 22-pin standard is documented as
compatible with **Amphenol `F32Q-1A7H1-11022`** [VERIFIED: datasheets/rpi_camera_pinouts.adoc,
"Camera connector pinout (22-pin)"]. The JUSHUO parts above are **bottom-contact**; if the RPi
module's flex is drawn for a top-contact connector, plugging it in **mirrors the pin order** and the
pinout below is then wrong at the far end. Two ways out: (i) pick the top-contact JUSHUO equivalent
for the side that must match a specific module, or (ii) specify our own flex. **Do not finalise the
FPC footprints until a physical module has been mated.** [INFERRED — mechanically reasoned; the
contact side of the F32Q is not stated in any document fetched here]

### 3.2 Raspberry Pi-compatible 22-pin pinout (authoritative table)

[VERIFIED: datasheets/rpi_camera_pinouts.adoc, "Camera connector pinout (22-pin)", 5,108 B,
fetched from `raw.githubusercontent.com/raspberrypi/documentation/master/documentation/asciidoc/accessories/camera/pinouts.adoc`]

| pin | name | description | direction/type |
|---|---|---|---|
| 1 | GND | — | ground |
| 2 | CAM_DN0 | D-PHY lane 0 negative | in, D-PHY |
| 3 | CAM_DP0 | D-PHY lane 0 positive | in, D-PHY |
| 4 | GND | — | ground |
| 5 | CAM_DN1 | D-PHY lane 1 negative | in, D-PHY |
| 6 | CAM_DP1 | D-PHY lane 1 positive | in, D-PHY |
| 7 | GND | — | ground |
| 8 | CAM_CN | D-PHY clock negative | in, D-PHY |
| 9 | CAM_CP | D-PHY clock positive | in, D-PHY |
| 10 | GND | — | ground |
| 11 | CAM_DN2 | D-PHY lane 2 negative | in, D-PHY |
| 12 | CAM_DP2 | D-PHY lane 2 positive | in, D-PHY |
| 13 | GND | — | ground |
| 14 | CAM_DN3 | D-PHY lane 3 negative | in, D-PHY |
| 15 | CAM_DP3 | D-PHY lane 3 positive | in, D-PHY |
| 16 | GND | — | ground |
| 17 | CAM_IO0 | GPIO, typically active-high power enable | bidir, 3.3 V |
| 18 | CAM_IO1 | GPIO, clock or LED; some products omit | bidir, 3.3 V |
| 19 | GND | — | ground |
| 20 | SCL | I2C clock | bidir, 3.3 V |
| 21 | SDA | I2C data | bidir, 3.3 V |
| 22 | 3V3 | 3.3 V supply | **output from the Pi board** |

Same document gives the **15-pin** legacy variant (compatible Amphenol `SFW15R-2STE1LF`), used on
flagship Pi models before Pi 5: identical signal order, with lanes 2/3 dropped and pins 11→`CAM_IO0`,
12→`CAM_IO1`, 13→`SCL`, 14→`SDA`, 15→`3V3`. [VERIFIED: same file]

The doc states the I2C lines are *"pulled up to 3.3 V on the Raspberry Pi board"* — so **we must
supply those pull-ups** (2.2 kΩ each, 3.3 V) on our board. [VERIFIED, and our design obligation from it]
CM4IO schematic cross-check (nets per pin) is consistent with the table above
[VERIFIED: rpi_cm4io-datasheet.pdf, sheet 11/CM4_HighSpeed, J15 = DSI0 2-lane, J16 = DSI1 4-lane,
J4 = Camera; extraction scripts `tools/probe_fpc*.py`].

### 3.3 Rails: display side

The 22-pin DSI connector carries **only 3V3, I2C and D-PHY lanes** — no analog rail, no backlight
power. Confirmed from the display side, on three independent Waveshare boards
(2.8 / 4.0 / 8.8 inch DSI LCD), all publishing the identical connector table:
`1 GND · 2 DSI1_DN1 · 3 DSI1_DP1 · 4 GND · 5 DSI1_CN · 6 DSI1_CP · 7 GND · 8 DSI1_DN0 ·
9 DSI1_DP0 · 10 GND · 11 SCL0 · 12 SDA0 · 13 GND · 14 3V3 · 15 3V3`
[VERIFIED: datasheets/waveshare_2.8inch_DSI_LCD.html, waveshare_4inch_DSI_LCD.html,
waveshare_8.8inch_DSI_LCD.html — identical text in all three]. Those modules take their main power
from a **separate 5 V input** (8.8 in: *"Input voltage 4.75 5.00 5.30 V"*, *"input current needs to be
≥ 0.5 A"*), i.e. the panel + backlight driver live on the module.

⇒ For a **raw bare panel** instead of a Waveshare module, we must add the backlight boost ourselves:

| role | LCSC | MPN | Mfr | Pkg | Stock | USD@1 | INR | evidence |
|---|---|---|---|---|---|---|---|---|
| LED boost, first choice | **C82173** | `SY7201ABC` | Silergy | SOT-23-6 | 10,730 | 0.32 | 30 | *"30V High Current Boost LED Driver"*, *"Input voltage range 2.5 to 30V"*, 1 MHz, up to 8 white LEDs in series, CC set by external R [VERIFIED: C82173_Silergy_SY7201ABC.pdf, p1] |
| LED boost, alternate | C71045 | `TPS61169DCKR` | TI | SC-70-5 | 15,600 | 0.40 | 37 | *"38V 高电流升压WLED 驱动器"*, *"2.7V 至5.5V 输入电压"*, PWM dimming [VERIFIED: C71045_TI_TPS61169DCKR.pdf, p1] |

### 3.4 Rails: camera side

**Camera modules carry their own regulators.** The 22-pin interface publishes exactly one supply pin
(22 = 3V3) plus two GPIOs; a module needing 2.8 V analog and 1.8 V I/O generates them on the module
from that 3V3. [VERIFIED by the pin table — there is no other supply pin, and the doc says the 3V3 is
an *output from the Pi board*]

If a **bare sensor** is ever used instead of a module, the board must then generate:
- **1.8 V I/O** — reuse the existing 1.8 V rail (eMMC VCCQ domain) if budget allows;
- **2.8 V analog** — one LDO: **C183080 `TLV70228DBVR`** (TI, SOT-23-5, stock 3,250, USD 0.121,
  **INR 11**), 300 mA low-IQ LDO; dropout 220 mV at 300 mA, 75 mV at 100 mA, 37 mV at 50 mA, all at
  `VOUT = 2.8 V` [VERIFIED: C183080_TI_TLV70228DBVR.pdf, p1 features]. Datasheet downloaded,
  1,357,620 B.

RK3562 D-PHY rails (`MIPI_CSI_RX0/1_AVDD_0V9`, `_AVDD_1V8`, `MIPI_DSI_TX/LVDS_TX_AVDD_0V9`,
`_AVDD_1V8`) are **SoC-internal PHY supplies and must be fed from the PMIC**, not from the FPC.
[VERIFIED: pin names in ../../rk3562/RK3562_datasheet_LCSC.txt] Their exact tolerance is not in the
public datasheet (Table 3-10/3-11 are AC-only) ⇒ tie to the RK809-5 reference design. [UNCONFIRMED values]

### 3.5 Routing constraints

CM4 datasheet, our reference for this class of link:
> *"CSI signals should be routed as 100 Ω differential pairs"*; *"DSI signals should be routed as
> 100 Ω differential pairs"*; *"each signal within a pair [must be matched]"*
> [VERIFIED: rpi_cm4-datasheet.pdf, §2.7/§2.8 p10]

On a 35×40 mm 8–10 layer HDI, that means the 4-lane DSI and any 4-lane CSI group consume most of the
available length-matched inner-layer budget. **Budget one inner layer as "high-speed differential".**
[INFERRED]

---

## 4. Audio

### 4.1 MAX98357A — I2S class-D, filterless

| field | value |
|---|---|
| LCSC / MPN / Mfr | **C910544** / `MAX98357AETE+T` / MAXIM |
| Package | TQFN-16-EP, 3×3 mm |
| Stock / price | **22,271** / USD 1.2575 @1 → 1.0922 @10 · **INR 117** |
| Datasheet | 4,442,589 B, local `C910544_MAXIM_MAX98357AETE_T.pdf` |

**Supply.** *"VDD, which ranges from 2.5V to 5.5V, powers the IC, including the speaker amplifier."*
[VERIFIED: …p33] So it runs directly off the board 3.3 V or 5 V rail — no separate analog rail.

**Required external components — the complete list.** *"Bypass VDD with a 0.1 µF and 10 µF capacitor
to GND. Some applications might require only the 10 µF bypass capacitor, making it possible to
operate with a single external component."* [VERIFIED: …p33]
⇒ **0.1 µF + 10 µF on VDD, both X7R/X5R, placed at the pin.** That is the entire external BOM.
No output filter, no bootstrap capacitor, no ferrite beads — grep for `ferrite`/`bead` across the
datasheet returns **0 hits**. [VERIFIED by grep]

**Filterless operation.** *"A filterless spread-spectrum modulation scheme eliminates the need for
output filtering found in traditional Class D devices"*; *"Sophisticated Edge Rate Control Enables
Filterless Class D Outputs"*; Figure 14 is *"EMI with 12in of Speaker Cable and No Output Filtering"*.
[VERIFIED: …p1, p.~EMI section]
**Speaker condition:** *"Use a speaker with a series inductance > 10 µH. Typical 8 Ω speakers exhibit
series inductances in the 20 µH to 100 µH range."* [VERIFIED: …Speaker section] — this is the real
constraint on speaker choice, not the impedance.

**Output power.** 3.2 W at THD+N = 10 %, gain 12 dB, `ZSPK = 4 Ω + 33 µH`; 2.5 W at THD+N = 1 %;
92 % efficiency into 8 Ω + 68 µH; quiescent 2.4 mA; output noise 22.8 µV<sub>RMS</sub> A-weighted;
current limit 2.8 A typ; θ<sub>JC</sub> 7 °C/W. [VERIFIED: …p5 electrical characteristics]

**Gain setting** — Table 8, p28 [VERIFIED]:

| `GAIN_SLOT` (pin 2) connection | gain |
|---|---|
| GND via 100 kΩ ±5 % | 15 dB |
| GND direct | 12 dB |
| **unconnected** | **9 dB**  ← use this for a single default; no part needed |
| VDD direct | 6 dB |
| VDD via 100 kΩ ±5 % | 3 dB |

Electrical table confirms the windows 14.4/15/15.6, 11.4/12/12.6, 8.4/9/9.6, 5.4/6/6.6,
2.4/3/3.6 dB in that order. In TDM mode gain is fixed at 12 dB. [VERIFIED: …p28 + electrical table]

**Channel select** — Table 5, p17 [VERIFIED]: `SD_MODE` high ⇒ Left; pull-up `RSMALL` ⇒ Right;
pull-up `RLARGE` ⇒ (Left/2 + Right/2); low ⇒ shutdown. Pull-up values are VDDIO-dependent
(Table 6): at **VDDIO 1.8 V → `RSMALL` 69.8 kΩ, `RLARGE` 300 kΩ**; at **VDDIO 3.3 V → 210.2 kΩ /
634 kΩ**. Trip points `B2` 1.4 V, `B1` 0.77 V, `B0` 0.16 V typ. If `SD_MODE` is driven by an
open-drain GPIO, add ~2 kΩ in series. [VERIFIED: …p6/p17]

**Pin map** (TQFN ball → pin no.): `A1`=4 `SD_MODE`, `A2`=7,8 `VDD`, `A3`=9 `OUTP`, `B1`=1 `DIN`,
`B2`=2 `GAIN_SLOT`, `B3`=10 `OUTN`, `C1`=16 `BCLK`, `C2`=3,11,15 `GND`, `C3`=14 `LRCLK`;
pins 5,6,12,13 = N.C.; EP *"not internally connected"* — tie to a solid ground plane for thermal
only. [VERIFIED: …pin configuration]

**I2S format and clock caveats** [VERIFIED: …p.~Digital Interface]:
- `MAX98357A` = standard I2S (1 BCLK delay after LRCLK); `MAX98357B` = left-justified.
- LRCLK supports **only** 8 / 16 / 32 / 44.1 / 48 / 88.2 / 96 kHz —
  *"LRCLK clocks at 11.025 kHz, 12 kHz, 22.05 kHz and 24 kHz are NOT supported."*
- Never stop LRCLK while BCLK is running (produces a large DC offset at the output).
- DC blocker −3 dB at 3.7 Hz; digital filter −3 dB at 0.446×f<sub>LRCLK</sub> (<30 kHz),
  0.47× (30–50 kHz), 0.31× (>50 kHz).

**Layout** [VERIFIED: …Layout section]: use wide low-resistance traces (2 W into 4 Ω through 100 mΩ
gives 1.904 W vs 1.951 W through 10 mΩ); parasitic capacitance on the outputs raises quiescent
current by VDD × 300 kHz × C<sub>par</sub> (≈150 µA at 5 V / 100 pF), so keep the OUT traces short.

**I2S pin-mux choice.** `I2S0_MCLK_M0/GPIO3_A2`, `I2S0_SCLK_M0/UART2_RTSN_M1/GPIO3_A3_d`,
`I2S0_SDI0_M0` exist, but `I2S2_SDO_M0` is the clean output path for driving a speaker amp
[VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt]. MAX98357A does not need MCLK — BCLK + LRCLK +
DIN only — so the `I2S0_MCLK` ball is free for other use. [INFERRED from the amp's 3-wire interface]

### 4.2 Speaker connector

| role | LCSC | MPN | Mfr | Pkg | Stock | USD@qty | INR |
|---|---|---|---|---|---|---|---|
| speaker, SMD (recommended) | **C160352** | `B2B-PH-SM4-TB(LF)(SN)` | JST | SMD, P=2 mm, vertical, 2 pos | 30,170 | 0.23 @5 | 21 |
| speaker, through-hole | C131337 | `B2B-PH-K-S(LF)(SN)` | JST | THT, P=2 mm | 324,560 | 0.034 @20 | 3 |

Both are JST **PH** series, rated **2 A / 100 V**, UL94V-0, tin-over-copper-alloy contacts.
[VERIFIED: C160352_JST_B2B-PH-SM4-TB.pdf; C131337 LCSC detail] 2 A is adequate for the amp's
≈0.9 A RMS at 3.2 W/4 Ω, but is **not** generous if the same connector family is ever considered for
battery charging — use a different series for battery. [INFERRED]

### 4.3 Digital microphone — PDM (recommended) or I2S

**Recommended: TDK InvenSense T3902, PDM.**

| field | value |
|---|---|
| LCSC / MPN / Mfr | **C3171752** / `MMICT390200012` / TDK InvenSense |
| Package | LGA-5, 3.5 × 2.65 × 0.98 mm, bottom port |
| Stock / price | **6,018** / USD 1.5635 @1 → 1.298 @10 · **INR 145** |
| Datasheet | DS-000357 Rev 1.0, 2020-04-15, local `C3171752_TDKInvenSense_MMICT390200012.pdf` |
| Supply / current | 1.65–3.63 V, 650 µA |
| Acoustic | −32 dB sensitivity, 64 dB S/N, 126 dB SPL AOP (HP mode) / 120 dB (Std, LP) |

- Interface: *"The pulse density modulated (PDM) interface allows two microphones to be time
  multiplexed on a data line using a single clock."* [VERIFIED: …p1] — grep for `I2S` in the
  datasheet returns 0 hits; it is PDM only.
- Modes: High Performance, Low Power (AlwaysOn), Standard, Sleep [VERIFIED: …p1].
- **Channel select** [VERIFIED: …p10]: *"DATA 1 (right): SELECT tied to GND; DATA 2 (left): SELECT
  tied to VDD. In this setting, SELECT should be tied to the same voltage source as the VDD pin."*
  ⇒ a stereo pair is two of these on one clock, two data lines, `SELECT` strapped GND / VDD.
- **Decoupling** [VERIFIED: …p10]: *"a 0.1 µF (100 nF) ceramic type X7R capacitor between Pin 5 (VDD)
  and ground"*, close to the pin.
- Clock: 2.4 MHz typical for 50× decimation (also 4.8 MHz, 768 kHz documented).

**Host side.** RK3562 has a PDM receiver with four data inputs, and the pins are shared with I2S0:
`PDM_CLK0_M0` (on `I2S0_SDO1_M0/I2S0_SDI3_M0/PCIE20_CLK`), `PDM_CLK1_M0`
(`I2S0_MCLK_M0/UART2_CTSN_M1/GPIO3_A2`), `PDM_SDI0_M0` (`I2S0_SDI0_M0/GPIO3_B1_d`),
`PDM_SDI1_M0`, `PDM_SDI2_M0`, `PDM_SDI3_M0` [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt].
**Conflict to manage:** `PDM_SDI0_M0` and `I2S0_SDI0_M0` are the same ball, and `PDM_CLK1_M0` shares
with `I2S0_MCLK_M0` — so PDM mic + I2S speaker amp can coexist only if the amp uses `I2S2` and the
mic uses `PDM_*_M0`. Also note *"I2S, PCM and TDM mode cannot be used at the same time"*
[VERIFIED: same file] — muxing is not free.

**I2S alternative.** `SPH0641LU4H-1` (Knowles, LGA-5 3.5×2.7, LCSC stock 516, USD 3.61) is the I2S
variant of the popular SPH0641 family, but at ~INR 335 it is 2.3× the T3902 for no benefit here.
[VERIFIED via LCSC/JLC queries] **Do not** specify `SPH0641LM4H-1`, `MSM261DDB020`, `MSM261DHT006`
or `MSM261DCB002`: they are JLC "expand"-library parts with **no LCSC C-code at all**, so they cannot
be pinned in a BOM by C-number. [VERIFIED: empty `lcscGoodsUrl` in the JLC API response]

---

## 5. Test / programming — pads, not headers

### 5.1 UART console — pads

| role | LCSC | MPN | Pkg | Stock | USD | INR |
|---|---|---|---|---|---|---|
| pogo pad, 2 mm, SMD | C530676 | `KH-204065-DZ` | kinghelm, SMD D=2 mm | 1,575 | 0.1465 @5 | 14 |
| pogo pad, 2 mm, SMD (cheap) | **C2826549** | `BWCD-L5.0W2.0H2.5` | BAT WIRELESS, SMD D=2 mm | **40,345** | 0.0776 | **7** |

Use **three bare 1.6–2.0 mm pads at 2.54 mm pitch** (TX, RX, GND) on the bottom side, plus a
separate 3-pad group for the boot strap. No header is fitted, so nothing protrudes on a 35×40 mm
board; a pogo jig or three spring pins does the job. [INFERRED — mechanical choice]

**Which UART.** Candidates from the RK3562 pin list [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt]:
- `UART0_TX_M0/JTAG_CPU_MCU_TCK_M0/GPIO0_D1_u`
- `UART0_RX_M0/JTAG_CPU_MCU_TMS_M0/GPIO0_D0_u`
- `UART2_TX_M0/PWM7_M0/GPU_AVS/GPIO0_C0_d`, `UART2_RX_M0/PWM6_M0/NPU_AVS/GPIO0_C1_d`
- `PMU_DEBUG` on `SDMMC0_PWREN/I2C4_SCL_M1/GPIO0_A5_d`

`UART0_M0` is the conventional Rockchip debug console and doubles as the JTAG TCK/TMS pair, which is
a bonus (one 5-pad group serves both). **Caveat: that a "PMU_DEBUG Pin" paper exists is not evidence
that UART0 is the Maskrom UART — the RK3562 public datasheet names neither.** [INFERRED; the
Maskrom-stage baud and whether it prints at all must be confirmed on real silicon]

Add **1 kΩ series resistors** on TX and RX at the pad end, and a **USBLC6-2SC6** style clamp is not
needed for pads that are only ever touched by a jig. [INFERRED]

### 5.2 Boot-mode strap

The boot order is fixed in silicon and **is** documented:
> *"Support system boot from the following device: SPI Flash interface, eMMC interface, SDMMC
> interface. Support system code download by the following interface: USB OTG interface (Device
> mode)"* — [VERIFIED: ../../rk3562/RK3562_datasheet_LCSC.txt, p6–7]

There is **no `MASKROM` or `RECOVERY` pin** in the RK3562 ball list (grep: 0 hits), and
`opensource.rock-chips.com` is unreachable from this machine (*"No such host is known"*), so the
Rockchip TRM/EVB recovery circuit cannot be quoted.

Two straps to provide:

1. **`SARADC0_BOOT` (ball D26)** — a real, dedicated pin [VERIFIED: …line 1753]. The name says the
   BootROM samples it at reset, which is exactly how Rockchip parts select boot mode on this family.
   Provide a **2-pad strap**: pad A to `SARADC0_BOOT`, pad B to GND, and a resistor divider from the
   rail to the pin so the ADC reads a defined level in both states.
   **The divider ratio that selects "USB download" is [UNCONFIRMED]** — it is TRM data. Bring the
   pin to a pad with a 100 kΩ to the 1.8 V `SARADC0_AVDD_1V8` and a 100 kΩ to GND as a starting
   point, then sweep with a bench supply / decade box on the first prototype. [value INFERRED]

2. **eMMC `RST_n` hold-low button (the reliable fallback)** — the safe, value-free way to force a
   USB Maskrom download: a button that pulls `EMMC_RST_n` to GND through **1 kΩ** while held.
   eMMC then never initialises, the eMMC boot attempt fails, and the BootROM falls through to
   *"USB OTG interface (Device mode)"* — which is the documented last resort in the quote above.
   `RST_n` is an **input** on the eMMC and is meant to be driven low, so nothing is damaged.
   [INFERRED, but built only from verified inputs: the boot order, and `RST_n` being a H/W reset input]

Add a second identical button on `nPOR` (ball **L3** [VERIFIED]) for a plain reset.

### 5.3 Recovery button

| role | LCSC | MPN | Mfr | Pkg | Stock | USD@qty | INR |
|---|---|---|---|---|---|---|---|
| reset + recovery | **C318884** | `TS-1187A-B-A-B` | XKB Connection | SMD-4P, 5.1 × 5.1 × **1.5 mm**, 160 gf | 344,300 | 0.02 @20 | **2** |

Verified ratings: SPST, 12 V, 50 mA, 100,000 cycles, −30…+85 °C [VERIFIED:
C318884_XKB_TS-1187A-B-A-B.pdf]. At 1.5 mm height it sits below a 2 mm pogo pad stack, so it does not
raise the board's profile. Alternatives in stock: C318886 (19,410), C318887 (39,526), C318888 (23,193);
ALPS `SKQGABE010` C115351 (37,220, USD 0.12) if a branded part is required.

Recommended front-panel arrangement: **one 1.5 mm tact switch for reset, one for eMMC-RST recovery**,
both reachable through a pinhole in the enclosure, plus the three UART pads and the 2-pad
`SARADC0_BOOT` strap. Total cost: INR 4 for the two switches.

---

## 6. Consolidated parts table

All prices USD→INR at 92.92. `@n` = the quantity rung the price was taken from (LCSC publishes
ladder prices only; the qty-1 rung is absent for several connector parts).

| function | part | LCSC | price INR | stock | package | notes |
|---|---|---|---|---|---|---|
| eMMC 8 GB | `KLM8G1GETF-B041` (Samsung) | **C499918** | **1,961** @1 | **546** | FBGA-153 11.5×13 | *brief said Longsys/Biwin/Kingston — actually Samsung*; VCCQ 1.70–1.95 V, VCC 2.7–3.6 V; DS needs 10–100 kΩ **pull-down**; minPacket 112 |
| eMMC 16 GB (**recommended swap**) | `KLMAG1JETD-B041` (Samsung) | **C499919** | 1,962 @1 | 274 | FBGA-153 | same ballout & price, 2× density |
| eMMC 8 GB alternate | `MKEV008GCB-SC510` (MK) | C2987689 | 3,767 @1 | 354 | FBGA-153 | electrically compatible, ~1.9× cost |
| eMMC 8 GB alternate | `THGBMNG5D1LBAIT` (KIOXIA) | C19185994 | 2,203 @1 | 44 | WFBGA-153 | stock too thin for production |
| eMMC 8 GB alternate | `SDINBDG4-8G-XI1` (SanDisk) | C577445 | 6,450 @1 | 1,640 | BGA-153 | industrial temp only |
| USB-C receptacle | `TYPE-C-31-M-12` (Korean Hroparts) | **C165948** | **18** @5 | 429,825 | SMD RA 16P, 7.35 mm | 5 A/20 V; carries DP1/DN1 **and** DP2/DN2 ⇒ reversible |
| USB-C receptacle (alt) | `TYPE-C-31-M-04` | C129018 | 68 @1 | 3,205 | SMD RA 24P, 9.87 mm | adds SS pairs (unused here); ~3.8× cost |
| PD sink controller | `HUSB238_002DD` (Hynetek) | **C7471904** | **55** @1 | 15,201 | DFN-10L 3×3 | `VSET`=0 Ω→5 V, `ISET`=10.5 kΩ→2.0 A |
| charger (existing BOM) | `BQ25895RTWR` (TI) | C80200 | 161 @1 | 6,310 | QFN-24-EP 4×4 | BC1.2/DCD + `DSEL` mux handoff; integrated power path |
| Type-C TCPC (only if DRP needed) | `FUSB302BMPX` (onsemi) | C132291 | 76 @1 | 42,169 | WFQFN-14 2.5×2.5 | I²C **0x22**; overkill for 5 V/2 A sink |
| PD sink (rejected) | `CH224K` (WCH) | C970725 | 40 @1 | **0** | ESSOP-10 | **stock 0 — do not design in** |
| D+/D− mux | `TS3USB221RSER` (TI) | C130085 | 28 @5 | 15,515 | UQFN-10 1.5×2 | 2:1, Ron 6 Ω, 1.1 GHz, steered by `DSEL` |
| VBUS disconnect FET | `AO3401A` | C15127 | 7 @1 | 1,088,774 | SOT-23 | P-FET on HUSB238 `GATE` |
| USB ESD | `USBLC6-2SC6` (TECH PUBLIC) | C2827654 | 4 @10 | 183,300 | SOT-23-6 | 12 V clamp, 6 A Ipp, 2 ch |
| CSI camera FPC | `AFC01-S22FCA-00` (JUSHUO) | **C262668** | **12** @5 | 13,280 | SMD RA 22P, 0.5 mm, bottom contact | flip-top, H2.0; **check contact side vs RPi flex** |
| DSI display FPC | `AFC01-S30FCA-00` (JUSHUO) | **C262671** | **11** @5 | 30,895 | SMD RA 30P, 0.5 mm, bottom contact | flip-top, H2.0 |
| DSI display FPC (alt) | `AFC07-S30ECC-00` (JUSHUO) | C11095 | 14 @9 | 18,972 | SMD RA 30P, 0.5 mm, **top** contact | slide lock |
| backlight boost | `SY7201ABC` (Silergy) | **C82173** | **30** @1 | 10,730 | SOT-23-6 | 2.5–30 V in, 1 MHz, up to 8 LEDs |
| backlight boost (alt) | `TPS61169DCKR` (TI) | C71045 | 37 @1 | 15,600 | SC-70-5 | 2.7–5.5 V in, 38 V WLED |
| 2.8 V analog LDO (bare sensor) | `TLV70228DBVR` (TI) | **C183080** | **11** @1 | 3,250 | SOT-23-5 | 300 mA, 220 mV dropout @300 mA |
| I2S class-D amp | `MAX98357AETE+T` (MAXIM) | **C910544** | **117** @1 | 22,271 | TQFN-16-EP 3×3 | only externals = 0.1 µF + 10 µF on VDD |
| speaker connector | `B2B-PH-SM4-TB(LF)(SN)` (JST) | C160352 | 21 @5 | 30,170 | SMD P=2 mm, 2 pos | PH series 2 A/100 V |
| speaker connector (THT) | `B2B-PH-K-S(LF)(SN)` (JST) | C131337 | 3 @20 | 324,560 | THT P=2 mm | |
| PDM microphone | `MMICT390200012` (TDK T3902) | **C3171752** | **145** @1 | 6,018 | LGA-5 3.5×2.7×0.98 | PDM only; `SELECT` GND=right, VDD=left; 0.1 µF X7R on pin 5 |
| pogo pad | `BWCD-L5.0W2.0H2.5` | C2826549 | 7 @1 | 40,345 | SMD D=2 mm | UART + boot strap pads |
| pogo pad (alt) | `KH-204065-DZ` (kinghelm) | C530676 | 14 @5 | 1,575 | SMD D=2 mm | |
| tact switch (reset / recovery) | `TS-1187A-B-A-B` (XKB) | C318884 | 2 @20 | 344,300 | SMD-4P 5.1×5.1×1.5 | 160 gf, 100k cycles |

**Subtotal of the new parts recommended here** (excluding the eMMC and BQ25895 already in the BOM):

| block | parts | INR |
|---|---|---|
| USB-C chain | C165948 18 + C7471904 55 + C130085 28 + C2827654 4 + C15127 7 | 112 |
| FPC connectors | C262668 12 + C262671 11 | 23 |
| display backlight boost | C82173 | 30 |
| audio amp | C910544 | 117 |
| PDM microphone | C3171752 | 145 |
| speaker connector | C160352 | 21 |
| pogo pads (5 × C2826549) + tact switches (2 × C318884) | | 39 |
| **total** | | **487** |

≈ **INR 487, i.e. 4.9 % of the INR 10,000/board target.** Memory is the dominant line at
INR ~1,960. Add INR 11 if a bare camera sensor is ever used (2.8 V LDO, C183080).

---

## 7. Method, provenance and what is *not* verified

**Data source.** LCSC's public product-detail JSON
(`https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=<C>`, UA + `Referer: https://www.lcsc.com/`)
is the only working LCSC endpoint from this machine: every LCSC *search* path returned 403/404, and
`www.lcsc.com/search?q=` returns a 76 KB JS shell with no product codes in it. Part **discovery** was
therefore done through JLCPCB's component-search API
(`POST /api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList`), which is exact-MPN
reliable but **fuzzy on generic keywords** — "eMMC 8GB" returns junk, "KLM8G1GETF-B041" does not.
Every number in the table above was then re-read from the LCSC detail endpoint (snapshot in
`lcsc_verify.csv`, 22 parts, taken this session).

**Datasheets.** **32** PDFs in `datasheets/` (30 unique + one byte-identical duplicate), every one
> 20 KB (smallest 118,176 B) — the `> 20 KB` audit returns **0 failures**. Text extraction is via `tools/pdfdump.py` (PyMuPDF) because
direct stdout of PDF text dies on cp1252 with `UnicodeEncodeError` on characters such as `Ⓜ`.

**Known-unverified items — do not design against these without another source:**
1. **`USB30_OTG0_VBUSDET` divider values.** The RK3562 public datasheet gives none. [UNCONFIRMED]
2. **`SARADC0_BOOT` divider ratio for "USB download" mode.** TRM data; TRM unreachable. [UNCONFIRMED]
3. **Maskrom baud / whether UART0_M0 prints during Maskrom.** Not stated anywhere fetched. [UNCONFIRMED]
4. **Contact side of the Amphenol `F32Q-1A7H1-11022`** (and hence whether the JUSHUO bottom-contact
   part mirrors an RPi flex). Must be settled with physical parts. [UNCONFIRMED]
5. **Whether HS400 actually closes on this stack-up.** Controller and part both support it; SI is
   the open question. Release at HS200 if the eye closes. [INFERRED risk]
6. **`TYPE-C-31-M-04` mounting style.** LCSC's `productIntroEn` says "24 Position Through Hole" while
   the parametric field says "Surface Mount, Right Angle"; the **manufacturer drawing settles it as
   SMD right-angle** (`tools/tc24_p1.png`) — quoting the intro string alone would be wrong.
7. **VDDi bypass capacitor value** is JEDEC practice, not this datasheet. [INFERRED]

**Environment limits hit.** `web_search` is non-functional in this session (DuckDuckGo provider
returns HTTP 403 on both `html.` and `lite.` endpoints), so all discovery was direct-HTTP. GitHub's
REST API rate-limited out (403) after ~4 calls. `opensource.rock-chips.com` does not resolve
(*"No such host is known"*). `www.raspberrypi.com/documentation/...` returns 403;
`datasheets.raspberrypi.com` 404s for every schematic path tried — so the RPi pinout had to be taken
from the documentation repo's `pinouts.adoc` on branch **master** (the `develop` branch 404s) and
cross-checked against the CM4IO schematic's net names.

---

## 8. File list

```
research/io/
├── findings.md                      this document
├── lcsc_final.csv                   earlier price snapshot, 17 parts
├── lcsc_verify.csv                  authoritative snapshot, 22 parts (this session)
├── datasheets/                      32 PDFs (>20 KB each, 0 failures) + .txt dumps + .adoc/.html sources
├── tools/
│   ├── jlc.ps1                      JLCPCB / LCSC search + detail helpers
│   ├── grab.ps1                     batch datasheet downloader (20 KB audit built in)
│   ├── pdfdump.py                   PyMuPDF → UTF-8 text with page markers
│   ├── render_tc.py                 render connector drawings to PNG
│   ├── probe_fpc.py / probe_fpc2.py / probe_fpc3.py   CM4IO schematic net extraction
│   ├── tc16_p1.png                  C165948 16-pin Type-C drawing (pin table legible)
│   └── tc24_p1.png                  C129018 24-pin Type-C drawing
└── (cross-reference) ../../rk3562/RK3562_datasheet_LCSC.pdf|.txt
```

Datasheets downloaded this session, with byte counts:

| file | bytes | | file | bytes |
|---|---|---|---|---|
| C499918_SAMSUNG_KLM8G1GETF-B041.pdf | 430,790 | | C129018_KoreanHropartsElec_TYPE-C-31-M-04.pdf | 399,959 |
| C499919_SAMSUNG_KLMAG1JETD-B041.pdf | 744,944 | | C130085_TI_TS3USB221RSER.pdf | 1,436,840 |
| C2987689_MK_MKEV008GCB-SC510.pdf | 1,105,412 | | C132291_onsemi_FUSB302BMPX.pdf | 1,292,390 |
| C910544_MAXIM_MAX98357AETE_T.pdf | 4,442,589 | | C165948_KoreanHropartsElec_TYPE-C-31-M-12.pdf | 118,176 |
| C80200_TI_BQ25895RTWR.pdf | 1,812,885 | | C160352_JST_B2B-PH-SM4-TB.pdf | 118,956 |
| C7471904_Hynetek_HUSB238_002DD.pdf | 1,205,926 | | C262668_JUSHUO_AFC01-S22FCA-00.pdf | 1,571,724 |
| C970725_WCH_CH224K.pdf | 353,846 | | C262671_JUSHUO_AFC01-S30FCA-00.pdf | 5,695,537 |
| C3171752_TDKInvenSense_MMICT390200012.pdf | 445,611 | | C11095_JUSHUO_AFC07-S30ECC-00.pdf | 158,743 |
| C183080_TI_TLV70228DBVR.pdf | 1,357,620 | | C82173_Silergy_SY7201ABC.pdf | 180,869 |
| C71045_TI_TPS61169DCKR.pdf | 698,371 | | C2827654_TECHPUBLIC_USBLC6-2SC6.pdf | 2,029,700 |
| C318884_XKB_TS-1187A-B-A-B.pdf | 805,305 | | rpi_cm4io-datasheet.pdf | 10,591,801 |
| rpi_cm4-datasheet.pdf | 11,057,926 | | cm5-datasheet.pdf | 7,707,226 |
| rpi_camera-module-3-product-brief.pdf | 1,244,344 | | 7-inch-display-mechanical-drawing.pdf | 258,453 |

Also present but not cited as a fact source (reference material only):
`7-inch-display-product-brief.pdf` (176,004), `cm5-product-brief.pdf` (436,540),
`raspberry-pi-5-product-brief.pdf` (849,609), `rpi_raspberry-pi-4-reduced-schematics.pdf`
(337,685 — a **single page**, so it cannot yield a pinout), and
`C499918_Samsung_KLM8G1GETF-B041_eMMC.pdf` (430,790) which is **byte-identical to**
`C499918_SAMSUNG_KLM8G1GETF-B041.pdf` (an early duplicate download; cite the uppercase name).
