# Heltec HT-HC01 V2 (Morse Micro MM6108) — real purchase price check

**Target part:** Heltec **HT-HC01 V2** Wi-Fi HaLow module, 18.50 × 14.00 × 2.60 mm, 38-pad LLC/stamp-hole SMD, main chip **MM6108IQ**. Reference designator **U701** in this board.
**Replaces:** BOM estimate **USD 11.90**.
**Research date:** 2026-11-27. **FX rate: 1 USD = INR 92.52** (source: `https://open.er-api.com/v6/latest/USD`, `time_last_update_utc` = Fri, 27 Nov 2026 00:02:31 +0000, `"INR": 92.520426`; cross-checked against `https://api.frankfurter.app/latest?from=USD&to=INR` → 92.45 on 2026-11-26).

> **The BOM's USD 11.90 was not wrong — it is literally Heltec's own single-unit list price.** It is not a distributor price: no catalogue distributor reachable from this network would serve a result page for the part at all, so no distributor price could be obtained. See verdict.

---

## 1. Summary table

| Distributor | Part number | Qty 1 price | Stock | Currency | URL |
|---|---|---|---|---|---|
| **Heltec official store** | HT-HC01 V2, **902–928 MHz**, SKU `ZC-325` | **USD 11.90** (list 13.90) | **20** (CN warehouse) | USD | <https://heltec.org/project/ht-hc01-v2-wifi-halow-module/?variant=01a1914820b87b7b9037618d7be78d80> |
| Heltec official store | HT-HC01 V2, **863–870 MHz**, SKU `ZC-337` | USD 11.90 (list 13.90) | 21 (CN warehouse) | USD | <https://heltec.org/project/ht-hc01-v2-wifi-halow-module/?variant=01a181f2521e7e19a0428b297946efd3> |
| Heltec official store | **HT-HC01 V1** (phaseout), 21 dBm | USD 8.90 | 38 | USD | <https://heltec.org/project/ht-hc01/> |
| Heltec official store | **HC01P V2** mini-PCIe carrier, SKU `ZC-352` (902–928 MHz, 27 dBm) | USD 11.50 | **88** (SKU `ZC-351`, 863–870 MHz: 128) | USD | <https://heltec.org/project/hc01p-v2/> |
| **Mouser** | `HT-HC01` / `MM6108` / `Morse Micro` | **BLOCKED — no data** | — | — | <https://www.mouser.in/c/?q=HT-HC01> |
| **Digi-Key** | `HT-HC01` / `MM6108` | **BLOCKED — no data** | — | — | <https://www.digikey.in/en/products/result?keywords=HT-HC01> |
| element14 / Farnell / Newark / RS / TME / Arrow | `HT-HC01` | **BLOCKED — no data** | — | — | see §4 |
| AliExpress — MeshCombo Store | "Heltec HT-HC01 V2 … 902-928MHz" | **INR 1,785.25** (≈ USD 19.30) | 19 available | INR | <https://www.aliexpress.com/item/1005010719001098.html> |
| Amazon US — Yolefarise Store | ASIN `B0F9L3GYS6` (1PC) / `B0F9L2XD9B` (3PCS) / `B0F9L3H7QJ` (5PCS) | **Currently unavailable** | 0 | USD | <https://www.amazon.com/dp/B0F9L3GYS6> |
| Mouser *(via Octopart)* | Quectel **`FGH100MABMD`** — MM6108, 21 dBm | **INR 9,786** (≈ USD 105.77) | 383, MOQ 1, TR | INR | <https://octopart.com/search?q=FGH100MABMD> |
| Digi-Key *(via Octopart)* | Quectel **`FGH100MABMD`** | **INR 1,981** (≈ USD 21.41) | 216, MOQ 1, cut tape | INR | <https://octopart.com/search?q=FGH100MABMD> |
| Octopart / Findchips (aggregators) | `HT-HC01`, `HT-HC01 V2`, `MM6108`, `MM6108IQ`, `Heltec` | **No listing exists** | — | — | <https://octopart.com/search?q=HT-HC01> |

