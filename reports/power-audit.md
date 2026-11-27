# Power-rail audit — `small-board` (RK3562)

**Auditor:** subagent `power-audit` · **Date:** 2026-11-28
**Netlist of record:** `%TEMP%\auditK.net`, exported 2026-11-28 01:18 IST with
`kicad-cli 9.0.7 sch export netlist --format kicadsexpr` →
**334 nets / 1551 nodes / 295 components**.
Every number below is quoted from that file or from a file named beside it.

> **The schematic was being rewritten by other agents throughout this audit.**
> Five exports taken over ~2 hours gave 281 / 314 / 334 / 336 / 334 nets. Every
> figure in this report is pinned to `auditK.net` (01:18) unless stated otherwise,
> and §8 lists which claim belongs to which export. Re-run §1's method after the
> tree is final — it takes one command and two minutes.

---

## 0. Headline

The task premise was: *"a rail with two nodes — a capacitor and an SoC ball — passes the
orphan check while having no source at all."*

**Result: zero rails of that class remain.** The `VCCIO1..VCCIO6` defect really is fixed —
all 62 RK3562 supply balls sit on strictly-driven nets (§5).

**But the same *invisible* failure mode is alive in a different place, and it is worse:**
**25 net names are split into two or three disjoint nets each**, because `Part.label()`
draws a *sheet-scoped* label for cross-sheet signals. The RK809 is electrically **off the
I²C bus**, the power button reaches nothing, RESETB never reaches the SoC, and the battery
current-sense input is disconnected from its shunt. That is §3.1 (D1) — a verified,
board-killing defect.

**No SINK-ONLY power rail exists. Six decoupling defects exist. The worst datasheet
contradiction is the RK809 BUCK3 divider: the sheet's 68.1 k/100 k gives 1.35 V, the
vendor's own diagram's 120 K/82 K would give 1.97 V — enough to destroy the DDR3L.**

---

## 1. Method — why the classification can be trusted

Four wrong parsers preceded the working one; each failure mode is a trap worth recording.

| Attempt | Failure | Lesson |
|---|---|---|
| v1 | Any `U*` ref treated as a driver | Ref prefixes cannot distinguish a regulator output from an IC supply pin → all 44 rails "DRIVEN", 0 defects |
| v2 | Series-element recursion searched the *far pin inside the current net* | Never matches → every 0 Ω link and every buck inductor read as open; all rails falsely SINK-ONLY |
| v3.0–3.2 | Wrong netlist sectioning → `nets=0` | A **silent zero**, not a crash. Section order must be verified, not assumed |
| v3b | Recursion walked through an LED and a 10 kΩ divider | A diode is not a conduction path; neither is a 100× tap |

**Authoritative source/sink signal — the netlist's own pin electrical types**
in `(libparts … (pin (num "N") (name "…") (type "…")))`:

```
(pin (num "3")  (name "LDO7") (type "power_out"))    <- a real source
(pin (num "11") (name "VCC1") (type "unspecified"))  <- a load
```

Whole-netlist type histogram: `bidirectional` 336 · `unspecified` 274 · **`power_in` 235** ·
`no_connect` 127 · `input` 63 · `passive` 26 · **`power_out` 25** · `output` 2.

**Section order in the export is counter-intuitive and was verified:**
`(export` → `(sheets` → `(components` → `(libparts` → `(nets`. **Nets are LAST.**
Line anchors in the 470 KB first export: components 230, libparts 4644, nets 6125, total
7845 lines.

**A source is** a `power_out` pin, a connector pin, a PWR_FLAG, or a low-Z series element
(`L*`, `FB*`, or `R*` whose value matches `^\s*(0\s*(R|Ω|ohm)?|[\d.]+\s*(u|n|µ)H|[\d.]+\s*R\s*$)`)
whose far side is itself strictly sourced. **Resistors above ~1 Ω, diodes, LEDs and capacitor
paths are not conduction paths** — that exclusion is what made v3b wrong and v4 right.

Recursion finds the far pin as `REFNETS[ref]` — *all* nets the ref touches — not by
searching inside the current net.

**RK3562 supply balls are typed `power_in` in the schematic symbol** (165 of 478 pins:
`Counter(bidirectional 290, power_in 165, input 22, passive 1)`); the *symbol's* ball names
carry the rail, so SoC coverage is checked by name through `nets._is_power_name()` /
`nets.rail_for()`. `[VERIFIED: auditK.net libparts + generators/nets.py]`

---

## 2. Every power rail

Class: **DRIVEN** = ≥1 real source reachable · **SINK-ONLY** = loads only · **DANGLING** = 1 node.
Capacitance summed over `C*` refs on the net; `CAP_RE` tolerates a trailing voltage suffix
(`"22uF 10V"`). `"DNP"` values (`C612`, `C708`) correctly do not parse. `[VERIFIED: auditK.net]`

