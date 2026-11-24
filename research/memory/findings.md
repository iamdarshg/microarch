# RK3562 — 2 GiB DDR3L sourcing: orderable configuration, real price, DDR-init support

Research date: **2026-11-25** (Asia/Calcutta). FX: **95 INR/USD** (per brief).
Price/stock source: **JLCPCB/LCSC live parts API** (`selectSmtComponentList`), the only distributor that
answered without a paywall. Digi-Key/Mouser/TME/Arrow/Octopart all returned 403 or connection failures
from this host, and `web_search` (DuckDuckGo backend) was down for the whole session.

---

## 0. Bottom line

| | |
|---|---|
| **Recommended** | 2 × **MT41K512M16VRP-107 IT:P** (8 Gbit x16 DDR3L, FBGA-96, C2831669), stock **273** |
| **Unit price** | **$55.6436** @ q1 · $52.717 @ q100 |
| **2 devices** | $111.29 = **10 572 INR** |
| **2 devices + 2 spares (4 pcs)** | $222.57 = **21 145 INR** |
| **Cheaper 2 GiB (2-rank) option** | 4 × **W634GU6RB-11** (4 Gbit x16, C29801372) = $58.49 = **5 556 INR**, stock 2 582 |
| **Budget verdict** | The 3 800 INR allocation is **SHORT, not generous** — it buys 0.7 of the single-rank BOM |

The brief's assumption ("2 GiB DDR3L @1600 typically costs far less than USD 40") is **false in Nov 2026**.
DDR3L is a legacy node; the surviving 8 Gbit x16 part is now an **automotive-grade** product at
**$6.96/Gbit**. Only the 4 Gbit x16 die remains cheap ($3.66/Gbit).

---

## 1. Two corrections to the brief's part list (datasheet-verified)

**Both Winbond MPNs in the brief are 1 Gbit parts, not 8 Gbit.**
`W631GG8NB.pdf` (161 pp, Rev A01, Jul 2021) title page reads:
`W631GG8NB / 16M x 8 BANKS x 8 BIT DDR3 SDRAM`. Whole-document keyword counts: `DDR3L`=0, `1.35`=0,
`4Gbit`=0, `8Gbit`=0. Order table lists only `-09/-11/-12/-15` = DDR3-2133/1866/**1600**/1333 at 1.5 V.
Its own LCSC records agree: all 37 `W631GU8*` hits are `1Gbit DDR3L`, **stock 0**. So W631GU8NB /
W631GG8NB cannot build any 2 GiB configuration and are dropped.

**The `W631GU8NB` / `W631GG8NB` naming decodes as W631 = 1 Gbit.** The 4 Gbit x16 part is **W634GU6RB**.

**16 Gbit DDR3L x16 does not exist.** Only LCSC hit `MT41K1G16` = `C9900276099`, **stock 0**, q1 $0.0384 —
a placeholder record, not an offer. Device count cannot be halved.

---

## 2. Topology arithmetic on a 32-bit bus (this decides everything)

RK3562 DDR3 is a **32-bit** bus. With x16 devices, only **2 devices** fit a 32-bit rank.

| Config | Devices | Bus | Ranks | Capacity | Verdict |
|---|---|---|---|---|---|
| A — 8 Gbit x16 | 2 | 32-bit (2 ch × 16-bit) | **1** | 16 Gbit = **2 GiB** | ✅ meets brief exactly |
| B — 4 Gbit x8 | 4 | 32-bit (4 × x8) | **1** | 16 Gbit = **2 GiB** | ✅ but **unbuyable** (below) |
| C — 4 Gbit x16 | 4 | 2 per channel | **2** (CS0/CS1) | 16 Gbit = **2 GiB** | ⚠️ valid on RK3562, deviates from "1 rank" |
| — 4 Gbit x16 | 2 | 32-bit | 1 | 8 Gbit = 1 GiB | ❌ half capacity |

The `ddr3_ch_mask0`/`ddr3_ch_mask1` pair in `ddrbin_param.txt` (L454–455) shows the RK3562 DDR3 PHY is
addressable as two channels; the 32-bit total width is what caps x16 devices at 2 per rank.

So there is **no** configuration that is simultaneously 2 GiB, single-rank, 32-bit, **and** cheap.

## 3. Comparison table (live prices, 2026-11-25, USD → INR @95)

