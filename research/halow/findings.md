# Wi-Fi HaLow (802.11ah) contingency for RK3562 — findings

Date: 2026-11-25. FX used throughout: **1 USD = 92.99 INR** (open.er-api.com, 2026-11-24; frankfurter 92.92 same day).

Budget frame from the brief:
- **Radio ceiling 950 INR** (≈450 INR TXW8301 IC + ~500 INR allowed premium).
- **Module ceiling 1500 INR** (module replaces the IC *and* its ~350 INR support circuit, so bare-IC path ≈ 800 INR all-in).

Rules applied: no price is quoted unless seen on a page; no driver claim is made from marketing copy without a `[UNCONFIRMED]` tag; "module with certified radio" is kept strictly separate from "bare IC requiring RF design".

---

## 0. Headline finding — the *primary* is itself unverified

The lead's primary, **Taixin TXW8301 bare IC at LCSC `C9900047589` for ~450 INR, is not purchasable through LCSC's public store**:

- `https://www.lcsc.com/product-detail/C9900047589.html` → "Page Not Found | LCSC".
- LCSC product-detail API `https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C9900047589` → `{"code":200,"result":null}`. (The same endpoint returns a full record for a control part, `C25804` = 0603WAF1002T5E, so the API itself works.)
- The JLC/LCSC search API returns four TXW8301 records (`C9900038689`, `C9900047589`, `C9900228357` "【邮寄专用】TXW8301-900M-PNR", `C9900269730` "【邮寄专用】TXW8301") and **every one has `stockCount: 0`**. The "【邮寄专用】" (consignment / mail-in only) ones carry the platform placeholder price `1+: 0.0398 / 100+: 0.0205 USD` — that is **not a real price** and is not quoted here.
- The same is true of the whole HaLow category on LCSC: `TX-AH-R900*` → 11 hits, all stock 0; `MM6108` → 3 hits, all stock 0; `NRC7394` → 1 hit, stock 0; `HT-HC01` → 2 hits, stock 0. **No HaLow part has live LCSC stock.**
- **`TXW8302` and `TXW8311` return `total: 0` on LCSC** — the variants named in the brief do not exist as catalog parts. `TXW82x` (26 hits) are the FPV/video SoC family (TXW826/827/828), not HaLow.

So the ~450 INR figure has no live distributor behind it, and PCBWay's reply is what will actually decide the primary. That makes a *purchasable* contingency more important, not less.

---

## 1. Taixin's own module TX-AH-R900PNR-860M (item 1)

Spec source: `https://www.taixin-semi.com/en/docs/txw8301/latest/…TX-AH-Rx00P系列模组技术规格书`, V7.1, updated 2026-10-19 (Chinese only; captured at `raw_tx_modulespec.html`).

**What it integrates.** Family of four, all **17.0 × 15.0 × 2.4 mm, same 38-pin footprint**, controller TXW8301/TXW83xx:

| Model | Band | SAW | Cert |
|---|---|---|---|
| TX-AH-R900P | 860–928 MHz | none (indoor only) | FCC/CE |
| TX-AH-R900PNR | 902–928 MHz | 915 MHz on Rx | FCC |
| **TX-AH-R900PNR-860M** | **859–894 MHz** | **875 MHz on Rx** | **CE** |
| TX-AH-R900PTR | 902–928 MHz | Rx + Tx (EMI) | FCC |

Shielded = suffix `-S`; shipping P/N may add a version (`-V1.3D`, `-V1.3D-S`).