| Rail | Nodes | Class | Source | Total µF | Smallest µF | 100 nF | Verdict |
|---|---|---|---|---|---|---|---|
| `VCC_3V3` | 63 | DRIVEN | `power_out U301.58 SWOUT1` → FB701 → J901/J1001 | 32.60 | 0.1 | yes | OK |
| `VCC_DDR` | 56 | DRIVEN | `power_out U301.25 SW3` → L303 0.47 µH 3 A | 54.20 | 0.1 | yes | OK |
| `VTT` | 33 | DRIVEN | `power_out U203.3 VO` (TPS51200) | 30.00 | 10 | **NO** | **D3** |
| `VCC3V3_SYS` | 31 | DRIVEN | `power_out U403.7 Vout` (TPS63070) | 148.20 | 2.2 | **NO** | **D2** |
| `VCC_1V8` | 26 | DRIVEN | `power_out U301.53 SW5` → L305 0.47 µH 4 A | 67.30 | 0.1 | yes | OK |
| `VDD_LOGIC` | 14 | DRIVEN | `power_out U301.12 SW1` → L301 | 76.20 | 0.1 | yes | OK |
| `VCCA_1V8` | 13 | DRIVEN | `power_out U301.3 LDO7` → R104 0 R | 2.10 | 0.1 | yes | OK |
| `VDD_CPU` | 13 | DRIVEN | `power_out U301.9 SW2` → L302 | 76.20 | 0.1 | yes | OK — 76 µF ≫ 20 µF req. |
| `VDD_GPU` | 13 | DRIVEN | `power_out U301.65 SW4` → L304 | 54.10 | 0.1 | yes | OK |
| `VDDA_0V9` | 11 | DRIVEN | `power_out U301.21 LDO2` → R103 0 R | 2.10 | 0.1 | yes | OK |
| `VSYS` | 10 | DRIVEN | `power_out U402.15 SYS` (BQ25895) | 41.00 | 1 | **NO** | **D3** |
| `DDR_VREF` | 9 | DRIVEN | `U1.1C9 DDR_VREFOUT` (SoC reference) | 0.20 | 0.001 | yes | OK |
| `VBAT` | 8 | DRIVEN | `power_out U402.13 BAT` | 30.00 | 10 | **NO** | **D3** |
| `VDD_NPU` | 8 | DRIVEN | `U301.65 SW4` → L304 → R308 0 R | 10.10 | 0.1 | yes | OK |
| `WIFI_VBAT` | 7 | DRIVEN | `J1001.22` → R1001 0 R → FB701 | 44.20 | 0.1 | yes | OK |
| `CHG_PMID` | 7 | DRIVEN | `power_out U402.23 PMID` | 40.00 | 10 | **NO** | **D4** — exactly 40 µF floor |
| `VBUS_HOST` | 7 | DRIVEN | `power_out U406.9 D1` (TPS2561) | 11.00 | 1 | **NO** | minor — 1 µF + 10 µF |
| `VBUS_C` | 6 | DRIVEN | connector `J401.A4B9 VBUS` | 1.00 | 1 | **NO** | minor |
| `VCC3V3_PMU` | 6 | DRIVEN | `power_out U301.31 LDO6` | 2.10 | 0.1 | yes | OK |
| `VTT_REF` | 5 | DRIVEN | `power_out U203.6 REFOUT` | 0.10 | 0.1 | yes | OK |
| `HALOW_VBAT` | 4 | DRIVEN | `J1001.22` → R1001 0 R → FB601 | 10.10 | 0.1 | yes | OK |
| `VCCIO6` | 4 | DRIVEN | `J1001.22` → R1001 0 R → FB601 4 A | 0.10 | 0.1 | yes | OK (0 Ω fixed it) |
| `USB_VBUSDET` | 3 | *sink-only* | none — divider `R801` 100 k / `R802` 150 k | — | — | — | **not a rail** (§6) |
| `MIPI_DSI_AVDD_0V9` | 3 | DRIVEN | `U301.21 LDO2` → R103 0 R | 1.00 | 1 | **NO** | minor |
| `MIPI_DSI_AVDD_1V8` | 3 | DRIVEN | `U301.3 LDO7` → R104 0 R | 1.00 | 1 | **NO** | minor |
| `VCCA_0V9_USB` | 3 | DRIVEN | `U301.21 LDO2` → R101 0 R | 1.00 | 1 | **NO** | minor |
| `VCCIO1` | 3 | DRIVEN | `J1001.22` → R1001 0 R → FB601 4 A | 0.10 | 0.1 | yes | OK |
| `VCCIO2` | 3 | DRIVEN | `J1001.22` → R1001 0 R → FB601 4 A | 0.10 | 0.1 | yes | OK |
| `VCCIO3` | 3 | DRIVEN | `U301.53 SW5` → L305 → R108 0 R (1.8 V) | 0.10 | 0.1 | yes | OK |
| `VCCIO4` | 3 | DRIVEN | `U301.53 SW5` → L305 → R109 0 R (1.8 V) | 0.10 | 0.1 | yes | OK |
| `VCCIO5` | 3 | DRIVEN | `J1001.22` → R1001 0 R → FB601 4 A | 0.10 | 0.1 | yes | OK |
| `SW1_VDD_LOGIC` | 2 | DRIVEN | `power_out U301.12 SW1` | — | — | — | switch node, not a rail |
| `SW2_VDD_CPU` | 2 | DRIVEN | `power_out U301.9 SW2` | — | — | — | switch node |
| `SW3_VCC_DDR` | 2 | DRIVEN | `power_out U301.25 SW3` | — | — | — | switch node |
| `SW4_VDD_GPU` | 2 | DRIVEN | `power_out U301.65 SW4` | — | — | — | switch node |
| `SW5_VCC_1V8` | 2 | DRIVEN | `power_out U301.53 SW5` | — | — | — | switch node |
| `CC_VBUS_DET` | 2 | *sink-only* | none — `R422` 900 k tap | — | — | — | **not a rail** (§6) |
| `EMMC_VDDI` | 2 | DRIVEN | `power_out U501.C2 VDDI` (eMMC internal LDO) | 1.00 | 1 | **NO** | OK — LDO output |
| `VCC1V8_DVP` | 2 | DRIVEN | `power_out U301.6 LDO9` | 1.00 | 1 | **NO** | **D5** — no load |
| `VCC2V8_DVP` | 2 | DRIVEN | `power_out U301.23 LDO1` | 1.00 | 1 | **NO** | **D5** — no load |
| `VCC3V3_SD` | 2 | DRIVEN | `power_out U301.58 SWOUT2` | 10.00 | 10 | **NO** | **D5** — no load |
| `VCCA1V8_PMU` | 2 | DRIVEN | `power_out U301.5 LDO8` | 1.00 | 1 | **NO** | **D5** — no load |
| `VCCIO_ACODEC` | 2 | DRIVEN | `power_out U301.28 LDO4` | 1.00 | 1 | **NO** | **D5** — no load |
| `VCCIO_SD` | 2 | DRIVEN | `power_out U301.29 LDO5` | 1.00 | 1 | **NO** | **D5** — no load |
| `VDDA0V9_PMU` | 2 | DRIVEN | `power_out U301.20 LDO3` | 1.00 | 1 | **NO** | **D5** — no load |
| `VTT_PGOOD` | 2 | *sink-only* | none — `R208` 100 k pull-up to `VCC_3V3` | — | — | — | **not a rail** (§6) |