**Bare MM6108 (QFN-48): not orderable anywhere reachable.** Octopart returns the empty-result page for both `MM6108` and `MM6108IQ`; the only Morse-part numbers that resolve are the *evaluation kits* (`MM6108-EKH01-05US`, Mouser `96-MM6108-EKH01-05US`, stock 25, INR 46,465) and the newer MM8108 family (`MM8108-MF15457`, Mouser `923-MM8108-MF15457`, stock 874, INR 1,394 tray). **Answer to the brief's question: no, Mouser does not list the bare MM6108 as a separate orderable part — it lists the eval kit and the MM8108 successor only.**

---

## 2. Heltec official store — the only real, in-stock, single-unit source

This is the anchor price and it is fully verifiable, including machine-readable stock.

**Product page** — <https://heltec.org/project/ht-hc01-v2-wifi-halow-module/> (HTTP 200, 949,668 bytes). Rendered header shows `$13.90 $11.90` (list struck through → sale price), and the page's own JSON-LD carries `"price":"11.90","priceCurrency":"USD","availability":"https://schema.org/InStock"` for **both** frequency variants.

**Store JSON API** (undocumented but live) — <https://heltec.org/api/products/ht-hc01-v2-wifi-halow-module> → HTTP 200 `application/json`, 13,898 bytes:

```
title            HT-HC01 V2 High TX Power Wi-Fi HaLow Module
subTitle         MM6108 + FEM, 27±1 dBm high TX power
price            11.90        regularPrice 13.90        salesQuantity 11
variations[0]    variationId 01a181f2521e7e19a0428b297946efd3  skuCode ZC-337
                 Frequency 863~870MHz   price 11.90  regularPrice 13.90
variations[1]    variationId 01a1914820b87b7b9037618d7be78d80  skuCode ZC-325
                 Frequency 902-928MHz   price 11.90  regularPrice 13.90
```

**Stock API** — <https://heltec.org/api/products/ht-hc01-v2-wifi-halow-module/stock> → HTTP 200:

```json
{"productId":"01a17d31d1c475dfb8debf982325fb20","warehouses":[
 {"warehouseId":"01a17c04074d71f481489d55ed336e71",
  "warehouseName":"CN(China)Local Warehouse",
  "items":[{"productId":"01a181f2521e7e19a0428b297946efd3","stock":21},
           {"productId":"01a1914820b87b7b9037618d7be78d80","stock":20}]}]}
```

So: **20 units of the 902–928 MHz variant in stock at Heltec's China warehouse**, priced USD 11.90 each, no MOQ. Both variants carry `realStock: false` on the variation object itself, but the dedicated `/stock` endpoint is authoritative and returns real counts.

**Spec block, verbatim from the store JSON** (this is the authoritative identity check against U701):

| Parameter | Value |
|---|---|
| Main Chip | **MM6108IQ** |
| Power supply | VDD 3.0–3.6 V, VDDIO 1.62–3.6 V, **VFEM 5 V** |
| Bandwidth | 915 MHz: 1/2/4/8 MHz · 868 MHz: 1 MHz |
| Interface | **38 Header Pins** |
| Pin package | **LLC** |
| Dimensions | **18.5 × 14 × 2.6 mm** |
| TX power | 27 ± 1 dBm @ 915 MHz, 16 dBm @ 868 MHz |
| Max air rate | 32.5 Mbps @ 915 MHz |
| Temp | −40 … 85 °C |

Two things worth flagging for the board, straight from the same page: **VFEM is 5 V** (not 3V3) and the module is **not a QFN** — it is a 1.27 mm stamp-hole LLC package, so the land pattern is castellated pads, not a reflow QFN footprint.