- **32 MHz clock: yes, on-module.** The spec states "TX-AH-Rx00P使用32M晶振" — the crystal is part of the module BOM, not the host's.
- **PA/LNA/T-R switch: yes, integrated.** +20 dBm typ, up to 25 dBm if EVM is relaxed. Integrated LNA and T/R switch.
- **Antenna connector: NO.** There is an ANT pin (pin 2) but no on-module connector — the host still routes a 50 Ω trace (shortest, no vias, arcs not sharp bends, RF ground reference). This is the one RF task the module does **not** absorb.
- **Host interface: USB 2.0 FS *and* SDIO 2.0 (4-wire only, ≤50 MHz) *and* SPI (via SDIO SPI mode)** — IOA6=SPI_CLK, IOA7=SPI_MOSI, IOA8=SPI_MISO, IOA9=SPI_INTIO, IOA11=SPI_CS. This is the only candidate that meets the lead's **USB-first** preference.
- **Supply: 3.1–3.3 V on VCC0/VCC1/VCC2** (ferrite bead in series recommended on VCC0/VCC1); SVCC = SDIO rail 1.8 V or 3.3 V. Pins 34/35 (VDD1V3A/D) are 1.3 V inputs — leave floating when using the internal LDO. **Single 3.3 V: yes.**
- **No on-module SPI NOR flash** ("TX-AH-Rx00P没有内置SPI Nor Flash"). SDIO-boot / USB-boot need none; standalone operation needs an external ≥8 Mbit NOR.
- Power: 300 mA Tx @ +20 dBm, 100 mA Rx, 110 µA deep sleep. −20 to +70 °C module surface (narrower than every alternative).
- **Driver evidence:** the vendor text only says it *can* provide Linux/RTOS/Non-OS HOST drivers. Real evidence is a third-party mirror of the vendor package, `github.com/TXW8301/TXW8301-FMAC-linux-driver` (README: "Linux FMAC/SMAC driver package for Taixin TXW8301 (HaLow) with SDIO and USB transport support", baseline tag `vendor-v2.2.1-43002`, `make fmac_usb` / `fmac_sdio`, modules `ko/hgicf.ko` + `ko/hgics.ko`, firmware `/lib/firmware/hgicf.bin`, `hg0` netdev). **Out-of-tree vendor driver with a public source mirror — NOT mainline.**

**Datasheet: cannot be downloaded.** `https://www.taixin-semi.com/api/technical-docs/28/download?locale=en` returns a **91,706-byte HTML sign-in page** ("Welcome Back / Email / Password / Loading Alibaba Cloud security verification…"), magic bytes `<!DOCTYPE`, not `%PDF`. All Taixin PDFs are behind that login gate.

**Price / availability: NOT FOUND, and that is the disqualifier.** LCSC has 11 `TX-AH-R900*` records, all `stockCount: 0` (e.g. `C9900198337` "【邮寄专用】TX-AH-R900PNR-860M"). The only AliExpress listing remotely close is `1005013347157123`, **Rs 919.39, "TXW8301 WiFi HaLow Module 802.11ah Sub-1GHz Long Range 1.2km Wireless Transceiver for IoT Security Camera", 4 sold** — but the listing never says whether that is the TX-AH-R900PNR module or a TXW8301-bearing bridge board, so **identity `[UNCONFIRMED]`**. `TXW8301`, `Taixin`, `TX-AH-R900*` all return **0 product cards** on AliExpress otherwise; hqchip returns "暂无匹配结果"; ickey returns "很抱歉，未找到".

**Verdict: same supply risk as the bare IC, at higher unit cost, with no obtainable datasheet and no obtainable price. Cannot be the contingency.**

---

## 2. Taixin variants (item 2)

Covered in §0: `TXW8302` and `TXW8311` **do not exist** in any catalog queried (LCSC `total: 0`). `TXW82x` is a different product family (FPV video SoC). The only real variant axis on the HaLow side is **package/band/SAW** (`R900P` / `R900PNR` / `R900PNR-860M` / `R900PTR`), all sharing one 38-pin footprint and one controller. Nothing is cheaper *and* available.

---

## 3. Other purchasable 802.11ah silicon (item 3)

### Morse Micro MM6108 — the driver story is the strongest of any candidate

**Mainline Linux (torvalds/linux), `drivers/net/wireless/morsemicro/mm81x`:**
```
config MM81X        tristate, depends on MAC80211, select FW_LOADER, select CRC7
config MM81X_USB    depends on MAC80211 && USB
config MM81X_SDIO   depends on MAC80211 && MMC
```
`Makefile`: `mm81x_core-y += core.o mac.o hw.o fw.o command.o ps.o skbq.o yaps_hw.o yaps.o rc.o mmrc.o`; `mm81x_usb-y += usb.o`; `mm81x_sdio-y += sdio.o`. **Mainline = USB + SDIO, no SPI.**