**46 nets listed: 43 DRIVEN · 3 sink-only · 0 DANGLING.**
Composition: **39 real power rails** (all 39 DRIVEN) + **5 RK809 switch nodes**
(`SW1..SW5` — they drive an inductor, they are not rails) + **3 non-rail nets**
(`USB_VBUSDET`, `CC_VBUS_DET`, `VTT_PGOOD` — two divider taps and one pull-up).

**Power rails that are SINK-ONLY or DANGLING: 0.**

---

## 3. DEFECTS FOUND

### D1 — 25 CROSS-SHEET NET NAMES SPLIT INTO DISJOINT NETS (board-killing)

`Part.label()` (`generators/ic_sheet.py:77`) draws a **local** `(label …)` for anything
`nets.net_kind()` calls a `"signal"`; only `global_nets` members and rails get a
`(global_label …)`:

```python
k = kind or nets.net_kind(net)
if   k == "gnd":                              S.pwr("power:GND", …)
elif k == "rail" or net in self.global_nets:  S.global_label(…)
else:                                         S.label(…)          # <- sheet-scoped
```

A KiCad **local label is per-sheet**, so the same spelling on two sheets is two different
nets. `generators/soc_pins.py:112` does the same unconditionally for every non-rail SoC ball.

Measured on `auditK.net` — **25 split names**, including all six original ones:

```
PMIC_SCL      n=1{U1.AG23}                || n=2{R304.1,U301.1}     || n=3{R411.1,U402.5,U404.7}
PMIC_SDA      n=1{U1.AE23}                || n=2{R305.1,U301.2}     || n=3{R412.1,U402.6,U404.8}
PMIC_PWRON    n=2{SW401.1,SW401.4}        || n=2{R303.1,U301.52}
SYS_RESET_N   n=1{R113.2}                 || n=1{U301.67}
PMIC_CLK32K   n=1{R112.2}                 || n=1{U301.68}           || n=1{R604.1}
BAT_PACK      n=1{U301.62}                || n=2{J402.1,R419.1}
BT_UART_TX/CTS/RTS/RX          SoC U1.Y2x   vs  Wi-Fi U601.4x
HALOW_MISO/MOSI/SCK/CSN/IRQ/BUSY/WAKE/RESET_N   SoC U1.AE/AF/AG  vs  U701
CAM_SCL/SDA, DSI_SCL/SDA/TE/RESET_N, USB_DP/DN, RECOVERY_N, UART0_TX/RX_M0, HOST_PWR_FLT
```

Consequences `[VERIFIED: auditK.net]`, `[INFERRED]` where marked:

1. **The RK809 is not on the I²C bus.** `PMIC_SCL`/`PMIC_SDA` reach the SoC (`U1.AG23`/`AE23`),
   the pull-ups, the charger, the fuel gauge and the PD controller — but **never the PMIC's own
   pins 1 and 2**. The PMIC cannot be programmed: no rail sequencing, no voltage setting, no
   charger policy. `[INFERRED]` the board cannot boot.
2. **The power button does nothing** — `SW401` never reaches `U301.52`.
3. **RESETB never reaches the SoC** `nPOR` (`R113` 0 Ω → `U1.1P12`).
4. **The 32 kHz output reaches neither** `CLK_32K_IN` (`U1.AF21`) **nor** `WIFI_LPO` (`U601.24`)
   — it splits into *three*.
5. **The battery current-sense input is disconnected from its 10 mΩ shunt** `R419`.
6. **The whole HaLow SPI bus and the BT UART are open** — SoC to module, every line.

**Why no existing check caught it** `[VERIFIED: generators/verify_project.py:158]`:

```python
singles = {n: v for n, v in nets.items() if len(v) == 1}
```

It tests only `len == 1`. Every fragment above is 1–3 nodes, so **every one passes**. Each
sheet was also verified by exporting *that sheet alone*, where it is its own root and local
labels merge with themselves. Only the assembled root export shows the split —
`generators/fix_cross_sheet_labels.py`'s docstring documents exactly this blindness.

### D2 — `VCC3V3_SYS`: 148 µF of bulk, **no 100 nF anywhere**

12 capacitors, none high-frequency: `C415`/`C416`/`C417` = 22 µF 10 V,
`C301`/`C304`/`C307`/`C310`/`C313`/`C332`/`C333`/`C418` = 10 µF, `C327` = 2.2 µF.
This is the RK809's 3.3 V input *and* the TPS63070's output — the noisiest node on the
board. It violates both rules at once (bulk > 50 µF needs a 100 nF partner; every rail needs
one 100 nF). A 100 nF exists nearby as `C419`, but on `BB_VAUX` (TPS63070 pin 3), not here.
`[VERIFIED: auditK.net]`

### D3 — `VTT`, `VSYS`, `VBAT`: bulk but no 100 nF

- `VTT` 33 nodes, 30.00 µF = `C205`/`C206`/`C207` = 10 µF each. This is the DDR3L
  termination rail — the fastest current steps on the board, and TI's own characterisation
  uses `C_OUT = 3 × 10 µF` **plus** the MLCC network. No low-ESL cap present.
- `VSYS` 41.00 µF = `C401` 1 µF 25 V + `C402`/`C403`/`C413`/`C414` 10 µF — no 100 nF.
- `VBAT` 30.00 µF = `C406`/`C407`/`C408` 10 µF — no 100 nF.