**Shipping is the one term that cannot be resolved anonymously.** The delivery policy page (<https://heltec.org/policies/delivery>, HTTP 200) states: worldwide shipping; carriers **FedEx/DHL, YANWEN Fast Line, China Post and regional carriers**; "Delivery dates are estimates, not guarantees"; and — decisive for landed cost —

> "International orders may incur import duties, taxes, customs charges or remote-area delivery fees. The policy generally places these costs with the customer; a carrier or local authority may collect them separately from the checkout shipping charge."

No rates are published. Every route to a freight number was tried and failed: `/api/shipping`, `/api/freight`, `/api/freight/list`, `/api/logistics`, `/api/shipping-methods`, `/api/shipping-fee`, `/api/store`, `/api/checkout`, `/api/countries` → **404**; `POST /api/cart/freight` and `POST /api/orders/freight` → **405**; `GET /api/cart` and `GET /api/orders/freight` → **401** (requires an authenticated session). The page's own checkout UI renders `Ship from: "Select a complete product option first"` and `"Checking available stock…"`, i.e. the freight quote is produced only after login + address. One i18n string in the store bundle confirms the model: `"freight_tips":"Note: Shipping via DHL does NOT include import duties and taxes."`. **So the freight number is login-gated and I did not obtain it. Treat the freight figure in §6 as an assumption, not a measurement.**

---

## 3. Mouser — searched, but the site refuses this network

Searched, as instructed: `HT-HC01`, `MM6108`, `Morse Micro`, plus `MM6108IQ`, `HT-HC01V2`, `HT-HC01 V2`.

**Every request is answered by an Akamai block page, not a result list.** `https://www.mouser.com/c/?q=HT-HC01` and `https://www.mouser.in/c/?q=HT-HC01` both return HTTP 200 with a 13,897–18,696-byte body whose title is literally `Access to this page has been denied.` and whose data layer reads `"app_name":"mousercom"`, `"pagetype":"access_denied"`.

What was tried, and what happened:

| Attempt | Result |
|---|---|
| `mouser.com/c/?q=HT-HC01`, `mouser.in/c/?q=HT-HC01` | HTTP 200, **Access denied** page |
| `mouser.sg`, `mouser.co.uk`, `mouser.de` (same query) | identical 13,897-byte denial |
| `mouser.cn/c/?q=HT-HC01` | HTTP **403** |
| `mouser.com/Search/Refine?Keyword=HT-HC01` | Access denied |
| headless Chrome 143, desktop UA, persistent profile, 20–25 s virtual-time | Access denied |
| `curl.exe` with browser UA, 30 s timeout | same 13,897-byte denial (HTTP 200, `pagetype":"access_denied"`) |
| `r.jina.ai` reader proxy | same denial verbatim, Reference-ID `#0.a472cd17.1795783083.3ab16b25` |
| `api.allorigins.win`, `corsproxy.io` | **522** / **403** |
| Mouser Search API `https://api.mouser.com/api/v1/search/keyword?apiKey=…` | **Reachable and it is JSON, not a block page** — but gated on a valid key: with a dummy key it answers HTTP 200 `{"Errors":[{"Id":0,"Code":"Required","Message":"Required",…,"PropertyName":"Request"}],"SearchResults":null}`, and without the `apiKey` parameter the route is 404. So no data without a Mouser account key. |

**Mouser data was therefore obtained only indirectly, through Octopart's crawled Mouser price breaks** (Octopart is a real page I loaded and its rows are labelled by distributor SKU). Those rows are quoted in §1 and §5 and are the closest thing to a Mouser price available here — but I am labelling them as *Octopart-reported Mouser prices*, not as prices I read on mouser.com.

---

## 4. Digi-Key, element14, RS, TME, Arrow, Newark — all blocked

| Site | URL tried | Result |
|---|---|---|
| Digi-Key India | `digikey.in/en/products/result?keywords=HT-HC01` | HTTP **403**, Cloudflare `<title>Just a moment...</title>` |
| Digi-Key US | `digikey.com/en/products/result?keywords=MM6108` | HTTP **403** |
| Digi-Key, headless Chrome (persistent profile, desktop UA, 20–25 s) | both domains | stuck at "Performing security verification… Waiting for www.digikey.in to respond" (Ray IDs `a6113319fdb98f5b`, `a61132438dee861e`) |
| Digi-Key, `r.jina.ai` | `digikey.in/…?keywords=HT-HC01` | "Just a moment… requiring CAPTCHA" |
| element14 / Farnell India | `in.element14.com/search?st=HT-HC01` | HTTP **403**, 196-byte body: `<title>Access Denied</title>… You don't have permission to access "/search?st=HT-HC01" on this server` (incident `0.d337cb17.1795783176.1ac770ba`; a re-test gave a fresh incident `0.7ca2dfad.1795793780.ea240cae`, same body) |
| Newark | `newark.com/search?st=HT-HC01` | HTTP **403**, identical 196-byte "Access Denied" |
| RS Components | `in.rsdelivers.com`, `uk.rs-online.com` | 404 / **403** |
| TME | `tme.eu/en/katalog/?search=HT-HC01`, `tme.eu/in/en/…MM6108` | Cloudflare "Security verification in progress" / **403** |
| Arrow | `arrow.com/en/search?q=HT-HC01` | transport error; `chip1stop.com` (Arrow-owned) loads but **0 hits** |
| Symmetry | `symmetryelec.com` | **NXDOMAIN** (`symmetry.com` is an unrelated payroll company) |
| trustedparts.com, componentsource.com, utmel.com, seair.co.in, cybex.in, zauba.com, exportgenius.in, macmap.org, tindie.com, robu.in | search | all **403** |

**One trap worth recording:** a naive grep counts **3 occurrences of `HT-HC01`** in the TME 403 response and **1** in the element14 response. In the TME case all three are inside the Cloudflare challenge parameters (`cUPMDTk`, `__cf_chl_f_tk`, `__cf_chl_rt_tk` — i.e. my own query string echoed back), and in the element14 case the one hit is the denied URL itself. **None of them is a product record.** The same false positive appeared on Digi-Key earlier (3 hits, all in `__cf_chl_opt`). This is exactly why I am reporting these sites as "blocked" rather than "no stock": a string count would have invented a listing that does not exist.

**In every one of these cases the string "HT-HC01" never appeared in any result set — because no result set was served at all.** I am recording this as "blocked", not as "no stock", because I cannot distinguish the two from here.

Also checked, to rule out an Indian-local route: Sunrom (`No products found`), Evelta (404), ThinkRobotics (403), RoboMart (404), Zbotic (403), FlyRobo (empty). **No Indian reseller lists any Wi-Fi HaLow module.**

Search engines were unusable for corroboration on this host and this is worth recording, because it is why I could not cross-check: Google served a CAPTCHA ("Our systems have detected unusual traffic… IP address: 2406:7400:11d:6a0e:f45a:568c:debf:9ac8"), DuckDuckGo html+lite served the "select all squares containing a duck" bot wall, Mojeek a JS captcha, Brave 429, Startpage "Access Temporarily Suspended", Ecosia Cloudflare, Yandex a JS check, Qwant "not available in your country", searx.be "Verifying your browser". **Bing answers HTTP 200 but silently degrades the query** — for `"HT-HC01" mouser` and for `India customs duty 85423100` it returned India-Wikipedia / india.gov.in / cricinfo, i.e. generic "India" results. `web_search` returned "No results found" for every duty query.

---

## 5. Aggregators — and the one MM6108 module that *is* buyable in single units

**Octopart has no Heltec entity at all.** `q=HT-HC01` returns unrelated false positives (a Murata ceramic BPF `CFUXC450A100H-TC01`, an SMC pressure switch, `HTC01K` heat-transfer compound, a thermometer). `HT-HC01-V2`, `HT-HC01V2`, `MM6108IQ`, `HT-HC01P`, `HC01P` → the "Search suggestions: Check spelling" empty page. `q=Heltec` → only PTC heaters. **Findchips is the same story**: `search/HT-HC01` and `search/MM6108` both render "**Not Found**" with "No pricing information is available at this time" (checked both as raw HTTP and as a Chrome render).

**What Octopart *does* index is the Quectel module built on the same MM6108.** Verbatim rows for `FGH100MABMD` — "Wi-Fi HaLow, IEEE 802.11ah, 850950 MHz, 21 dBm (Morse Micro MM6108), US version only":

| Distributor (as Octopart labels it) | SKU | Stock | MOQ | Packaging | Qty 1 | Qty 10 | Qty 100 | Qty 1k |
|---|---|---|---|---|---|---|---|---|
| **Mouser** | `277-FGH100MABMD` | 383 | 1 | Tape & Reel | INR 9,786 | 8,606 | 7,836 | 7,591 |
| **Digi-Key** | `2958-FGH100MABMDCT-ND` | 216 | 1 | **Cut Tape** | **INR 1,981** | 1,727 | 1,518 | 1,518 |
| Avnet | `FGH100MABMD` | 0 | 250 | — | — | INR 908.98 | 899.70 | — |
| Future Electronics | `FGH100MABMD` | 0 | 250 | T&R | — | INR 927.53 | 927.53 | — |
| Arrow | `FGH100MABMD` | 0 | 250 | — | — | INR 1,305 | 1,229 | — |

Two things to read out of that table. First, **Digi-Key at INR 1,981 cut-tape (≈ USD 21.41) is a genuine, in-stock, MOQ-1 route to a real MM6108**. Note the Mouser row is **4.9× higher** (INR 9,786 ≈ USD 105.77) for the very same part number, which is implausible for a module whose siblings sell for USD 10–25 — so I treat Mouser's figure as a mis-scaled listing and the Digi-Key figure as the trustworthy one. Second, the **27 dBm variant `FGH100MHAAMD` is unavailable**: Future 0 stock (MOQ 500), Avnet 0 (MOQ 250), Arrow 0 (MOQ 500), and one broker (`Digi-ic_SMART PIONEER`) with **2 pieces at MOQ 100**.

Morse's own other MM6108 hardware, from the same Octopart page, for completeness: `MM6108-EKH01-05US` eval kit INR 46,465 (Mouser `96-MM6108-EKH01-05US`, stock 25), `-CAM` variant INR 51,112 (stock 36); `MM-U0-C-AU` USB-C dongle INR 4,054 (Mouser stock 21); `MM-HL2-EXT-A-AU` HaLowLink2 router INR 11,989 (stock 269).

---

## 6. Shipping and duty to India

### 6.1 Duty — the rates ARE citable

| Component | Rate | Source (page actually loaded) |
|---|---|---|
| **BCD** on HS **8542 31** (electronic integrated circuits — processors/controllers) | **0 %** (MFN, simple average, 1 line, min 0 max 0) | WITS/TRAINS SDMX, reporter 356 = India: `https://wits.worldbank.org/API/V1/SDMX/V21/datasource/TRN/reporter/356/partner/000/product/854231/year/2022/datatype/reported` → `<Obs TIME_PERIOD="2022" OBS_VALUE="0" TARIFFTYPE="MFN" OBS_VALUE_MEASURE="SimpleAverage" TOTALNOOFLINES="1" … MIN_RATE="0" MAX_RATE="0" NOMENCODE="H6"/>`; **2023 identical** |
| BCD on HS **8517 62** (apparatus for transmission/reception of data) — the alternative classification for a radio module | **2.5 %** average over 8 lines, min 0 / max 20 | same WITS endpoint with `product/851762`; 2022 and 2023 both `OBS_VALUE="2.5" TOTALNOOFLINES="8" SUM_OF_RATES="20" MIN_RATE="0" MAX_RATE="20"` |
| BCD on HS **8542 39** (other ICs) | 7.5 % | same endpoint, `product/854239` |
| **IGST** on HS **8542** | **18 %** | CBIC **Notification No.1/2017-Integrated Tax (Rate)**, `https://cbic-gst.gov.in/pdf/integrated-tax-rate/Notification-for-IGST-rate-Schedule-1.pdf` (HTTP 200, `application/pdf`, 1,538,017 bytes, 74 pp). Page 1 states "(iii) **18 per cent.** in respect of goods specified in **Schedule III**"; the literal header "**Schedule III – 18%**" appears on printed **p. 33**, the next header "Schedule IV – 28%" on p. 58; and the entry "**8542 Electronic integrated circuits**" is on printed **p. 55** — i.e. inside Schedule III ⇒ **18 %**. (Boundaries verified by page: I=5% p. 1 · II=12% p. 20 · **III=18% p. 33** · IV=28% p. 58 · V=3% p. 72 · VI=0.25% p. 73) |
| **SWS** (Social Welfare Surcharge) | **10 % of BCD** → 0 at 8542 31 | standard structure; at BCD 0 % it is identically zero |
| Landing charge added to CIF to form assessable value | **+1 %** | formula documented at the archived duty page `https://web.archive.org/web/20191106150253/http://www.cybex.in/indian-custom-duty/details.aspx?HSCODE=8542` → "Assessable Value – (A) (CIF Value + 1% Landing Charge of CIF)" |

Corroboration for BCD 0 % on 854231, from that same archived table: "Hs Code : **85423100** … **Basic Duty 0%** CVD 12% SPL. CVD 4%", while "85423900 … Basic Duty **7.5%**". (2019 vintage — the CVD/SPL-CVD structure has since been replaced by IGST, so only the BCD 0 % is reusable, and only as corroboration.)

**Sources I could NOT load, recorded so nobody assumes they were checked:** `indiantradeportal.in` (403 + Cloudflare via reader); `cbic.gov.in` and `taxinformation.cbic.gov.in` are JS-only shells — the tariff and GST-rate-finder routes render a 404 "Oops! Something went Wrong" page even in headless Chrome, and `/api/content-page/…` returns 401; `old.cbic.gov.in` NXDOMAIN; `cbec.gov.in` TLS failure; `icegate.gov.in` has no working duty-calculator URL (every path 404); `services.gst.gov.in` taxrate API returns a bot-challenge page; `macmap.org` 403; `tariffdata.wto.org` TLS failure; `trade.gov` India page only says "use the Customs Info Database", and that URL is 404; EU Access2Markets API paths all 404.

### 6.2 Freight — no carrier or forwarder publishes a loadable China→India small-parcel rate

I could not obtain a single real quote, and I am not going to invent one. What was tried:

- **DHL** — all `dhl.com/in-en/*` and `dhl.com/cn-en/*` paths time out from PowerShell (22–45 s); via `r.jina.ai` they return **404** pages for `/in-en/import-duty-taxes.html`, `/in-en/home/express/shipping-rates.html`, `/in-en/home/express/rate-guide.html`, `/cn-en/home/express/shipping-rates.html`; `/in-en/home/get-a-quote.html` loads but is only a calculator shell with no rates.
- **FedEx** — `fedex.com/en-in/shipping/rates.html` returns HTTP 200 but 1,756 bytes of bait page; the "rate card PDF" URL returns `text/html`, not a PDF; the reader version loads 55 k chars of "How to Get Rates and Transit Times" with **no rate table**; "FedEx Ship Manager Lite is currently under maintenance".
- **UPS India** rates page → 235-byte shell. **Royal Mail** → 403. **DHL.de** → 404. **stamps.com** → 404. **Aramex** calculator → 403. **ParcelHero** → 403.
- **Forwarders/aggregators** — parcelmonkey 278-byte stub; interparcel, easyship load but expose no price; shopandship.com times out; **superbuy** freight tool → "Page not found" and its API returns `{"state":10008,…,"msg":"请先登录","data":null}` (login required); cssbuy 403/JS; 4px.com 404/empty; ems.com.cn empty; yanwen.com 422; jcex 422; sf-international loads with no rates; PFC Express loads 26 k chars with zero price strings.
- **Indian couriers** — dtdc.in international page loads 8,541 chars with no rate; shiprocket.in is domestic-only (international route 404).
- **AliExpress** does not server-render freight at all: grepping the item dump for `freight`, `shippingFee`, `deliveryFee`, `logistics`, `freeShipping` returned **0 hits for every key**, and the logistics API endpoints return the HTML shell rather than JSON.

**The one real, citable postage anchor I did get** — India Post's own calculator, rendered in headless Chrome from `https://www.indiapost.gov.in/calculate-postage?tab=international&fromPincode=110001&toCountry=CN&product=parcel&weight=<W>&length=15&width=20&height=4`:

| Weight | International Parcel (FGN_AIR_PARCEL) | International Tracked Packets (INTL_APP_EPACKET) |
|---|---|---|
| 100 g | ₹ 1,014.00 | ₹ 236.00 |
| 500 g | ₹ 1,115.00 | ₹ 378.00 |
| 1000 g | ₹ 1,315.00 | ₹ 554.00 |

This is the **India→China** direction (the calculator only quotes outward from India), so it is an order-of-magnitude anchor for a ~100 g tracked packet (**₹ 236 ≈ USD 2.55**), not a quote for the inbound leg. For scale, the AliExpress listing's own description reads "Packaged in a 15 x 20 x 4 cm box with a **0.012 kg** weight", so chargeable weight will be governed by the courier's minimum-billable slab rather than by this shipment's actual mass — but I did not find a published China→India slab table to quote, so the freight bands in §6.3 remain assumptions.

### 6.3 Landed-cost arithmetic

Formula used (Indian customs, as documented above): `assessable A = CIF × 1.01`; `BCD = A × 0 %`; `SWS = BCD × 10 % = 0`; `IGST = (A + BCD + SWS) × 18 %`; `landed = CIF + BCD + SWS + IGST`.

Because freight is the one unknown, here is the same USD 11.90 unit priced across three freight bands so the number can be pinned down the moment Heltec's checkout quote is known:

| Scenario | Goods | CIF | BCD | IGST | **Landed USD** | **Landed INR** | per unit INR |
|---|---|---|---|---|---|---|---|
| 1 unit, freight $12 | 11.90 | 23.90 | 0.00 | 4.35 | **28.25** | **₹ 2,613** | 2,613 |
| **1 unit, freight $20** | 11.90 | 31.90 | 0.00 | 5.80 | **37.70** | **₹ 3,488** | 3,488 |
| 1 unit, freight $30 | 11.90 | 41.90 | 0.00 | 7.62 | **49.52** | **₹ 4,581** | 4,581 |
| **10 units, freight $20** | 119.00 | 139.00 | 0.00 | 25.27 | **164.27** | **₹ 15,198** | **₹ 1,520** |
| 10 units, freight $30 | 119.00 | 149.00 | 0.00 | 27.09 | **176.09** | **₹ 16,292** | ₹ 1,629 |
| 10 units, freight $45 | 119.00 | 164.00 | 0.00 | 29.82 | **193.82** | **₹ 17,932** | ₹ 1,793 |
| *goods only, no freight/duty* | 11.90 | — | — | — | 11.90 | ₹ 1,101 | 1,101 |

Sensitivity if customs reclassifies the module under **8517 62 at 20 % BCD** rather than 8542 31 at 0 % (both headings are documented above, and a HaLow radio module is genuinely arguable):

| Scenario | BCD | SWS | IGST | Landed USD | Landed INR |
|---|---|---|---|---|---|
| 1 unit, freight $20, BCD 20 % | 6.44 | 0.64 | 7.08 | 46.06 | **₹ 4,262** |
| 10 units, freight $30, BCD 20 % | 30.10 | 3.01 | 33.05 | 215.16 | **₹ 19,906** |

For comparison, the same landed formula applied to the alternatives: **HT-HC01 V1** (8.90, freight $20) → ₹ 3,160 for 1 / ₹ 11,918 for 10; **HC01P V2** (11.50, freight $20) → ₹ 3,444 for 1; **Quectel FGH100MABMD** from Digi-Key (USD 21.41, freight $20) → ₹ 4,528 for 1.

One accounting note, clearly labelled as *not* from a loaded page: for a **GST-registered** importer the 18 % IGST is creditable as input tax, so the effective cash cost falls to roughly CIF; for an individual buying one module it is a real, non-recoverable cost. The figures above assume the individual/business case with no credit.

---

## 7. Is anything pin-compatible with the 18.50 × 14.00 mm 38-pad land pattern?

| Candidate | Footprint | Pin-compatible with U701's land pattern? | Evidence |
|---|---|---|---|
| **HT-HC01 V1** | 18.5 × 14 × 2.6 mm, **38 Header Pins, "Pin Package LLC"** — *identical* dimensions and package, and both product pages embed the *same* pin-map asset `heltec.org/wp-content/uploads/2024/12/HC01_Pinmap-1024x1024.png` | **Same mechanical footprint — but NOT an electrical drop-in.** The land pattern and pin map match; the power tree does not. V2's spec requires **VFEM 5 V** alongside VDD/VDDIO, while V1's spec is **`Power Supply 3.0~3.6V` and never mentions VFEM at all** (0 occurrences of "VFEM" and 0 of "5V" in the V1 spec block, vs 2 each in V2's). V1 is 21 dBm without the FEM; V2 is 27 ± 1 dBm with it. So a V2 socket has a 5 V FEM rail that V1 does not consume, and a V1-era layout may not have that rail populated at all. Verified via `/api/products/ht-hc01` vs `/api/products/ht-hc01-v2-wifi-halow-module`. Caveat: Heltec labels V1 **"HT-HC01 V1 Wi-Fi HaLow Module [Phaseout]"** and "Phaseout product, not recommended for new design", with 38 pieces left. | <https://heltec.org/project/ht-hc01/> |
| **HC01P V2** | mini-PCIe carrier board (MM6108 inside), USD 11.50 | **No** — different mechanical form factor entirely | <https://heltec.org/project/hc01p-v2/> |
| **Quectel FGH100M** | **LGA, 13.0 × 13.0 × 2.2 mm** | **No** — smaller, different pad array, and the 27 dBm `FGH100MHAAMD` variant is out of stock everywhere | <https://www.quectel.com> product page (`raw_quectel_fgh100m.html`: "Wi-Fi HaLow module LGA form factor 13.0 mm × 13.0 mm × 2.2 mm 0.72 g") |
| Morse `MM8108` family | new silicon (MM8108-MF15457 etc.) | **No** — new chip, new reference design, and no bare module is sold at retail | Octopart `MM8108-MF15457` |

**So the answer to the fallback question is: HT-HC01 V1 is the only substitute that shares the 18.50 × 14.00 mm 38-pad land pattern, at USD 8.90 — but it is only mechanically footprint-compatible, not electrically.** It drops 27 dBm to 21 dBm, and V2 needs a **5 V VFEM** rail that V1's spec never mentions, so the FEM supply on U701's net must be checked (and probably depopulated) before V1 can be fitted. It is also officially phaseout with 38 pieces left.

---

## 8. Verdict

**The single best real purchase route: buy direct from Heltec's official store, 902–928 MHz variant, SKU `ZC-325`.**

It is the only route that (a) has the exact part in stock, (b) sells one unit with no MOQ, and (c) is priced by the manufacturer rather than a broker. Every Western distributor that would normally carry it — Mouser, Digi-Key, Farnell, RS, TME, Arrow, Newark — refused this network outright, so I have no evidence either way about whether they carry it; and neither Octopart nor Findchips returns a listing for it (0 results, empty-result page). **The honest reading is narrower than "nobody stocks it": I could not obtain a catalogue distributor price, so the only citable price for this exact part is Heltec's own.** If someone with unblocked access finds it at Mouser or Digi-Key, their number should supersede this one for BOM purposes — the landed cost below would then drop by the courier leg.

**All-in landed cost, 1 unit: ≈ ₹ 3,490** (USD 37.70) at a $20 freight assumption; **₹ 2,613 at $12 freight, ₹ 4,581 at $30 freight.**

**All-in landed cost, 10 units: ≈ ₹ 15,200** (USD 164.27) at $20 freight, i.e. **≈ ₹ 1,520 per module**; **₹ 16,292 at $30 freight (₹ 1,629/unit)**.

Compared with the BOM's USD 11.90 estimate, the real landed cost per module is **2.4× the estimate at $12 freight, 3.2× at $20, 4.2× at $30** for a single unit — but only **1.38× / 1.48× / 1.63× the estimate per unit** at quantity 10 (freight $20 / $30 / $45). The BOM number is right for the *part*, materially wrong for the *landed cost of buying one*.

**Cheapest defensible alternative if the direct route is blocked:** HT-HC01 V1 at USD 8.90 → **₹ 3,160 landed for 1**, ₹ 11,918 for 10. It shares the same 18.50 × 14.00 mm 38-pad land pattern, **but it is not an electrical drop-in** — see §7: V2 requires a 5 V VFEM rail that V1's spec does not have, and V1 gives 21 dBm instead of 27 dBm. Treat it as a mechanical-only fallback pending a check of the FEM supply net, not as a redesign target.

**What would change the number:** one login to heltec.org to read the checkout freight quote for `ZC-325` (which also confirms whether the 20-unit stock is real at order time). That single missing term is the only thing standing between this document and an exact figure.

---

### Provenance summary

- **Measured / loaded:** Heltec price, both variant SKUs, both stock counts, spec block, delivery policy; AliExpress item price, options, stock, India shipping block; Amazon availability and India shipping block; Octopart FGH100MABMD distributor rows; WITS India MFN rates for 854231/854232/854239/851762 (2022 and 2023); CBIC IGST Schedule III 18 % covering 8542; India Post postage at 100/500/1000 g; Quectel FGH100M dimensions.
- **Blocked, reported as blocked:** every Mouser and Digi-Key page; Farnell, Newark, RS, TME, Arrow, Symmetry, trustedparts, componentsource, utmel, seair, cybex live, zauba, exportgenius, macmap; every search engine; every carrier and forwarder rate page; every official Indian duty/tariff portal except WITS and the CBIC PDF.
- **Assumed, not measured:** the freight figure (bracketed at $12/$20/$30/$45); the 20 % BCD sensitivity; no IGST input credit claimed.
- **Not re-checked, per instruction:** LCSC / JLCPCB stock.

No project file other than this one was created or modified.