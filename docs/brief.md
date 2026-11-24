# RK3562 compact Linux motherboard — PCB design brief
**Revision:** 0.1 | 25 November 2026 | **Status:** pre-schematic / procurement gates open

## 1. Objective and requirements
Design a compact, battery-powered, general-purpose Linux compute board. Prioritize board footprint, reliable operation, new components and low component cost. Use four application CPU cores (satisfies the original minimum of three), integrated graphics, nominal 1-TOPS-class NPU, 2 GiB physical RAM, onboard 8 GB eMMC, conventional Wi-Fi/Bluetooth and optional Wi-Fi HaLow. Support two prototype boards initially, with scaling to 5–10. Use a protected 1S Li-ion/LiPo battery and USB-C charging; 2S is a future variant, not electrically interchangeable. Target components ≤₹10,000 per board; exclude bare PCB, final assembly, shipping, tax, battery, camera, speaker, display, enclosure and qualification. No reclaimed or reballed memory. Target 35 × 40 mm double-sided PCB; 42 × 42 mm is a conditional stretch ceiling, not a proven mechanical fit. Do not reduce reliability to meet size.

## 2. Architecture
- Rockchip RK3562 (FCCSP478L, 13.9 × 13.9 mm, mixed 0.5/0.65 mm pitch): four Cortex-A53 cores up to 2 GHz, Mali-G52-2EE GPU, nominal 1 TOPS NPU. Use vendor-supported Linux BSP and DDR initialization; validate acceleration rather than assuming desktop GPU performance or LLM support.
- Memory: prefer new 2 × 8-Gbit x16 DDR3L devices, single rank, 32-bit bus; alternative 4 × 4-Gbit x8 devices, one 32-bit rank, if Rockchip DDR firmware and reference design support the exact organization; alternatively evaluate a supported dual-rank arrangement or 16-bit bus if necessary. Select one memory technology and voltage before layout. DDR3L at 1.35 V preferred, DDR3 at 1.5 V only with validated rail and topology. Start at DDR3L-1600 MT/s (6.4 GB/s theoretical on 32-bit), increase only after validation. The controller supports two ranks and up to 32-bit data width; exact geometries, timings and boot blobs are not yet qualified. Budget ₹3,800 per board, revised from ₹3,500. No confirmed orderable 2 GiB set within this figure yet; previous C2841156 candidate had only four devices indexed and must be rechecked for quantity eight plus spares and exact density, width, voltage and authenticity.
- Storage: 8 GB eMMC, 8-bit where compatible. Verify exact LCSC C499918 MPN, voltages, footprint, boot support and stock. Reserve accessible USB recovery, boot-mode straps and UART console. microSD is an optional alternative only if storage budget forces a change.
- Conventional wireless: AMPAK AP6256 Wi-Fi 5 + Bluetooth; SDIO for WLAN and UART for Bluetooth. Validate module variant, antenna configuration, power/reset, firmware, coexistence and wake signals. Use separate antenna connection and keepout.
- HaLow: Taixin TXW8301 bare IC, subject to sourcing and reference design. Prefer USB host interface if AP6256 uses the only native SDIO host; confirm vendor Linux driver actually supports USB, reset/interrupt and suspend. SPI is fallback only if driver and throughput are adequate. Avoid assuming two independent SDIO hosts. Reserve a radio power switch, debug/programming access, firmware boot flash and manufacturer-specified 32 MHz reference clock. Use manufacturer RF reference design and qualified antenna; module fallback TX-AH-R900PNR-860M only after regulatory and cost review. Bare IC procurement inquiry sent to PCBWay; no quotation yet. Disable sub-GHz transmission by default until regulatory configuration is validated.
- External I/O: one USB-C for charging and recovery/data (verify OTG roles, data/power policy and VBUS isolation), camera MIPI CSI FPC, display MIPI DSI FPC, I2C/SPI/UART/GPIO test pads, I2S speaker amp and optional digital microphone connector. Confirm pin multiplexing and lane availability before schematic freeze. Prefer low-profile connectors and pads over full-size headers. No external Ethernet connector required.