### D4 — `CHG_PMID` sits exactly on the 40 µF floor

7 nodes, `C409`–`C412` = 10 µF 10 V = **40.00 µF**; the rest are `U402.23` and
`U406.2`/`U406.3`. The brief's requirement is 40 µF minimum for the host-VBUS boost and
60 µF for 3.1 A. Present: exactly 40 µF — **zero margin at the minimum, 20 µF short of the
3.1 A figure**, and no 100 nF. The TPS2561 now genuinely draws from this node (D6), so the
margin question is live. `[VERIFIED: auditK.net]`

### D5 — Seven RK809 outputs drive nothing but their own capacitor

Each is `[cap, PMIC pin]`, exactly two nodes — *the same shape* as the historical
`VCCIO1..VCCIO6` bug, but here the source is real and the **load** is missing:

```
VCC2V8_DVP    n=2 {C316.1, U301.23}   LDO1        VCCIO_SD      n=2 {C320.1, U301.29}   LDO5
VCC1V8_DVP    n=2 {C324.1, U301.6}    LDO9        VCCA1V8_PMU   n=2 {C323.1, U301.5}    LDO8
VDDA0V9_PMU   n=2 {C318.1, U301.20}   LDO3        VCC3V3_SD     n=2 {C326.1, U301.58}   SWOUT2
VCCIO_ACODEC  n=2 {C319.1, U301.28}   LDO4
```

**These are not defects.** Every SoC ball that *would* consume them is absent from this
design: no camera connector (LDO1/LDO9 DVP rails), the codec is deliberately unused
(`CODEC_NC`, 21 pins), no SD socket is fitted, and the PMU analog rails are unused. An
unloaded LDO idles harmlessly and each already has its 1 µF bypass. **Recommendation only:**
mark the unused channels `nc` in the PMIC register map or note them in the BOM/RFC.
Nothing to wire. `[INFERRED: an unloaded LDO idles; no minimum-load requirement found]`

### D6 — TPS2561 reference-designator mismatch: BOM says `U1202`, schematic says `U406`

`generators/make_bom.py:49` carries
`"U1202": ("C140303", "TPS2561DRCR", "VSON-10 dual switch", 1.1000)` with the comment
*"Host VBUS had no source at all: BQ25895 CHG_PMID reached only capacitors and its OTG pin
was unconnected. TPS2561 makes 5 V host power real."*

**The circuit now exists** — added to `04_power.kicad_sch` at 00:57 by another agent, as
**`U406`**, not `U1202`:

```
U406.2 / U406.3 -> CHG_PMID   n=7 {C409.1, C410.1, C411.1, C412.1, U402.23, U406.2, U406.3}
U406.4  -> CHG_OTG_EN         n=3 {R425.1 100k, U402.8 OTG, U406.4}
U406.7  -> HOST_ILIM          n=2 {R423.1 25.5k 1%, U406.7}
U406.9  -> VBUS_HOST          n=7 {C426.1 1uF, C427.1 10uF, J401.A4B9, J401.B4A9, R421.1 0R, R422.1 900k, U406.9}
U406.10 -> HOST_PWR_FLT       n=2 {R424.1 100k, U406.10}
U406.1/5/11 -> GND
```

So the OTG boost path is real and the BQ25895's OTG pin is now driven. **The defect is the
ref-des mismatch:** `U1202` is in **no** sheet and **not** in the netlist, so the BOM line and
the schematic disagree about the same physical part. A BOM row whose ref does not exist in
the netlist is silently dropped at assembly — the part will not be placed even though the
circuit is drawn. `[VERIFIED: auditK.net; grep over all 14 .kicad_sch]`

### D7 — `VCC_RTC` — **PASS** (recorded because it was an explicit requirement)

RK809 pin 45 is on `VCC3V3_SYS` (`U301.45` is a node of the 31-node net). That rail is the
TPS63070's output (`power_out U403.7 Vout`) → DRIVEN. `C327` = **2.2 µF** is on the same
net, satisfying the local requirement, and 3.3 V is the highest voltage in the RK809
(VCC1..VCC9 all sit there). `[VERIFIED: auditK.net]`

---

## 4. THE ONE EDIT I MADE

**File:** `generators/sheet_03_pmic.py`, inserted immediately after the `U301` `Part` is
constructed (now line 151), at the top of `build()`. A table entry on the sheet's own `Part`
— the edit class the task allows. It does not touch `sheet_04_power.py`,
`sheet_08_usb.py` or `sheet_12_gpio.py`.

```python
pmic = Part(S, PMIC, "U301", "RK809-5", 430.0, 200.0, footprint=PMIC_FP,
            description="RK809-5 PMIC: 5 buck / 9 LDO / 2 switch + codec")
+# These six signals leave this sheet, so they must be labelled GLOBAL.
+# `Part.label()` draws a LOCAL label for anything `net_kind()` calls a
+# "signal", and a local label is sheet-scoped: the netlist came out with two
+# disjoint nets per name. Measured before this line existed:
#   PMIC_SCL     {U301.1, R304.1}  ||  {U1.AG23, R411.1, U401.7, U402.5, U404.7}
#   PMIC_SDA     {U301.2, R305.1}  ||  {U1.AE23, R412.1, U401.6, U402.6, U404.8}
#   PMIC_PWRON   {U301.52, R303.1} ||  {SW401.1, SW401.4}
#   SYS_RESET_N  {U301.67}         ||  {R113.2}
#   PMIC_CLK32K  {U301.68}         ||  {R112.2, R604.1}
#   BAT_PACK     {U301.62}         ||  {J402.1, R419.1}
+# Consequences: the PMIC was off the I2C bus entirely (unconfigurable), the
+# power button reached nothing, RESETB never drove the SoC nPOR, the 32 kHz
+# output reached neither SoC nor Wi-Fi, and the battery current-sense input
+# was disconnected from its shunt. Every other sheet declares its
+# cross-sheet signals this way.
+pmic.global_nets.update({"PMIC_SCL", "PMIC_SDA", "PMIC_PWRON",
+                         "SYS_RESET_N", "PMIC_CLK32K", "BAT_PACK"})
```