**Vendor SDK (`github.com/MorseMicro/morse_driver`, 37 stars) adds SPI — including a Rockchip-specific workaround:**
```
config MORSE_SPI      bool "SPI support"
config MORSE_SPI_RK3288
  "This driver supports the Rockchip 3288 SPI interface. Special handling is required
   for this board because initialisation of the Morse chip in SPI mode requires a
   handshake with the SPI CS line held high, which is not supported in the Rockchip
   driver. When enabled, the Morse SPI driver must be brought up before the Rockchip
   SPI driver."
```
Also `MORSE_SDIO`, `MORSE_USB`, `MORSE_USER_ACCESS`, `MORSE_VENDOR_COMMAND`. Repo carries `spi.c` (54,143 B), `usb.c`, `sdio.c`, `mac.c` (256,955 B), `raw.c` (raw/monitor), `twt.c`, `mesh.c`, `dot11ah/`.

> **This is the single most decision-relevant fact in the whole study:** the MM6108 vendor driver already contains a **Rockchip** SPI bring-up workaround. MM6108-over-SPI on an RK3562 is a path the silicon vendor has explicitly exercised. No other candidate has anything comparable.

### Heltec HT-HC01 V2 — the real, priced MM6108 module

Datasheet downloaded: `datasheets/Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf` (1,765,846 B, 20 pp, `%PDF-1.7`, Rev 1.0 Dec 2025). V1 also downloaded for comparison.

- **MM6108IQ**, **38 pads, 18.5 × 14 × 2.6 mm, 1.27 mm stamp-hole (castellated)** — hand-solderable / standard SMD.
- **Supply:** VBAT 3.0–3.6 V; VDD_IO 3.0–3.6 V (must not exceed VBAT); **VDD_FEM 3.0–5.25 V** (typ 5.0 V for full power). *A single 3.3 V rail is inside the VDD_FEM range, but the published 27 dBm is specified at VDD_FEM = 5 V* — at 3.3 V expect ~21 dBm V1-class output.
- **Interfaces: SDIO 2.0 (≤50 MHz) and SPI on the same pads** (alternate function):
  `PAD_16 SDIO_D1 → SPI_INT`, `PAD_17 SDIO_D0 → SPI_MISO`, `PAD_18 SDIO_CLK → SPI_SCK`, `PAD_21 SDIO_CMD → SPI_MOSI`, `PAD_22 SDIO_D3 → SPI_CS`. **There is no USB pin at all** — the lead's USB preference cannot be met here; SPI is the fallback and it is fully supported.
- Control: `PAD_35 RESET_N`, `PAD_36 WAKE`, `PAD_34 GPIO_0 = Wi-Fi BUSY` (input to host, needed for power save). Datasheet requires 10 kΩ pull-downs on JTAG and unused GPIO, 10 k–100 kΩ pull-ups on the SDIO bus.
- RF: on-module "ultra-long range PA, high linear LNA, T/R switching, 32 MHz crystal oscillator". `PAD_38 = ANT_1`, **no connector** — 50 Ω trace or MHF1 pigtail is the host's job. Tx 27/23 dBm (MCS0/MCS7) at VDD_FEM 5 V; sensitivity −107 dBm @1 MHz MCS10. −40 to +85 °C.
- **SPI caveat, verbatim:** "Standard SPI can achieve up to 25 Mbps at 50 MHz but this will reduce significantly if there is no DMA support. For example, an SPI interface with an 8-byte buffer per transaction might only achieve 2 Mbps."
- **Reference designs downloaded** (both, V1 and V2): `datasheets/Heltec_HT-HC01*_Reference_Design_SPI.pdf` and `_SDIO.pdf`. The SPI sheet shows the real BOM: `R6 0R`, ~11 × 10 kΩ pull-ups, `C1 100pF`, `C4/C7/C9 10uF`, `C6/C8 100nF`, `DNP` placeholders on `C2/C3/R4`, and `E1 ANT` as the antenna net.