## 3. Power, thermal and RF requirements
- 1S protected cell, USB-C 5 V input, candidate BQ25895 charger/power path, RK809-5 system PMIC and separate DDR termination supply candidate TPS51200. Confirm charger, PMIC variant and voltage/current ranges against the RK3562 reference schematic. Decide whether a buck-boost stage is required from minimum battery voltage through maximum charge voltage; size for measured simultaneous CPU/GPU/NPU/radio/audio transient demand, not a nominal current assumption. Previously proposed TPS63070 is only a candidate, not a selected high-current solution. Use reference PMIC rail values, sequence, decoupling and reset logic; check startup, inrush and power-off behavior. Include battery NTC, pack protection, undervoltage cutoff, reverse/backfeed prevention, ESD and fuel gauge. Set charge current to actual cell ratings. Do not attach 2S directly.
- Define rail-by-rail power budget for suspend, idle, CPU load, NPU/GPU load, radio TX and charging concurrently. Thermal model and temperature measurements must precede enclosure approval. Use thermal spreading and CPU throttling; validate temperatures at skin-facing surface if wearable. Do not specify a battery runtime until capacity and measured average draw are known.
- RF: keep separate 2.4/5 GHz and sub-GHz antenna paths; 50-ohm controlled impedance and continuous reference plane, manufacturer matching/filter network, connector/antenna keepouts and test access. Confirm both radios' coexistence and antenna behavior in final enclosure. Under the cited Indian 2021 wideband SRD exemption, 865–868 MHz, 25 mW ERP, >600 kHz and ≤1 MHz bandwidth, 10% AP and 2.8% other-device duty cycle apply; verify current applicability, equipment approvals, firmware enforcement and emissions before use. Marketing PHY speeds are not legal sustained throughput. No requirement for continuous sub-GHz video.

## 4. PCB implementation constraints
- KiCad project with reproducible schematic, hierarchical sheets, complete footprints, controlled net classes, and documented vendor references. Target 8–10 layers HDI, double-sided assembly, 0201/0402 only where manufacturer confirms capability. Obtain PCBWay stackup, impedance tolerances, via-in-pad fill/cap limits, BGA escape rules and double-sided reflow constraints before placement. Preserve continuous reference planes, short power loops and appropriate via return paths. Assign rail widths and copper from current/thermal analysis.
- Floorplan: processor and DDR closest together, on one side if possible; backside placement allowed only after DDR topology/escape analysis. Locate PMIC and termination near loads. Place storage and digital support in remaining area. Keep RF near board edges, isolated from DDR, switching nodes and antennas' keepout; plan camera/display and USB edges around enclosure. Do not treat 35 × 40 mm as routed or guaranteed. No blind dimension reduction before a feasibility placement.
- DDR: manufacturer routing constraints, byte-lane grouping, DQS/DQ matching, CK/CA topology and rank routing, reference planes and impedance. Derive exact timing limits from the selected DRAM and Rockchip hardware guide; perform SI review. No invented universal length-match rules. Route USB and MIPI using interface-specific impedance and return-path constraints. Confirm BGA pin maps against vendor documents and independent review.
- Test points: all critical rails, ground, boot/recovery, reset, UART, PMIC I2C, radio enable and programming. Include fiducials, assembly orientation, mounting strategy and serialized board IDs. Request AOI, X-ray for hidden BGA joints, continuity and documented factory test results.

## 5. Preliminary component budget (INR per board)
Latest selected calculator values: 2 boards; new RAM ₹3,800; TXW8301 ₹450; RF support ₹350; retain eMMC. Prices are planning figures based on prior catalogue checks at ₹95/USD, not fresh binding quotes. All rows are allocations unless explicitly verified by a supplier at purchase time.

| Item | Candidate / prior LCSC ID | INR |
|---|---|---:|
| RK3562 | C29779896 | 1,138 |
| New 2 GiB DDR3/DDR3L | Exact MPN pending | 3,800 |
| 8 GB eMMC | C499918 | 1,701 |
| System PMIC | RK809-5 / C2939628 | 229 |
| Battery charging, regulation and protection | BQ25895 / C80200 and supporting ICs | 508 |
| DDR termination | TPS51200 / C34771 candidate | 100 |
| Wi-Fi 5 + BT | AP6256 / C5248079 | 754 |
| HaLow bare SoC | TXW8301 / quotation pending | 450 |
| HaLow supporting circuitry and antenna | Allowance | 350 |
| Audio amplifier | MAX98357A / C910544 | 120 |
| Fuel gauge | MPN TBD | 150 |
| Main-board passives and connectors | Allowance | 830 |
| **Total** | | **10,130** |