### Before / after, measured by controlled A/B on the same base tree

Two scratch copies of the *current* tree (`generators`, `kicad`, `research`); `B` had exactly
these 21 lines deleted (verified by `ast.parse`), both re-ran `sheet_03_pmic.py`, both
exported with `kicad-cli`:

| Net | **B — without my edit** | **A — with my edit** |
|---|---|---|
| `PMIC_CLK32K` | `n=1{R112.2}` ‖ `n=1{U301.68}` ‖ `n=1{R604.1}` — **3 nets** | **`n=2{R604.1, U301.68}`** ‖ `n=1{R112.2}` — 2 nets ✅ |
| `BAT_PACK` | `n=1{U301.62}` ‖ `n=2{J402.1,R419.1}` | **`n=3{J402.1, R419.1, U301.62}`** ✅ |
| `PMIC_PWRON` | `n=2{R303.1,U301.52}` ‖ `n=2{SW401.1,SW401.4}` | unchanged (other half on sheet 04) ❌ |
| `PMIC_SCL` | `n=1` ‖ `n=2` ‖ `n=3` — 3 nets | still 3 nets ❌ |
| `PMIC_SDA` | `n=1` ‖ `n=2` ‖ `n=3` | still 3 nets ❌ |
| `SYS_RESET_N` | `n=1{R113.2}` ‖ `n=1{U301.67}` | unchanged ❌ |
| **split-name total** | **26** | **25** (nets 336 → 334) |

**Honest verdict: the edit removes one split name (`BAT_PACK` fully, `PMIC_CLK32K` from
three nets to two) out of 25.** It is strictly an improvement and never a regression, but it
is **not** sufficient. The remaining splits are drawn by `soc_pins.wire_soc_unit()` and
`sheet_04_power.py`, both outside my allowed file set.

**Note on an earlier claim.** Before the 00:57 concurrent rewrite of `04_power.py`, the same
edit appeared to fully merge `PMIC_PWRON` (`n=4 {R303.1,SW401.1,SW401.4,U301.52}` at 00:40).
That was because `04_power`'s labels were global *at that moment*. Its `global_nets` list was
edited by another agent (`swp.global_nets.update({...})` was added at `sheet_04_power.py:283`
while a local-label path was introduced), which re-split `PMIC_PWRON`. `[VERIFIED: A/B above]`
This is the hazard of auditing a live tree, and it is why the A/B was re-run rather than
trusting the earlier number.

### The complete fix already exists in the repository — verified

`generators/fix_cross_sheet_labels.py` is a project-wide normaliser written for exactly this
bug. Run on the A tree (which includes my edit):

```
$ python -X utf8 generators/fix_cross_sheet_labels.py
  PMIC_SCL -> 01,03,04   PMIC_SDA -> 01,03,04   PMIC_PWRON -> 03,04
  SYS_RESET_N -> 01      PMIC_CLK32K -> 01      ... 25 SoC signals
  rewrote 01_soc.kicad_sch: 25 label(s)
  rewrote 03_pmic.kicad_sch: 3 label(s)
  rewrote 04_power.kicad_sch: 13 label(s)

WITH MY EDIT + fix_cross_sheet_labels: nets=307 nodes=1553 SPLITS=0

  PMIC_SCL     n=6   R304.1, R411.1, U1.AG23, U301.1, U402.5, U404.7
  PMIC_SDA     n=6   R305.1, R412.1, U1.AE23, U301.2, U402.6, U404.8
  PMIC_PWRON   n=4   R303.1, SW401.1, SW401.4, U301.52
  SYS_RESET_N  n=2   R113.2, U301.67
  PMIC_CLK32K  n=3   R112.2, R604.1, U301.68
  BAT_PACK     n=3   J402.1, R419.1, U301.62
  USB_DP       n=5   J401.A6, J401.B6, U405.8, U801.1, U801.6
  USB_DN       n=5   J401.A7, J401.B7, U405.7, U801.3, U801.4
```

**`SPLITS = 0`.** That is the full repair. I did **not** apply it to the live tree because it
rewrites `04_power.kicad_sch`, which another agent has open — the task forbids touching it,
and a concurrent overwrite would lose their work. **Recommendation for the integrating agent:**
run `python -X utf8 generators/fix_cross_sheet_labels.py` **last** in the build, after every
sheet generator, and before the netlist export. It is idempotent (a second run finds nothing).

---

## 5. PMIC channel cross-check — every output lands on a named rail

From `generators/sheet_03_pmic.py` `BUCKS`/`LDOS`/`SWITCHES`, each confirmed in the netlist
with a source, a capacitor and (where applicable) an SoC load. `[VERIFIED]`