| Heltec part | Price (seen) | INR @92.99 | Notes |
|---|---|---|---|
| HT-HC01 V1 (bare, 38-pad) | **$8.90** | 828 | **"[Phaseout] not recommended for new design"** |
| **HT-HC01 V2 (bare, 38-pad)** | **$11.90** (list $13.90) | **1,107** | current production; 863–870 + 902–928 MHz |
| HC01P V2 (module on mPCIe) | **$11.50** | 1,069 | needs an mPCIe edge connector, not SMD |
| HC01P V2 on AliExpress | **Rs 895.54** (also Rs 864.64) | 896 / 865 | cheapest real HaLow module found anywhere |
| HT-HC01 V2 on AliExpress | Rs 1,794.54 | 1,795 | dearer than buying direct |

### Newracom NRC7394 / NRC7292

- **Murata Type 2HK = LBWA0ZZ2HK** (datasheet downloaded: `datasheets/Murata_Type2HK_NRC7394_ProductBrief.pdf`, 216,547 B): 19.0 × 13.9 × 2.42 mm LGA, shielded; NRC7394; **HSPI + UART** host interface; **single 3.14–3.63 V supply** (the only true single-3.3 V module); 840–940 MHz; 23 dBm (2HK) / 16 dBm (2HL); RCP/NCP/Standalone modes; −40 to +85 °C; FCC/ISED/MIC/CE/NCC/RMA.
  **Price: not published.** Murata says "Please contact Murata regarding pricing and delivery". **No price → cannot be qualified against the 950/1500 INR ceilings.**
- NRC7292: 750–950 MHz, 1/2/4 MHz, −109 dBm, **SPI or UART** host, needs an external FEM for 23 dBm.
- **Driver: out-of-tree only.** `Gateworks/nrc7292`, `droidifi/newracom-s1g`, and `newracom/nrc7394_sw_pkg` (15★, "NRC7394 Software Package for Host mode (Linux OS)") / `nrc7394_sdk` (19★). Mainline `drivers/net/wireless/` has **no newracom** entry.

### Silex

`SX-SDMAH` / `SX-SDMAH-R2` (MM6108): 17 × 18 × 2.65 mm, 60-pin LGA, **"Host Interface SDIO for Linux / SPI for FreeRTOS"**, VDD 3.3 V, VDDIO 3.3 V, **VDDFEM 3.3 V or 5 V**, MHF1 antenna connector, −40 to +85 °C, US/Canada certified. `SX-NEWAH` = NRC7292. **Silex publishes no prices** (quote-only; the host-driver functional spec is NDA-gated).

### Quectel (the best interface match, but priceless)

- **FGH200M**: 11.0 × 10.0 × 2.0 mm, **"supports USB 2.0, SDIO and SPI interfaces"**, 26 dBm, 850–950 MHz, 43.3 Mbps, −40 to +85 °C. This is the *only* module that offers **USB + SDIO + SPI** on an MM8108 — exactly the lead's wish list.
- FGH100M: 13.0 × 13.0 × 2.2 mm, 850–950 MHz, 21 dBm, 32.5 Mbps, −30 to +85 °C.
- **Neither has a public price**; all hardware docs are behind a Quectel login. Reachable only as third-party boards: Wio-WM6108 (FGH100M-H) mPCIe **Rs 1,425.37**; XIAO-format FGH100M-H board **Rs 1,315.65**.

### Others checked and rejected

Morse **HaLowLink 2** — a MM8108 router/extender, GA at CES 2026, **no price published**. **Teledatics TD-HALOW** — site returns a 290-byte stub, `/products` 404, **could not confirm the product exists**. AzureWave / Vantron / AsiaRF — named as Morse partners, no public small-qty price. **Methode** — no 802.11ah product found.

---

## 4. Distributor stock at qty 2–10 (item 4)

| Distributor | Result |
|---|---|
| **LCSC / JLC** | The only source with a working machine API. **Zero stock on every HaLow part.** Taixin/HaLow entries are consignment-only with placeholder prices. |
| **Digi-Key** | **403 Forbidden** on `www.digikey.in` product search and on `/api/v1/search/keyword`. No data obtainable. |
| **Mouser** | `www.mouser.in` returns a constant 18,695-byte bot wall; `mouser.com/c/?q=MM6108` returns 13,897 bytes with no `MM6108` string. No data obtainable. |
| **element14 / Farnell India** | 403. |
| **RS India** | 404. |
| **Arrow** | connection error. |
| **Octopart / Findchips** | Octopart returns metadata only, no prices; Findchips returns "No pricing information is available at this time", 0 authorized / 0 independent distributors. |

