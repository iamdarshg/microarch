# Recovered audit receipts (pointers, not re-derivations)

Two audit subagents (`ddr-audit`, `emmc-audit`) were dispatched and both died
before writing anything: neither left a receipt, and a sweep of every `.md`
newer than two hours returned nothing. Their work is not lost, because both
questions were already answered inside `reports/validation-against-vendor-refs.md`
during the earlier vendor-reference pass. This file records where, so nobody
re-derives them a third time.

Nothing below is new measurement. It is a location index with the verdict each
location states, and the two open items it leaves.

## 1. DDR3L VREF / VTT

`reports/validation-against-vendor-refs.md` lines 239–272, section 2.2.

- **VREF — MATCH** (lines 239–242). `[VERIFIED: exported netlist]`
  `DDR_VREF` = {C201 100 nF, C202 1 nF, C203 100 nF, C204 1 nF, U1.1C9,
  U201.H1, U201.M8, U202.H1, U202.M8}. Ball 1C9 is `DDR_VREFOUT`: the SoC
  generates VREF and both DRAMs' `VREFCA`/`VREFDQ` take it, 100 nF + 1 nF each.
  Single-source VREF is vendor-sanctioned.
- **VTT — DIFFERS, and this is the open one** (lines 254–260, defect D-4 at line
  674). `[VERIFIED: TPS51200 datasheet p.1]` requires a minimum output
  capacitance of 20 µF (typically 3 × 10 µF MLCC) for DDR termination.
  `[VERIFIED: exported netlist]` `VTT` = {R210…R237 = 28 × 40.2 Ω 1 % **DNP**,
  U203.3 VO, U203.5 VOSNS} — 30 nodes, zero capacitors, and every terminating
  resistor marked DNP. So as built nothing is terminated.
- **TPS51200 REFIN/REFOUT — DIFFERS** (lines 261–272). REFIN and REFOUT sit on
  one net with no 0.1 µF. Marked `[UNCONFIRMED]` as to whether that alone is
  fatal; the missing 20 µF is unambiguous. (Upstream commit `1d8b945` "Separate
  TPS51200 REFIN and buffered REFOUT" addresses this; it is one of the six
  commits my branch is behind.)
- **Also verified in the same section:** rank topology (one 32-bit rank, two
  x16 devices), three 240 Ω ZQ resistors (R203/R204/R205), `DDR3_CS1N` 10 kΩ
  pull-*up* to `VCC_DDR`, `DDR3_ODT1` 10 kΩ pull-*down* to GND (deliberately
  opposite, with the reasoning at lines 247–253).

## 2. eMMC pin/net parity

`reports/validation-against-vendor-refs.md` lines 274–303, section 2.3.

- **Vendor requirement cited** (lines 276–280): `[VERIFIED:
  research/io/datasheets/C499918_Samsung_KLM8G1GETF-B041_eMMC.txt §9.5 Table 37,
  lines ~3239–3241]` "Pull-down resistance for Data Strobe, R_Data Strobe,
  10 / 100 KOhm"; Table 36 R_CMD 4.7–100 kΩ, R_DAT 10–100 kΩ; p.4 VCCQ
  1.70–1.95 V, VCC 2.7–3.6 V; HS400 needs 8-bit and 1.8 V.
- **Pin/net parity, all `[VERIFIED: exported netlist]`** (lines 282–290):
  `EMMC_D0` {U1.J25, U501.A3}, D1 {J26, A4}, D2 {H25, A5}, D3 {K27, B2},
  D4 {K26, B3}, D5 {K25, B4}, D6 {H26, B5}, D7 {H27, B6}; `EMMC_CLK` {U1.M25,
  U501.M6}; `EMMC_CMD` {R501 10 kΩ→`VCC_1V8`, U1.M26, U501.M5}; `EMMC_STRB`
  {R503 47 kΩ→GND, U1.L26, U501.H5}; `EMMC_RSTN` {R502 10 kΩ→`VCC_1V8`,
  U501.K5}; VCC balls E6/F5/J10/K9 on `VCC_3V3`; VCCQ balls C6/M4/N4/P3/P5 on
  `VCC_1V8`. Ball map confirms 11 EMMC balls at the SoC and L26 as the only
  strobe ball.
- **Verdict: bus width and strobe MATCH, DataStrobe pull-down MATCH** (47 kΩ
  inside 10–100 kΩ, and the datasheet states the value rather than implying it),
  **VCC/VCCQ MATCH**. One `[INFERRED]` non-defect at lines 298–303: `RST_n` is
  pulled to the 1.8 V domain while `research/io/findings.md §1.3` suggests the
  3.3 V VCC domain; the extracted datasheet text does not state RST_n's IO
  domain, so it is unconfirmed either way.
- **eMMC physical escape** is a separate, already-measured fact:
  `reports/final-report.md:28` — `U501` is 22 of 22 signal balls fanned out.

## 3. What this leaves open

1. **D-4 / VTT**: 20 µF missing and 28 terminators DNP. Needs a decision, not
   more measurement — either populate the termination (costs BOM and area) or
   delete the TPS51200 (the Rockchip EVB runs no VTT rail at all, and the
   decision record `docs/decisions.md` already argues single-rank DDR3L at
   ≤800 MHz often passes without it). Deliberately not decided here.
2. **`RST_n` IO domain**: needs the Samsung pin-description page, which the
   local dump does not contain.

Per the recovery instruction, `C501` was not read, modified, or reasoned about.