| Channel | Rail | L / Cout refs | Cout | Reaches SoC? | Decoupling |
|---|---|---|---|---|---|
| BUCK1 | `VDD_LOGIC` | L301 / C302, C303 | 33 µF | **yes** (7 balls) | 76.2 µF ✅ |
| BUCK2 | `VDD_CPU` | L302 / C305, C306 | 33 µF | **yes** (6 balls) | 76.2 µF ✅ |
| BUCK3 | `VCC_DDR` | L303 / C308, C309 | 22 µF | **yes** (10 balls) | 54.2 µF ✅ |
| BUCK4 | `VDD_GPU` | L304 / C311, C312 | 22 µF | **yes** (6 balls) | 54.1 µF ✅ |
| BUCK5 | `VCC_1V8` | L305 / C314, C315 | 33 µF | via VCCIO3/4, VCCA_1V8 | 67.3 µF ✅ |
| LDO1 | `VCC2V8_DVP` | C316 | 1 µF | no (unused DVP) | 1 µF, no 100 nF |
| LDO2 | `VDDA_0V9` | C317 | 1 µF | **yes** (4 balls) | 2.1 µF ✅ |
| LDO3 | `VDDA0V9_PMU` | C318 | 1 µF | no | 1 µF, no 100 nF |
| LDO4 | `VCCIO_ACODEC` | C319 | 1 µF | no (codec NC) | 1 µF, no 100 nF |
| LDO5 | `VCCIO_SD` | C320 | 1 µF | no (no SD socket) | 1 µF, no 100 nF |
| LDO6 | `VCC3V3_PMU` | C321 | 1 µF | **yes** (2 balls) | 2.1 µF ✅ |
| LDO7 | `VCCA_1V8` | C322 | 1 µF | **yes** (7 balls) | 2.1 µF ✅ |
| LDO8 | `VCCA1V8_PMU` | C323 | 1 µF | no | 1 µF, no 100 nF |
| LDO9 | `VCC1V8_DVP` | C324 | 1 µF | no | 1 µF, no 100 nF |
| SWOUT1 | `VCC_3V3` | C325 | 10 µF | **yes** (1 ball) | 32.6 µF ✅ |
| SWOUT2 | `VCC3V3_SD` | C326 | 10 µF | no | 10 µF, no 100 nF |

**All 16 PMIC outputs land on a named rail with decoupling — zero orphan PMIC outputs.**
`cout_val = "33uF" if ch in "125" else "22uF"`, `Cin = 10 µF`.

### SoC supply-ball coverage — **62/62**

`research/rk3562/pin_names.json` has 478 ball names; **62** pass `nets._is_power_name()`, and
**all 62** map through `nets.rail_for()` — **`NO RAIL: 0`**. Each sits on a DRIVEN net:

```
MIPI_CSI_0V9      n=3  1L6 1L8        VCC_3V3        n=63  1M14
MIPI_CSI_1V8      n=3  1M7 1M8        VCC_DDR        n=56  1E3..1E10, 1D6, 1D11, …
MIPI_DSI_AVDD_0V9 n=3  1M9            VDDA_0V9       n=11  1M10 1M11 1M13 1K14
MIPI_DSI_AVDD_1V8 n=3  1N9            VDD_CPU        n=13  1J6 1J7 1H6 1H7 1H8 1G8
VCC3V3_PMU        n=6  1L11 1L12      VDD_GPU        n=13  1G11 1G12 1F11 1F12 1F13 1E12
VCCA_0V9_USB      n=3  1L14           VDD_LOGIC      n=14  1K10 1J10 1J11 1J12 1H10 1H11 1G10
VCCA_1V8         n=13  1M15 1L13 1K2  VDD_NPU        n=8   1H3 1H4 1G3 1G4 1G5
VCCIO1 n=3 1L3 · VCCIO2 n=3 1F14 · VCCIO3 n=3 1G15 · VCCIO4 n=3 1H14
VCCIO5 n=3 1K3 · VCCIO6 n=4 1M4 1L5
```

**Zero supply balls on an undriven or missing rail.** `[VERIFIED: auditK.net + nets.py]`

---

## 6. Why the three sink-only nets are not rail defects

- `USB_VBUSDET` (3 nodes): `R801.2` 100 k 1 % / `R802.1` 150 k 1 % divider → `U1.1P14`
  (SoC ADC input). Source is `VBUS_C` through `R801`.
- `CC_VBUS_DET` (2 nodes): `R422.2` 900 k 1 % → `U401.4` (TUSB320 CC detector).
- `VTT_PGOOD` (2 nodes): `U203.9` (TPS51200 **open-drain** PGOOD) + `R208.1` 100 k to
  `VCC_3V3`. The pull-up *is* the source.

None is a supply rail; an open-drain/pull-up or a divider tap is *correctly* sink-only from
the netlist's point of view. `[VERIFIED: auditK.net]`

---

## 7. Datasheet contradictions

Every value below was read from the files on disk, not from sheet comments.

### C1 — RK809 BUCK3 divider: **68.1 k / 100 k vs 120 K / 82 K** — WORST

- **Sheet:** `generators/sheet_03_pmic.py:169-170` →
  `divider(S,"R301","R302","VCC_DDR","FB3_DIV","GND","68.1k 1%","100k 1%",44.0,200.0)`.
  Topology confirmed in the netlist: `R301.1→VCC_DDR`, `R301.2→FB3_DIV`,
  `R302.1→FB3_DIV`, `R302.2→GND`.
- **Datasheet:** `research/power/Rockchip_RK809-5_LCSC_C2939628.txt` **lines 784-785**, the
  RK809-5 typical-application diagram (Fig. 1-2): BUCK3 divider is **`120K` over `82K`**.
- **Arithmetic** with `VFB3 = 0.8 V` (line 558), `VOUT = 0.8 × (1 + R_top/R_bot)`:
  - sheet 68.1 k / 100 k → `0.8 × 1.681 = **1.345 V**`
  - datasheet 120 k / 82 k → `0.8 × 2.4634 = **1.971 V**`

  Both are self-consistent with a 0.8 V reference, so this is **not** a transcription slip.
  1.97 V is inside BUCK3's `0.5 V~2.4 V` range (line 387) but **above DDR3L's 1.575 V
  absolute maximum** — following the vendor diagram would **permanently destroy the DRAM**.

  **Which is right is genuinely ambiguous.** Candidates: (a) the diagram is drawn for a
  different RK809-5 sub-variant (Tables 4-1..4-10); (b) `FB3`'s external-divider reference is
  not the 0.8 V used by FB1/2/4/5; (c) the diagram's 120 K is a placeholder.
  **Verdict `[INFERRED]`: the sheet's 1.35 V is the intended DDR3L voltage and is correct;
  the vendor values must not be copied. Do not change the sheet — measure BUCK3 on hardware.**
  `reports/validation-against-vendor-refs.md:214` already noted the difference but only as
  "DIFFERS", missing the 1.97 V consequence.