**Conclusion: no franchised distributor publishes a small-quantity price for any of these parts.** The only two *verified, buyable, priced* channels are **heltec.org direct** ($11.90 / $8.90 / $11.50) and **AliExpress in INR**. Everything else (Murata, Silex, Quectel, Morse, Newracom) is quote-only, and every digikey/mouser/farnell/rs/arrow path is bot-walled from this host.

---

## 5. India / AliExpress / Taobao (item 5)

AliExpress, localised to INR (`wholesale-wifi-halow-module.html`, 30 product cards parsed; regex `"productId":"(\d+)".{0,4000}?"displayTitle":"([^"]+)".{0,1200}?"minPrice":([\d.]+)`):

| INR | Listing | id |
|---|---|---|
| **864.64** | WiFi HaLow Module With Mini PCIe Interface HC01P **V1 V2** 863-870/902-928MHz 32.5Mbps … Debug Board Optional | 1005012186878506 |
| **895.54** | **Heltec HC01P V2** WiFi HaLow Module Mini PCIe Interface Max 27±1 dBm 863 928MHz | 1005012384315442 |
| **919.39** | **TXW8301** WiFi HaLow Module 802.11ah Sub-1GHz Long Range 1.2km (4 sold) — *identity `[UNCONFIRMED]`* | 1005013347157123 |
| 1,004.19 | HT-HC01P V2 Wifi HaLow Module Mini Pcie 902-928Mhz | 1005012455092971 |
| 1,315.65 | HaLow transceiver module board for Seeed XIAO, 915 MHz, **FGH100M-H** | 1005008708241205 |
| 1,425.37 | Wio-WM6108 HaLow Mini PCIe, **Quectel FGH100M-H** | 1005008880392937 |
| 1,794.54 | **Heltec HT-HC01 V2** bare module 902-928MHz | 1005010719001098 |

- **India:** Robu.in → 403; Sunrom → "No products found"; ThinkRobotics → one irrelevant hit. **No Indian distributor stocks any 802.11ah radio.** AliExpress-to-India is the only retail channel.
- **Taobao:** not queried — it needs a logged-in agent session and I have no authenticated channel. Recorded as a gap rather than guessed.
- 1688 → 5,425-byte shell, no results. szlcsc → HTTP 203, blocked.

---

## 6. Comparison table