**Batch of two: ₹20,260 components; ₹260 above batch target.** With all other assumptions fixed, the TXW8301 must cost ≤₹320 to meet ₹10,000, or other line items must save ≥₹130. At the earlier ₹3,500 RAM allocation, total is ₹9,830. If necessary, qualify a cheaper 8 GB eMMC, negotiate RAM, or substitute microSD (₹350 planning cost; total ₹8,779). Keep conventional Wi-Fi and HaLow if possible. Do not silently delete required features. Add procurement contingency separately; this budget has none.

Radio support allowance includes external SPI NOR (at least 8 Mbit if required by firmware), precision 32 MHz crystal, decoupling, bias, matching/filtering, connector and antenna; previous range ₹220–430. Main-board ₹830 allowance: MLCC ₹150; resistors ₹50; precision resistors ₹30; inductors ₹150; ferrites ₹30; crystals ₹60; ESD ₹50; USB-C ₹45; FPCs ₹100; switches/MOSFETs ₹60; miscellaneous ₹105. Counts and costs must be replaced by actual schematic BOM. A second HaLow peer/access point is not included.

## 6. Release gates and verification
1. Procurement: obtain written PCBWay TXW8301 availability, authenticity, price and spares; obtain actual new RAM MPN, stock for two boards plus spares, and documented controller/DDR boot compatibility. Validate all BOM identifiers, footprints, source links, prices, lead times, lifecycle and alternates. Do not release a purchase order based on estimates.
2. Architecture: obtain RK3562 hardware design guide/reference schematic and Taixin bare-chip reference package; freeze rail table, pinmux, host-interface map, boot method, radio driver/firmware and regional compliance. Bench-test Taixin USB/SPI driver on a Linux evaluation board if possible.
3. Schematic: independent pin-by-pin, power-sequencing, DDR, RF and USB-C review; resolve all ERC errors or document intentional exceptions. Produce power tree and rail current budgets.
4. Layout: manufacturer-approved stackup, placement fit, SI/PI/thermal review, DRC zero unwaived errors, independent footprint and fab/assembly review. Deliver Gerbers/drill, stackup/impedance table, BOM, centroid/PnP, assembly drawings, schematic PDF, STEP and native KiCad source.
5. Bring-up: current-limited bench supply first, check rails/shorts/sequences, recovery UART and USB, U-Boot/DDR training and 2 GiB detected, memory stress (at least 8 h), eMMC stress, Linux boot/reboot, GPU rendering, RKNN NPU inference, Wi-Fi/BT and HaLow interoperability (only approved configuration), sleep/wake, camera/display/audio and charge/protection operation. Record peak draw and thermal results under combined load; test both boards. Do not claim validated TOPS, range, runtime or board size until measured.

## 7. Source references
- Rockchip RK3562 official specifications: https://www.rock-chips.com/a/en/products/RK35_Series/2024/0626/1983.html
- RK3562 datasheet: https://datasheet.lcsc.com/lcsc/2410121502_Rockchip-RK3562_C29779896.pdf
- DDR boot binaries: https://github.com/rockchip-linux/rkbin/blob/master/doc/release/RK3562_EN.md
- Taixin chip documentation: https://docs.txw.ac/docs/wifi-halow/txw830x/txw8301/
- Taixin hardware files: https://taixin-semi.com/en/docs/navigation?series=txw8301
- Taixin driver/SDK: https://www.taixin-semi.com/en/downloads
- JLCPCB reference: https://jlcpcb.com/partdetail/JLCPCBAssembly-TXW8301/C9900047589
- PCBWay assembly: https://www.pcbway.com/quotesmt.aspx
- India 2021 SRD rules: https://www.thc.nic.in/Central%20Governmental%20Rules/use%20of%20low%20power%20Equipment%20in%20the%20frequency%20band%20865%20to%20868%20MHz%20for%20Short%20Range%20Devices%20Exemption%20from%20Licence%20Rules%2C2021.pdf

**This is a design brief, not a validated schematic, layout or production-ready BOM.**