### C2 — `CHG_PMID` at the exact 40 µF floor (see D4)

Requirement **40 µF min / 60 µF for 3.1 A**; present **40.00 µF**. Zero margin, 20 µF short
for 3.1 A, no 100 nF. `[VERIFIED: auditK.net]`

### C3 — BQ25895 `ILIM`: `R404 = 260 R` **matches TI's own worked example**

- Formula `IINMAX = KILIM/RILIM`, `KILIM = 320/355/390 A·Ω` (lines 367-374, 1070-1071).
- Sheet `R404 = 260R 1%`.
- Datasheet line 2771: *"if the register setting is 111111 for 3.25 A, and ILIM has a
  **260-Ω resistor** (KILIM = 390 max.) to ground for **1.5 A**…"*
- `390/260 = 1.50 A` (typ `355/260 = 1.37`, min `320/260 = 1.23`). **No contradiction.**

### C4 — BQ25895 `ICHG` / `ITERM`: 64 mA step confirmed

`ICHG` LSB **64 mA**, range 0–5056 mA, default 2048 mA (lines 3560-3616); `ITERM` range
**64–1024 mA**, step **64 mA** (lines 931-945). The brief's `ICHG = code × 64 mA` and
"termination minimum 64 mA" are both **confirmed**; `VREG = 3.840 + code × 16 mV` is the
BATREG register and no sheet value depends on it. **No contradiction.**

### C5 — TPS2561 `R_ILIM`: `R423 = 25.5 kΩ` is the vendor's own worked value

`research/io/datasheets/C140303.pdf`: p3 item 7 *"recommended 20 kΩ ≤ RILIM ≤ 187 kΩ"*;
p5 `RILIM = 20 kΩ → 2590/2800/3005 mA`, `61.9 kΩ → 800/900/1005 mA`,
`100 kΩ → 470/560/645 mA`; p15 *"Select the closest 1% resistor less than the calculated
value: **RILIM = 25.5 kΩ**"*. With `I_OS = 52850..63400 / R_ILIM(kΩ)` mA →
`2.07–2.49 A`. **No contradiction** — the sheet uses the datasheet's exact example.
Note the task's `R_ILIM` requirement is now checkable *because* `U406` exists (D6).

### C6 — TPS63070 `C_out` vs `L`: **no contradiction**

- Datasheet p4: the capacitance range applies *"for the nominal inductance of 1.5 µH"*, and
  points to *"the detailed design procedure … about the ratio of inductance and minimum
  output capacitance"*. p16 vendor BOM: `L = XFL4020-152ME 1.5 µH`, `CIN 2 × 10 µF/25 V`,
  `COUT 3 × 22 µF/16 V` = **66 µF**.
- Sheet: `L402 = 1.5uH 4A` — **matches the vendor BOM exactly**. `C415`/`C416`/`C417` =
  3 × 22 µF **plus** `C418` 10 µF = **76 µF > 66 µF**. ✅
- The literal `C_out ≥ 10 × L` inequality did **not** appear in the extracted text; the BOM
  comparison is the defensible check, and it passes with ~5× margin.

### C7 — TPS63070 `VAUX`: **correct**