| Option | Part | Type | Host interface | Supply | Integrated RF? | Linux driver evidence | Unit price INR | Stock / MOQ | Risk |
|---|---|---|---|---|---|---|---|---|---|
| **A (primary)** | **Heltec HT-HC01 V2** (MM6108IQ) | **Module**, 38-pad 1.27 mm, 18.5×14×2.6 | **SDIO 2.0 + SPI** (same pads) — **no USB** | VBAT/VDD_IO 3.0–3.6 V; VDD_FEM 3.0–5.25 V (27 dBm only at 5 V) | **Yes** — PA, LNA, T/R, 32 MHz XO on module; ANT pad, no connector | **Mainline** `morsemicro/mm81x` (SDIO+USB); vendor `morse_driver` adds **SPI incl. `MORSE_SPI_RK3288` Rockchip workaround** | **1,107** ($11.90) | Heltec direct, no MOQ seen; AliExpress Rs 1,795 | Datasheet Rev 1.0 Dec 2025; needs 5 V for rated power; SDIO pins need pull-ups |
| **B (cheap alt.)** | Heltec HC01P V2 | Module on **mPCIe** carrier, 50.95×30×3.75 | SPI (per Heltec) | via carrier | Yes (HT-HC01 on board) | as A | **896** (AliExpress) / 1,069 ($11.50) | AliExpress qty 1 | Needs an mPCIe edge connector — not an SMD part |
| **C** | Heltec HT-HC01 V1 | Module, same 38-pad | SDIO + SPI | **single 3.3 V** incl. VDD_FEM | Yes | as A | 828 ($8.90) | Heltec (phaseout) | **"[Phaseout] not recommended for new design"** |
| **D** | Taixin **TX-AH-R900PNR-860M** | Module, 38-pin, 17.0×15.0×2.4 | **USB 2.0 FS + SDIO + SPI** | **3.1–3.3 V only** | Yes — PA/LNA/T-R/32 MHz XO; ANT pin, no connector; **no NOR flash** | Out-of-tree `TXW8301/TXW8301-FMAC-linux-driver` (vendor mirror, `hgicf.ko`, SDIO+USB) — **not mainline** | **unknown** (only Rs 919.39 with `[UNCONFIRMED]` identity) | **LCSC stock 0**, consignment only; no MOQ visible | **No obtainable datasheet (login-gated), no obtainable price, no stock**; −20…+70 °C |
| E | Murata Type 2HK (NRC7394) | Module, 60-pin? LGA 19.0×13.9×2.42 | HSPI + UART | **3.14–3.63 V single** | Yes, shielded | `newracom/nrc7394_sw_pkg` (15★, host Linux) — **not mainline** | **quote-only** | no MOQ published | Cannot be budgeted; UART/HSPI only, no USB |
| F | Silex SX-SDMAH-R2 | Module, 60-pin LGA 17×18×2.65 | SDIO (Linux) / SPI (FreeRTOS) | 3.3 V + VDDFEM 3.3/5 V | Yes, MHF1 connector | Silex host-driver spec **NDA-gated** `[UNCONFIRMED]` | **quote-only** | none published | Cannot be budgeted; industrial price class |
| G | Quectel FGH200M | Module, 11.0×10.0×2.0 | **USB 2.0 + SDIO + SPI** | not published | Yes | MM8108 vendor SDK `[UNCONFIRMED]` for this module | **quote-only** (FGH100M-H board Rs 1,425) | none published | Best interface match, unobtainable in small qty |
| H | Morse MM6108 bare IC | **Bare IC** | SDIO/USB/SPI | — | **No** — full RF design needed | mainline + vendor | unknown | — | Defeats the purpose: same RF burden as the TXW8301 IC |

Cost arithmetic against the brief: bare-TXW8301 path ≈ **800 INR** all-in. Option A at **1,107 INR** is **+307 INR** and removes the PA/LNA/matching/crystal design — comfortably inside the 1,500 INR module ceiling. Option B at **896 INR** is **+96 INR** and inside even the 950 INR radio ceiling, but is an mPCIe carrier rather than an SMD part.

---

## 7. Ranked recommendation

1. **Heltec HT-HC01 V2 (MM6108IQ), 38-pad 1.27 mm — RECOMMENDED CONTINGENCY.** 1,107 INR, buyable today at qty 1, datasheet + SPI *and* SDIO reference designs in hand, mainline Linux driver for SDIO/USB, and a vendor SPI driver that already contains a Rockchip bring-up workaround. Best evidence-to-risk ratio by a wide margin.
2. **Heltec HC01P V2 (mPCIe carrier), 896 INR** — the cheapest verified HaLow module anywhere, but it needs an edge connector, so it is an evaluation/bring-up vehicle rather than the board's radio. Useful as a *sanity-check* board: prove the driver on it, then move to the 38-pad part.
3. **Murata Type 2HK (NRC7394)** — the correct second source on the merits (single 3.14–3.63 V rail, shielded, HSPI) and the only one that avoids a 5 V rail, but quote-only. Open a quote request now; it cannot be ranked higher until a price exists.
4. **Taixin TX-AH-R900PNR-860M** — the best *interface* fit (USB + SDIO + SPI, 3.3 V only) and the natural contingency if PCBWay confirms TXW8301 supply, but it is currently unpriceable and undocumentable. **Do not design it in blind.**
5. Quectel FGH200M (best interface, no price), Silex SX-SDMAH-R2 (NDA), Heltec V1 (phaseout), Morse bare MM6108 (reintroduces the RF design).

Explicitly **not** recommended: designing around any bare IC. The entire point of the contingency is to delete the RF design work, and only a module does that.

---

## 8. Schematic decision: primary vs alternative footprint

