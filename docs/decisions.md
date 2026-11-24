# Decision log — small-board (RK3562)

Every entry records a choice that constrains later work, the evidence behind it,
and what would overturn it. Written as we go so the final report can be audited
rather than reconstructed.

---

## D1 — DDR3L topology: 2 × 8 Gbit x16 TwinDie, single rank, 32-bit

**Chosen:** 2 × `MT41K512M16VRP-107 IT:P` (LCSC `C2831669`), FBGA-96 8×14 mm,
1.283–1.45 V DDR3L, 2 devices on a 32-bit bus = **2 GiB, 1 rank**.

**Price:** $55.6436 @q1, ₹5,286/device, **₹10,572/set**. Stock 273, MOQ 1.

**Why not the alternatives.** The brief prefers single-rank 32-bit, and the
arithmetic is forced: x16 devices on a 32-bit bus allow 2 per rank, so 2 GiB
(16 Gbit) is exactly 2 × 8 Gbit x16, or 4 × 4 Gbit x16 = 2 ranks, or 4 × 4 Gbit
x8 = 1 rank. The x8 single-rank path is the cheapest on paper (₹2,163) but is
**unbuyable**: `MT41K512M8DA-107` has stock 1 at MOQ 2, and a full enumeration of
LCSC's 502 `DDR3L SDRAM` hits (62 rows with stock > 0) found **zero** in-stock x8
parts with depth. So:

| Option | DRAM ₹ | Ranks | Stock | Verdict |
|---|---|---|---|---|
| 2 × 8 Gb x16 | 10,572 | 1 | 273 | **chosen** — meets brief |
| 4 × 4 Gb x16 | 5,556 | 2 | 2,582 | fallback if budget dominates |
| 4 × 4 Gb x8 | 2,163 | 1 | 1 | unbuyable |

**Budget consequence:** the brief's ₹3,800 DRAM allocation is **short by
₹6,772** (2.78×). This is the single largest overrun on the board and it is a
market fact (DDR3L 8 Gbit x16 is now automotive-grade at $6.96/Gbit), not a
sourcing failure. Recorded here rather than hidden.

**Would overturn it:** PCBWay quoting a 2 GiB single-rank module at under
₹8,000, or 2-rank DDR3L init being shown broken on RK3562.

## D2 — HaLow: the brief's primary part is not purchasable; design for MM6108

**The finding.** LCSC `C9900047589` (TXW8301) returns *Page Not Found*, and the
detail API returns `result: null` for it while working for a control part. All
four TXW8301 records, all 11 `TX-AH-R900*`, all 3 `MM6108`, the single `NRC7394`
and both `HT-HC01` records have **stockCount 0**. `TXW8302` and `TXW8311` return
zero total hits — the variants named in the brief do not exist. The ₹450 figure
has no live distributor behind it.

**Chosen contingency:** **Heltec HT-HC01 V2** (Morse Micro `MM6108IQ`), 38 pads
@1.27 mm, 18.5×14×2.6 mm, **₹1,107** direct from heltec.org.

**Why it wins:**
- **Driver**: mainline `morsemicro/mm81x` supports SDIO *and* USB. The vendor
  driver even contains `config MORSE_SPI_RK3288` — Morse already solved SPI
  bring-up on this exact Rockchip family, which is stronger evidence than
  Taixin's out-of-tree FMAC package.
- **Price**: ₹1,107 vs the ~₹800 all-in bare-TXW8301 path = **+₹307**, inside
  the ₹1,500 module ceiling the user authorized ("up to 500 bucks more costly").
- **Interface**: SDIO 2.0 + SPI, no USB. Same pin group carries SDIO *and* SPI,
  so both interfaces come out to 0 Ω options — interface choice becomes a BOM
  variant, not a board spin.
- **No RF design ripped out**: PA/LNA/filter/TCXO are on-module; only a 50 Ω
  trace to a u.FL remains.

**Rejected:** Taixin's own TX-AH-R900PNR-860M module (no obtainable datasheet —
the download endpoint returns a 91,706-byte HTML login page, not a PDF — and no
obtainable price); Murata Type 2HK (quote-only); Quectel FGH200M and Silex
(NDA/no price); Heltec V1 (phaseout).

**Would overturn it:** PCBWay confirming TXW8301 supply (the user's Gmail
question), which restores a ~₹800 path and frees ~₹300 of budget.

## D3 — AP6256: external 37.4 MHz crystal, not host-supplied clock

AMPAK rev 5.0(WEB) §7 requires an **external 37.4 MHz crystal** on
XTAL_IN/XTAL_OUT with CL = 18 pF, ESR ≤ 60 Ω, ±10 ppm. Best LCSC match
`C20623606` (SMD2016-4P, CL 18 pF, ESR 40 Ω, ₹7.1, stock 255), load caps
27–33 pF each. **This is not 26 MHz** — a 26 MHz part would leave Wi-Fi dead, so
the BOM entry is called out explicitly.

Also fixed by the same datasheet: `SDIO_VSEL` (pin 29) is **NC at 1.8 V but needs
a 10 kΩ pull-down at 3.3 V**, and both `WL_REG_ON`/`BT_REG_ON` are active-high
with BT_REG_ON "must be driven high or low, not left floating".

---

## Open questions

- PCBWay reply on TXW8301 supply (user emailed them; Gmail read deferred to
  03:00–06:00 when the desktop is free).
- Whether to widen the RK3562 land pattern pads from 0.240 mm to 0.250 mm.
- 2-rank DDR3L init: does RK3562 boot 4 × 4 Gbit? `ddrbin_param.txt` exposes
  `ddr3_cs1_skew` and `ddr3_cke1_skew`, so the lanes exist, but no board was
  found to prove it.