| Config | Device MPN | LCSC | Qty | Unit INR | Total INR | Stock | Risk |
|---|---|---|---|---|---|---|---|
| **A** 8Gb x16 | **MT41K512M16VRP-107 IT:P** | C2831669 | 2 | 5 286 | **10 572** | **273** | Automotive price; x16 premium. Only orderable single-rank 2 GiB |
| A + 2 spares | same | C2831669 | 4 | 5 286 | 21 145 | 273 | 273 pcs ≈ 136 boards' worth |
| A alt | MT41K512M16VRP-107 **AIT:P** | C20566717 | 2 | 2 643 | 5 286 | **4** | Cheaper, but 4 pcs — cannot supply a build |
| A alt | MT41K512M16VRN-107 IT:P | C477950 | 2 | 6 085 | 12 170 | **10** | Thin |
| A alt | MT41K512M16HA-125:A | C410866 | 2 | 6 839 | 13 678 | **7** | Thin; 800 MHz only |
| **B** 4Gb x8 | MT41K512M8DA-107:P | C508272 | 4 | 541 | 2 163 | **1** (MOQ 2) | ❌ **NOT ORDERABLE** — cheapest per bit, no supply |
| B alt | NT5CC512M8EQ-EK | C3000005 | 4 | 3 214 | 12 856 | **7** | ❌ thin + 6× price |
| **C** 4Gb x16 | **W634GU6RB-11** | C29801372 | 4 | 1 389 | **5 556** | **2 582** | ✅ cheapest *buyable* 2 GiB; needs **2-rank** init (CS1) |
| C alt | W634GU6RB-09 | C33031009 | 4 | 1 557 | 6 226 | 1 504 | Faster bin, pricier |
| C alt | K4B4G1646E-BYMA | C2940213 | 4 | 1 616 | 6 465 | 1 909 | 1.28–1.575 V |
| C alt | H5TC4G63EFR-RDA | C41349555 | 4 | 1 606 | 6 424 | 1 000 | — |
| C alt | MT41K256M16TW-107 IT:P | C367428 | 4 | 1 766 | 7 065 | 1 742 | — |

Rejected: `C2803248 K4B4G1646E-BCNB` (1.425–1.575 V = **DDR3, not DDR3L**);
`C253882/MT41K256M16TW-107:P` ($20.83); automotive AAT/AIT variants up to $95.72.
Never quote `C9900*` codes — all carry $0.0384 placeholder prices at stock 0.

## 4. x16 vs x8 price delta (quantified)

Same 4 Gbit density: x16 `W634GU6RB-11` **$14.6221** vs x8 `MT41K512M8DA-107:P` **$5.6924**
= **x16 costs 2.57× the x8**, i.e. **+$8.93/device (+157 %)**. The brief's guess ("usually yes") is confirmed,
and it is worse than 2×, so the x16 route pays twice: once for the organization, once for 8 Gbit density.
Per-bit penalty of 8 Gbit x16 over 4 Gbit x16: **1.90×** ($6.955 vs $3.656 per Gbit).

## 5. Rockchip DDR-init support — evidence

**DDR3 is a first-class type on RK3562, and 1600 MT/s is inside the window.**
`rkbin/tools/ddrbin_tool_user_guide.txt:275` (fetched 2026-11-25):

```
| RK3562 | DDR3/LP3: [324MHz - 1056MHz]; LP4/LP4X/DDR4: [324MHz - 1392MHz] |
```

- 1056 MHz DDR clock = **2112 MT/s**, so **1600 MT/s is comfortably supported** for DDR3L on RK3562.
- `rkbin/bin/rk35/` ships `rk3562_ddr_1332MHz_D3_LP3_eyescan_v1.10.bin` — the `D3` in the filename is
  DDR3, and a dedicated **DDR3 eye-scan** image existing is direct proof Rockchip tunes DDR3 on this SoC.
- Mainline DDR blobs: `rk3562_ddr_{920,1056,1332,1392,1560}MHz_v1.10.bin` (all 58 920 B except the
  1056 ultra at 58 096 B).
- Rank/chip-select capacity exists: `rkbin/tools/ddrbin_param.txt` exposes `ddr3_rank_mask0` (L460),
  `ddr3_rank_mask1` (L461), `ddr3_ch_mask0/1` (L454–455), `ddr3_bank_mask0..3` (L456–459), plus
  **second-rank pins** `ddr3_cs1_skew` (L517), `ddr3_cke1_skew` (L511), `ddr3_odt1_skew` (L515).
  A CS1 lane is exactly what config **C** (2 ranks) needs — so C is init-supported, not speculative.
- `RK3562_EN.md` release notes (fetched, HTTP 200): v1.10 (2026-05-22, commit 64f5be0) fixes
  "capacity detection error" and "abnormal startup probability"; v1.07 (2024-11-14) adds configurable
  DDR type detection order. The notes track LPDDR/DDR4 changes only and **never state DDR3 density or
  organization limits** — so the datasheet DDR table remains the missing citation (see §7).