p3: *"VAUX … Connection for Capacitor of internal voltage regulator. This pin must not be
loaded externally"*; p4: *"Capacitance connected to VAUX pin **100 nF**"*. Sheet: `C419 =
100nF` on `BB_VAUX`, a 2-node net `{C419.1, U403.3}` with nothing else. Exactly right, and
correctly *not* shared with `VCC3V3_SYS`. `[VERIFIED]`

### C8 — RK809 buck inductors / output caps: **match exactly**

Datasheet Fig. 1-2 (lines 706-710, 771-780, 901-905): BUCK1/2/5 `0.47uH/4A` + `33uF`;
BUCK3/4 `0.47uH/3A` + `22uF`. Sheet `BUCKS` is exactly that. **No contradiction.** `[VERIFIED]`

---

## 8. Defect index and provenance

| # | Defect | Severity | Status |
|---|---|---|---|
| D1 | **25 net names split into disjoint nets**: PMIC off I²C, PWRON dead, RESETB dead, 32 kHz dead, battery sense open, HaLow SPI + BT UART open | **Board cannot boot** | **partially fixed** — my edit removes 1 of 25; full fix = run `fix_cross_sheet_labels.py` last |
| D2 | `VCC3V3_SYS` 148 µF bulk, **0 nF** high-frequency | High | open |
| D3 | `VTT` / `VSYS` / `VBAT` bulk only, no 100 nF | Medium | open |
| D4 | `CHG_PMID` exactly 40.00 µF, zero margin, no 100 nF | Medium | open |
| D5 | 7 RK809 outputs drive only their own cap | **Not a defect** | unused channels; recommend marking `nc` |
| D6 | TPS2561 BOM ref `U1202` vs schematic ref `U406` — BOM row will be dropped at assembly | High | open — `make_bom.py` (not my file) |
| D7 | `VCC_RTC` 2.2 µF, highest rail, sourced | — | **PASS** |
| C1 | RK809 BUCK3 divider 68.1 k/100 k vs vendor 120 K/82 K → **1.35 V vs 1.97 V** | **DRAM-destroying if vendor values used** | open — sheet is correct for DDR3L; measure on hardware |

| Claim | Tag | Basis |
|---|---|---|
| 334 nets / 1551 nodes / 295 components | `[VERIFIED]` | `auditK.net`, 2026-11-28 01:18, `kicad-cli 9.0.7` |
| 46 nets listed, 43 DRIVEN, 0 real-rail SINK-ONLY, 0 DANGLING | `[VERIFIED]` | electrical-type resolver v4 over `auditK.net` |
| 62/62 SoC supply balls on driven rails | `[VERIFIED]` | `auditK.net` + `research/rk3562/pin_names.json` + `generators/nets.py` |
| D1 25 split names | `[VERIFIED]` | `auditK.net`, enumerated leaf-by-leaf |
| My edit's exact effect (26 → 25 split names) | `[VERIFIED]` | controlled A/B on two copies of the same tree, both re-exported |
| Full repair reaches `SPLITS = 0` | `[VERIFIED]` | A tree + `fix_cross_sheet_labels.py` + `ab_fixed.net` (307 nets) |
| Capacitance totals | `[VERIFIED]` | `C*` values per net; `"DNP"` correctly unparsed |
| RK809 / BQ25895 / TPS2561 / TPS63070 datasheet values | `[VERIFIED]` | cited by line / page in each file on disk |
| D1 "board cannot boot" | **`[INFERRED]`** | An unprogrammable RK809 cannot sequence rails; no direct bench test |
| D5 "harmless" | **`[INFERRED]`** | Unloaded LDO idles; no minimum-load spec found in the datasheet |
| C1 which divider is correct | **`[INFERRED]`** | Both self-consistent with VFB=0.8 V; needs bench measurement |

**Nothing here was taken from a sheet comment.** §7 exists precisely because the comment
*"68.1k over 100k gives 1.35V"* is arithmetically true while the datasheet's own diagram shows
values that would produce 1.97 V. The comment was right; the comparison was still worth making.

---

## 9. Test-suite run after the edit — **RED, and pre-existing**

Run at 01:57 IST after the edit was in the tree, with the KiCad-bundled interpreter
(`C:\Program Files\KiCad\9.0\bin\python.exe -X utf8 generators\<test>`). There is no pytest
or CI config in this repo; each `test_*.py` / `check_*.py` is a standalone script whose exit
code is the verdict.

```
PASS 13 / 14
FAIL: test_bom_parts.py
```

Passing: `check_landpattern.py`, `check_part_integrity.py`, `check_symbol_grid.py`,
`test_hier.py`, `test_label_attach.py`, `test_label_matrix.py`,
`test_local_across_sheets.py`, `test_multiunit.py`, `test_rk3562_symbol.py`,
`test_sch_emitter.py`, `test_sheet12.py`, `test_xform.py`, `check_board.py`.

`check_board.py` **needs its board path as `argv[1]`** — invoked with no argument it dies
`IndexError: list index out of range`. With the argument it passes:
`board 42.0 x 42.0 mm, 294 footprints, 276 nets · pads outside the outline: 0`.

### The one failure is not mine, and it is D6 seen from the other side

```
FAIL: C1201 C1202 C423 C426 C427 J1201 J1301 R1201–R1205 R421–R426 SW1301 U1201 U406
      are on a sheet but not in the BOM  (22 refs)
FAIL: R401 R402 R403 R803 TP101 TP102 TP801–TP804 are in the BOM but on no sheet  (10 refs)
FAIL: U1202 (TPS2561 host VBUS switch) is not on the BOM at all
```

**Baseline check — the same failure exists at HEAD.** I stashed my `sheet_03_pmic.py` change
(`git stash push --include-untracked -- generators/sheet_03_pmic.py`), re-ran the test, got
the identical `FAIL: U1201 … FAIL: U1202 …` pair, and popped the stash. The BOM/ref diff is
**22 on-sheet-not-in-BOM / 10 in-BOM-not-on-sheet both at HEAD and with my edit** — unchanged
by anything I did. Cause: `bom/bom-priced.csv` is dated **23:55** while sheets were rewritten
until **01:52**, so the priced BOM is simply stale. `U406` missing and `U1202` phantom are
exactly D6. `[VERIFIED]`

### The assembled-project gate is also red — before *and* after, by a shrinking margin

`generators/verify_project.py` — the project's own gate, the one that matters:

| Tree | Exit | Problems |
|---|---|---|
| **B — without my edit** | 1 | **49** |
| **A — with my edit** | 1 | **46** |

Problems that disappear when my edit is present (5 lines, all D1):

```
- single-node net /03 PMIC …/BAT_PACK       [('U301','62')]
- single-node net /03 PMIC …/PMIC_CLK32K    [('U301','68')]
- single-node net PMIC_CLK32K               [('R604','1')]
- cross-sheet net PMIC_CLK32K has 1 node(s)
- single-node net /03 PMIC …/SYS_RESET_N    [('U301','67')]
```

Problems that appear (2 lines) are **the same defect renamed, not a new one**: with a global
label the net loses its `/03 PMIC …/` prefix, so `SYS_RESET_N [('U301','67')]` is counted
under the bare name instead. Same node, same count, same physical fault.

**Honest conclusion: my edit is a strict improvement (49 → 46, zero new defects) but it does
NOT turn the gate green, and nothing I am permitted to touch would.** The remaining 46 are
D1's other 24 split names (drawn by `soc_pins.py` and `sheet_04_power.py`) plus a tree other
agents were rewriting during the run.

**The green state is reachable and was demonstrated** on the scratch A tree: after
`generators/fix_cross_sheet_labels.py`, the gate drops to **2 problems** —
`USB_HOST_DN`/`USB_HOST_DP` single-node, both from `08_usb` being mid-rewrite at that moment
(its labels are the 24th split name). `SPLITS = 0` and 307 nets. The integrating agent should
run that script last, then re-run: `verify_project.py` + `test_bom_parts.py` after
`make_bom.py`. `[VERIFIED]`

**Live-tree caveat.** Other agents rewrote `01_soc` (00:33), `12_gpio` (00:37, 01:17),
`04_power` (00:57) and `08_usb` (01:00, 01:16) during this audit; I wrote only
`sheet_03_pmic.py` + `03_pmic.kicad_sch`. Net counts across five exports: 281 → 314 → 334 →
336 → 334. Every figure is pinned to `auditK.net`. Re-run §1 after the tree is final.