**Primary: Heltec HT-HC01 V2, 38-pad 1.27 mm stamp-hole, 18.5 × 14 × 2.6 mm.** Lay out the 38 pads, 10 k–100 kΩ pull-ups on the five SDIO/SPI lines, 10 kΩ pull-downs on JTAG + unused GPIO, `RESET_N`/`WAKE`/`BUSY` to three RK3562 GPIOs, `VBAT`+`VDD_IO` on 3.3 V, `VDD_FEM` on a 5 V rail (or 3.3 V, accepting reduced output), a 100 pF + 10 µF + 100 nF decoupling cluster per the downloaded reference design, and a 50 Ω trace from `PAD_38` to an MHF1/u.FL or antenna pad.

**One footprint covers both host interfaces.** SDIO and SPI are alternate functions on the *same* pads (`PAD_16/17/18/21/22`). Bring all five out to the RK3562 and populate series 0 Ω options: the SDIO-vs-SPI decision becomes a BOM variant, not a board spin. This is the single biggest layout advantage of this part and it directly satisfies "SPI fallback".

**Alternative footprint (only if Murata quotes acceptably): Murata Type 2HK, 19.0 × 13.9 × 2.42 mm LGA.** It is *not* pin-compatible with the Heltec part and uses HSPI + UART, so a shared footprint is impossible; reserve an adjacent keep-out + a second land pattern, or accept a board spin. Its pull is that it is the only 3.14–3.63 V single-rail candidate, which removes the 5 V rail.

**Do not reserve a footprint for the Taixin TX-AH-Rx00P.** It is 17.0 × 15.0 × 2.4 mm with a 38-pin layout that is *not* interchangeable with Heltec's, it cannot be priced, its datasheet is login-gated, and LCSC has zero stock. A third footprint bought with no evidence is the worst use of board area here.

---

## 9. Files

Downloaded datasheets (all verified `%PDF`, all > 20 KB):
- `datasheets/Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf` — 1,765,846 B, 20 pp (primary part)
- `datasheets/Heltec_HT-HC01_MM6108_Module_Datasheet.pdf` — 1,960,603 B, 22 pp (V1, phaseout)
- `datasheets/Heltec_HT-HC01_V2_Reference_Design_SPI.pdf` — 74,501 B
- `datasheets/Heltec_HT-HC01_V2_Reference_Design_SDIO.pdf` — 79,741 B
- `datasheets/Heltec_HT-HC01_Reference_Design_SPI.pdf` — 73,175 B
- `datasheets/Heltec_HT-HC01_Reference_Design_SDIO.pdf` — 78,363 B
- `datasheets/Murata_Type2HK_NRC7394_ProductBrief.pdf` — 216,547 B
- Text extractions: `heltec_v2_text.txt`, `heltec_text.txt`, `murata_2hk_text.txt`, `Heltec_HT-HC01*_Reference_Design_*.txt`

**Deleted:** `datasheets/Taixin_TX-AH-Rx00P_Module_Spec_V7.1.pdf` — this was a 91,706-byte Taixin **login page** whose magic bytes are `<!DOCTYPE`, not `%PDF`. It was never a datasheet and is removed rather than left to mislead. The Taixin module spec is therefore available only as the Chinese HTML page captured at `raw_tx_modulespec.html`.

Raw page captures (`raw_*.html`): LCSC/JLC API sweeps, Taixin (main/en/docs/SOCs/modules/spec/hwguide/devboards), Newracom (products/NRC7292/NRC7394/EVK), Morse Micro (home/products/sitemap), Heltec (HT-HC01, V2, HC01P V2, search), Silex (sitemap + SX-SDMAH), Quectel (FGH100M, FGH200M), AliExpress (halow module search, verification re-run, TXW8301 item, mobile), hqchip, ickey, 1688, szlcsc, and the failed search engines (mojeek/yandex/startpage/bing).

Searches that returned live prices and stock: LCSC/JLC SMT JSON API, heltec.org product pages, AliExpress INR search cards. Searches that were unusable: web_search (DuckDuckGo 403/fetch-failed), Bing (query mangled), Digi-Key/Mouser/Farnell/RS/Arrow (403 or bot wall), Octopart/Findchips (no pricing), Alibaba/1688 (empty shells), hqchip/ickey (no result state).