**Not obtained:** the RK3562 datasheet DDR support table. `rock-chips.com` product pages render via JS
with no PDF links; `/uploads/pdf/2023.11.28/198|199/RK3562*.pdf` → 404; `opensource.rock-chips.com`
is DNS-dead; `github.com/rockchip-linux/docs` → 404; Wayback has no snapshot. The datasheet claim
"DDR3/DDR3L 1600 MT/s, 32-bit, 1 rank" is therefore **[UNCONFIRMED]** — the ddrbin guide above is the
strongest verified evidence and it *does* confirm type + frequency, just not the 1-rank/32-bit pin limit.

**Board precedent [UNCONFIRMED]:** I could not verify a shipping RK3562/RK3568 board using 2× x16.
No datasheet or schematic was reachable to confirm it. Do not cite Rockchip EVB practice as fact.

## 6. Budget verdict, with numbers

3 800 INR = **$40.00**.

| Option | Cost | vs 3 800 INR |
|---|---|---|
| A, 2 × MT41K512M16VRP (single rank, meets brief) | 10 572 INR | **2.78× over** — short by **6 772 INR** |
| A @ q100 pricing | 10 016 INR | 2.64× over |
| C, 4 × W634GU6RB-11 (2 rank) | 5 556 INR | **1.46× over** — short by **1 756 INR** |
| B, 4 × MT41K512M8DA (unorderable) | 2 163 INR | 0.57× — but stock 1 |

The allocation is **generous only if** you accept 1 GiB (2 × W634GU6RB-11 = 2 778 INR) or abandon
single-rank. For a true 2 GiB single-rank 32-bit build it is **~2.8× short**.

## 7. Recommendation

**First choice — 2 × MT41K512M16VRP-107 IT:P (LCSC C2831669), $111.29 / 10 572 INR.**
The only combination that satisfies the brief exactly: 2 devices → 32-bit, single rank, 2 GiB, 1.35 V,
DDR3L-1866 bin (runs 1600 easily), FBGA-96 8×14 mm, **273 in stock at MOQ 1** — enough for ~136 boards
plus spares. Buy **4 pcs ($222.57 / 21 145 INR)** to carry two spares. Datasheet-verified as genuine
8 Gbit x16 TwinDie (two 4 Gbit x8 die in one package, "Single rank TwinDie").

**Second choice — 4 × W634GU6RB-11 (C29801372), $58.49 / 5 556 INR — half the cost.**
Valid 2 GiB on RK3562 via **two 32-bit ranks** (CS0/CS1); ddrbin exposes `ddr3_cs1_skew`, so init supports
it. Deepest stock in the survey (**2 582**), 4 Gbit x16 DDR3L-1866, 0–90 °C. Trade-off: 2 ranks, 4 devices
instead of 2, and higher load on the 32-bit bus — verify with a DDR eye-scan run before committing a build.

**Do not choose topology B.** 4 Gbit x8 is the cheapest per bit ($22.77 for a 2 GiB set) but the entire
world's supply visible to LCSC is **1 piece at MOQ 2**. It is not a producible BOM in 2026.

## 8. Files verified / downloaded (`D:\codeporjects\small-board\research\memory\`)

| File | Size | Purpose |
|---|---|---|
| `W634GU6RB.pdf` | 2 852 790 B | **Recommended-for-C** part: "32M x 8 BANKS x 16 BIT DDR3L SDRAM", Rev A01 Jul 2023, 175 pp |
| `W631GG8NB.pdf` | 2 901 255 B | Disproves brief's Winbond MPNs (1 Gbit x8 DDR3), 161 pp |
| `MT41K512M16VRP.pdf` | 398 636 B | **Recommended-for-A part**: 8 Gb x16 TwinDie 1.35 V, single rank |
| `MT41K512M8DA.pdf` | 3 388 244 B | 4 Gb x8 topology B, 78-ball |
| `rkbin_ddrbin_tool_user_guide.txt` | 40 319 B | RK3562 DDR3 324–1056 MHz table (L275) + rank limits |
| `rkbin_ddrbin_param.txt` | 16 931 B | `ddr3_rank_mask0/1`, `ddr3_cs1_skew` → 2-rank capability |
| `uboot_sdram_rk3562.c` | 641 B | U-Boot stub — defers DDR init to the rkbin blob (no tables) |
| `uboot_sdram_common.c` | 13 851 B | Common Rockchip SDRAM helpers |
| `_pdf_text\W634GU6RB_full.txt` | 380 086 B | Full text dump, greppable |
| `_pdf_text\_ord3.txt` | — | W634GU6RB order table: `-12` = DDR3L-**1600** (11-11-11) |
| `_pdf_text\W631GG8NB.txt`, `MT41K512M16VRP.txt`, `MT41K512M8DA.txt` | — | Full text dumps |

Note for future PDF work on this host: stdout is cp1252, so dumping PDF text to stdout raises
`UnicodeEncodeError: 'charmap' codec can't encode character '\uf0b4'`. Always write UTF-8 files.
