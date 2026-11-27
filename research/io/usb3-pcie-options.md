# USB 3.0 / PCIe 2.1 architecture options for the RK3562 42×42 mm board

Scope: read-only research for `D:\CodeProjects\small-board` (KiCad 9, 8-layer HDI, 42×42 mm, RK3562 FCCSP-478).
Nothing in this repository was modified except this file. All helpers ran in `%TEMP%\usb3pcie` and stayed well under the 1.2 GB process budget (largest job was `kicad-cli sch export netlist`, ~90 MB peak).

Evidence labels used throughout:

- **VERIFIED** — I read the file / fetched the page / queried the API in this session, and quote it.
- **INFERRED** — reasoned from verified facts plus standard practice; could be wrong.
- **UNKNOWN** — not established; do not plan around it.

### Requirement traceability

| # | User's requirement | Where answered | Verdict |
|---|---|---|---|
| 1 | One single USB-C receptacle for charging **and** communication | §D.1, §D.3, §G.1 | ✅ doable — 24-pin receptacle + one CC controller does both |
| 2 | Must support USB hubs ⇒ must be able to be **host** | §E.1 (board as host), §E.2 (hub downstream) | ⚠️ needs 3 changes: DRP CC, un-strap ID, and a real 5 V source |
| 3 | **As fast as the chip allows**, incl. "PCIe→USB 4.0 if needed" | §A (USB4), §B.1 (max 5 Gbps) | ❌ USB4 not feasible/not needed; 5 Gbps is the ceiling either way |
| 4 | **USB 2.0 or USB 3.0**, user's choice; USB3 ⇒ PCIe off, USB2 ⇒ PCIe on | §B.2 (DRD), §C.1–C.2 (choice mechanism) | ✅ via DNP/0 Ω variant; ❌ not via runtime mux |
| 5 | If PCIe is free, **expose PCIe** on the board | §C.2 (balls), §C.3 (connector) | ⚠️ doable, but M0 sidebands collide with touch; use M1 + an FPC/socket |
| 6a | Small-form-factor GPIO connector | §F.1 | ✅ C3975193, 0.1526 USD |
| 6b | Touchscreen connector | §F.2 | ✅ **already exists** on the 30-pin DSI FPC |
| 6c | Power button / pad | §F.3 | ✅ **already exists** (SW401 on PMIC_PWRON) |
| 6d | MaskROM flashing / Recovery button | §F.3 | ⚠️ strap exists (R116), **no button/pad** yet |
| 6e | ADB / USB gadget | §E.1, §B.2 | ✅ works today (permanent B-device); must keep working after the ID un-strap |
| 6f | Debug UART header | §F.4 | ⚠️ test pads only today; add C5372827 |

---

## 0. Executive answer, up front

1. **"PCIe to USB 4.0" is not a chip you can put on this board.** A genuine USB4 *host* router exists (ASMedia ASM4242) but its upstream is **4 lanes of PCIe 4.0**; the RK3562 offers **1 lane of PCIe 2.x at 5 GT/s**. That is **12.8× fewer raw bits over the wire** than the part's upstream wants (4 lanes × 16 GT/s vs 1 lane × 5 GT/s), **15.8×** once its 128b/130b encoding is set against PCIe 2.x's 8b/10b; it is a large BGA (the ASM4242L listing is **BGA-333** at LCSC with **stock 0**), and it needs USB4/Thunderbolt certification, 40 Gbps-grade layout, and several new rails. USB4 as a *device* port (ASM2464PD) points the wrong way: USB4 upstream, PCIe downstream. **Recommendation: drop the USB4 idea.**
2. **What is real and cheap is PCIe→USB 3.0.** Renesas **uPD720202** (2-port, LCSC **C2916548**, stock 474, **USD 5.61 @ 1 / 3.78 @ 100**) and **uPD720201** (4-port, **C355375**, stock 267, **4.96 / 3.02**) are in stock, are a **PCIe 2.0 x1** endpoint — an exact bandwidth match for the RK3562 — and have a mainline Linux driver. Use one only if the user later wants *additional* USB3 downstream ports; it is not needed for the single-port requirement.
3. **The single USB-C port can be host + device + charger, but not with the current HUSB238.** HUSB238 is a **PD sink** (verified from its own datasheet); a sink-only controller presents `Rd` permanently and can never advertise `Rp`, so the port can never be a host — the exact opposite of requirement (2). Replace it with a **DRP CC controller**. The cleanest fit is the **TI HD3SS3220** (CC role + cable-orientation 2:1 SuperSpeed mux + 3 A advertisement + `ID` output, and an in-tree Linux driver): **C701817**, stock 697, **USD 1.7557 @ 1 / 1.1248 @ 100**.
4. **The USB2-vs-USB3 / PCIe choice cannot be a runtime switch.** VERIFIED from the mainline Rockchip combo-PHY driver: `rockchip_combphy_ops` has only `.init`/`.exit`, no `.set_mode`, and `rockchip_combphy_xlate()` *warns and overwrites* if a second consumer claims a different type. So the choice must be **build-time (DNP/BOM variant or device-tree overlay)**. The good news: USB2 (balls AF26/AF27) is electrically independent of the Multi-PHY, so **USB2 data works in both variants**; only the four SuperSpeed pins and the PCIe reference clock are shared.
5. **The board cannot source 5 V VBUS today.** VERIFIED from the netlist: the BQ25895 boost output `CHG_PMID` (U402 pin 23) reaches **only four 10 µF caps and nothing else**, and U402 pin 8 (`OTG`, the boost enable) is **not connected**. Host mode needs that path closed. Fix is small: route PMID → current-limited switch → Type-C VBUS, and drive `OTG`.
6. **Touch needs no new connector.** VERIFIED: the existing 30-pin DSI FPC (J901) already carries `DSI_SCL`/`DSI_SDA` (to SoC I2C3), `DSI_TE` (touch IRQ), `DSI_RESET_N`, `DSI_PWM` (backlight) and 3V3. Requirement (6)'s "touchscreen connector" is **already satisfied**; what is missing is documentation.

**Recommended architecture, one paragraph.** Keep one 24-pin USB-C receptacle (C845581, SMD right-angle, USD 0.4278 @ 100). Feed its D+/D− to the SoC OTG USB2 pins (AF26/AF27) through the existing TS3USB221, so USB2 charging-side BC1.2 detection and USB2 host/device both still work. Put a **HD3SS3220** on CC1/CC2 as a DRP controller with `try-power-role = "sink"`; its `ID` output drives SoC ball **1P15** (`USB30_OTG0_ID`) — remove the current `R803` 0 Ω-to-GND strap, which today hard-codes the port as a permanent B-device — and its 2:1 mux carries the receptacle's SuperSpeed pairs to the SoC Multi-PHY when the **USB3 variant** is populated, or is left `ENn_MUX`-disabled when the **PCIe variant** is populated. In the PCIe variant the same four SuperSpeed pairs plus `PCIE20_REFCLK` go instead to a PCIe x1 connector (M.2 B-key **C41430834**, USD 0.2941 @ 100, or a 16-pin 0.5 mm FPC if a socket will not fit 42×42 mm); `PERST#`/`WAKE#` must come from the **M1** balls (1M2 and L2, both free) because the M0 sidebands are occupied by the DSI touch reset and touch IRQ. Host VBUS comes from the BQ25895's PMID through a **TPS2561** 2.8 A current-limited switch (C140303, USD 0.6906 @ 100). Pick the variant with 0 Ω links, not with software.

**BOM delta (USD, against `bom/bom-priced.csv` baseline "Components USD 86.24", `bom/BOM.md:93`). All unit prices below are the LCSC ladder rung at or below 100 pcs, taken in a single read at the end of this research; LCSC live values drifted by 1–3 % *during* this session, so treat these as ±3 % and re-quote before ordering:**

| Variant | Delta | New total |
|---|---|---|
| USB3 + host + small items (shared base) | **+2.12** | **≈ 88.36** (+2.5 %) |
| PCIe build, **M.2 B-key socket** (same PCB) | **+2.50** | **≈ 88.74** (+2.9 %) |
| PCIe build, **16-pin FPC** instead (same PCB) | **+1.99** | **≈ 88.23** (+2.3 %) |

**Top three risks:** (1) the combo PHY is configured once — ship the wrong variant and the connector is dead, with only a kernel warning to tell you; (2) dropping HUSB238 costs PD fast-charge (cap falls to 5 V/3 A = 15 W) unless you add FUSB302B + a `tcpm` stack, which then only negotiates after Linux boots; (3) a 5 V/2.8 A source on a 42×42 mm board that currently has **no 5 V rail at all** is a new thermal, EMI and back-drive problem, not just a wire.

---

## A. Is a "PCIe to USB 4.0" chip real and sensible here?

### A.1 What USB4 actually requires — VERIFIED

USB4 is a **tunnel/fabric protocol**, not a serial bridge. Two ASMedia product pages, fetched this session:

- **Host side** — `https://www.asmedia.com.tw/products-list/d8cyq6FXzaUH8XJa.html` lists exactly one USB4 host part, **ASM4242**: "features upstream ports with **4-lane PCI Express 4.0 (PCIe Gen 4)** and dual 4-lane DisplayPort sink ports, and downstream facing ports with dual USB4 ports … USB4 Gen 3x2 40Gbps … integrating … USB4 router … PCI Express switch … xHCI host controller".
- **Device side** — `https://www.asmedia.com.tw/products-list/C64ZX59yu4sY1GW5.html` lists **ASM2464PD / ASM2464PDX** as "USB4/Thunderbolt **to PCIe/NVMe** Accessory controller" with "Integrated USB Type-C CC logic … **PD Sink mode**" and a local 25 MHz crystal.

So: **there is no part whose upstream is PCIe and whose downstream is a USB4 device port.** USB4 host silicon is a PCIe *endpoint* (4 lanes of Gen4); USB4 device silicon is a USB4 *device*. Putting an ASM4242 on this board would mean:

| ASM4242 needs | RK3562 offers | Gap |
|---|---|---|
| PCIe **Gen 4 x4** upstream | PCIe **2.1 x1**, 5 GT/s | **4× fewer lanes × 3.2× lower per-lane rate = 12.8× raw; 15.8× after 128b/130b vs 8b/10b encoding (63.0 vs 4.0 Gbit/s ≈ 7.9 vs 0.5 GB/s)** |
| dedicated USB4 router firmware + PD stack | — | new firmware project |
| 40 Gbps-class PHY layout, DP sink routing | 8-layer HDI, 42×42 mm, 2 diff pairs left | no room, no stackup headroom |
| USB-IF / Thunderbolt certification | — | months + fees |
| BGA-333 package, several new rails | — | a 333-ball package is a board respin, not a variant |

Even in the fantasy case where it linked up, you would be tunnelling USB4 over a **500 MB/s** PCIe Gen2 x1 link: "USB4" in name, slower than a plain USB 3.0 port. That is the blunt answer to "if needed": **it is not needed, and it is not feasible.** (Background on the protocol lineage: `https://en.wikipedia.org/wiki/USB4` — "based on the Thunderbolt 3 protocol".)

### A.2 Orderable PCIe→USB 3.x controllers — VERIFIED stock and price

All figures from the LCSC detail endpoint `https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=<code>` (fields `productModel`, `encapStandard`, `stockNumber`, `productPriceList`).

| Part | Ports | LCSC | Package | Stock | USD @1 / @100 | Verdict |
|---|---|---|---|---|---|---|
| **Renesas uPD720202** | 2 | **C2916548** | QFN-48 7×7 | **474** | **5.6109 / 3.7786** | ✅ **the realistic choice** |
| Renesas uPD720201 | 4 | **C355375** | QFN-68 8×8 | **267** | **4.9620 / 3.0238** | ✅ if 4 ports wanted |
| Renesas uPD720202 (-711) | 2 | C3227487 | QFN-48 | 71 | 4.433 @30 | variant **without** SPI-ROM support |
| ASMedia ASM3142 (USB3.2 Gen2) | 2 | C3039728 | QFN-64 9×9 | **0** | 6.2082 / — | ❌ not buyable |
| ASMedia ASM4242L (USB4 **host**) | — | C53284780 | **BGA-333** | **0** (LCSC `result:null`; JLCPCB shows a 0-stock placeholder) | — | ❌ not buyable, and see §A.1 |
| ASMedia ASM2464PD / PDX (USB4 **device**) | — | C7509569 | FCCSP-273 / BGA-273 | **0** | — | ❌ not buyable; wrong direction anyway |
| VIA VL805 / VL805-Q6 | 4 | C2801949 / C6807714 | — | **0** / `null` | — | ❌ not buyable |
| VIA VL822-Q5/Q7 | — | — | — | **0** | — | ❌ not buyable |
| Fresco FL1100 | 4 | C6040627 / C6197611 / C7276779 | — | **0** | — | ❌ not buyable |
| Intel JHL8540 / JHL8040R | — | C5853750 (8040R) | — | **0** / `null` | — | ❌ not buyable |

> Method note: "stock 0 with a placeholder price" is what LCSC/JLCPCB return for catalogue entries that are **not actually carried** — the ASM4242L row even carries the JLCPCB description "【邮寄专用】" (mail-order only). Treat every such row as unavailable, not as "out of stock this week".

Note on a trap: LCSC hits for "ASM1042" (C52037220, C52037222) are **ANSILIC** SOP-8 parts, **not** the ASMedia PCIe→USB3 controller. Do not order them.

The **Raspberry Pi 4 / CM4** precedent is the same architecture and worth quoting to the user — VERIFIED, `research/io/datasheets/rpi_cm4-datasheet.txt:223`:

> "The CM4 has an internal PCIe 2.0 x1 host controller. While on the Raspberry Pi 4 Model B this has been connected to a USB 3 host controller (using the Via Labs VLI805), on the CM4 the product designer is free to choose how the interface is used."

…with the same warning I would give here (same file, line 225): "You should ensure that there is a suitable OS driver for any host controller that is chosen before proceeding to a prototype."

### A.3 What a uPD72020x actually needs — VERIFIED from the Renesas datasheet

Source: Renesas **R19DS0047EJ0500 Rev 5.00**, `https://docs.rs-online.com/04cd/0900766b814f5802.pdf` (text extracted locally).

- **Interface**: "μPD720201 and μPD720202 use a **PCI Express® Gen 2** system interface"; "Compliant with PCI Express Base Specification Revision 2.0"; "Supports PCI Express Card Electromechanical Specification Revision 2.0". Consumes the host's **100 MHz reference clock** and uses `PERSTB`, `PEWAKEB`, `PECREQB` (CLKREQ#) — i.e. all three sidebands must be wired, which is exactly the M0-collision problem described in §C.3.
- **Rails**: "**3.3 V and 1.05 V** power supply" — `VDD33` on pins 15/29/40/49/57/66, `VDD10` on 9/12/28/37/43/46/54/60/63, `AVDD33` on 6/32. Recommended ranges: VDD33 3.0–3.6 V, **VDD10 0.9975–1.1025 V**. **The board has no 1.05 V rail** (verified netlist rail list: 0.9 V, 1.8 V, 3.3 V, VSYS/VBAT only), so this is a new LDO.
- **Clock**: "System clock: **24 MHz crystal**" (`XT1`/`XT2`, `RREF` on pin 33). The board has a 24 MHz crystal (Y101) but it is the SoC's; you need a second one.
- **Firmware**: "Supports Serial Peripheral Interface (SPI) type ROM for Firmware"; "Supports Firmware Download Interface from system BIOS or system software". **Critical ordering fact** — datasheet lines 117–121: "μPD720201K8-**711**-BAC-A & μPD720202K8-**711**-BAA-A **do not support the External ROM** … μPD720201 & μPD720202 should download the firmware from the External ROM (**-701 versions only**) … or by FW download function after Power on Reset." The LCSC-stocked parts above are the **-701** family, so either fit a small SPI flash (**C401655 W25Q80DVSNIG**, SOIC-8, stock 18 328, **USD 0.6904 @100**) or rely on the kernel (next bullet).
- **Linux support — VERIFIED** from `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/host/xhci-pci-renesas.c`: `#define RENESAS_FW_NAME "renesas_usb_fw.mem"` + `MODULE_FIRMWARE(...)`; `renesas_fw_check_running()` reads config-space `RENESAS_FW_STATUS` (0xF4) for `_LOCK`/`_SUCCESS`/`_DOWNLOAD_ENABLE`; `renesas_fw_download()` implements the datasheet's "7.1 FW Download Interface". **So the kernel can download the firmware over PCI config space — the external flash is optional**, at the cost of needing `renesas_usb_fw.mem` in the rootfs and no support from a bootloader-only environment.
- **Power budget** — datasheet table 3-27 (uPD720202, PCIe Gen2, TA 25 °C): no device L0 = **150 mA @ VDD10 + 3 mA VDD33 + 22 mA AVDD33**; one SuperSpeed device transferring = 360 / 2 / 32 mA; two SS devices = 450 / 2 / 32 mA; D3-cold ≈ 0.7–2.2 mA. ⇒ **≳1.5 W for the controller alone**, before any downstream port power.

**Verdict on A**: a PCIe→USB3 controller is real, affordable and in stock — but it is *not* a way to satisfy "one fast USB-C port". It is a way to add *extra* USB3 downstream ports, and it consumes the PCIe lane (so it is the same either/or as USB3). For this board: **not required**; keep it as the documented upgrade path if the user later wants a USB3 hub on the PCIe branch.

---

## B. Realistic maximum for the RK3562, and how role is decided

### B.1 The numbers

| Interface | Rate | Raw | Usable | Source |
|---|---|---|---|---|
| **USB 3.0 (Gen1)** | 5 Gbps | 625 MB/s | **≈ 400–450 MB/s** (8b/10b, protocol overhead) | TRM Part2 §10.1.1 "USB3.0 Super Speed (5GT/s)" |
| **PCIe 2.1 x1** | 5 GT/s | 500 MB/s | **≈ 350–400 MB/s** | TRM Part2 §7.1 "Up to Gen2 X 1 link"; datasheet "2.5Gbps and 5.0Gbps per lane per direction" |
| eMMC (for reference) | HS400 | — | ≈ 400 MB/s | board sheet 05 |

So "as fast as the chip can provide" is **5 Gbps either way** — USB3 Gen1 and PCIe Gen2 x1 are the *same* 5 GT/s PHY, just different protocols. **There is no faster option on this SoC.** The user's "USB 3.0 vs 2.0 vs 4.0" scaling stops at 5 Gbps, full stop.

VERIFIED quotes (all files in `research/rk3562/`):

- **Datasheet**, `RK3562_datasheet_LCSC.txt:789-810`: "Multi-PHY Interface / Support multi-PHY with **one PCIe2.1 and one USB3.0 controller** / support **one of the following** interfaces: USB3.0 Host, PCIe2.1".
- **Datasheet**, same file: "USB 3.0 Dual-Role Device (DRD) Controller: **Static USB3.0 Device, Static USB3.0 xHCI host, USB3.0/USB2.0 OTG A device and B device basing on ID**".
- **Datasheet**: "PCIe2.1 interface: Compatible with PCI Express Base Specification Revision 2.1 / Support **one lane** / Support **Root Complex (RC) mode only** / Support 2.5Gbps and 5.0Gbps serial data transmission rate per lane per direction".
- **TRM Part2 §7.1** (`RK3562_TRM_V1.0_Part2.txt:46839`): "Compatible with PCI Express Base Specification Revision **2.1** … 1 PCIe controller … **RC mode only** … **Maximum payload size is 128 bytes** … **Up to Gen2 X 1 link when connecting with Combo PIPE PHY**".
- **TRM Part2 §10.1.1** (`:81622-81640`): "The Combo PIPE PHY supports physical layer of multiple protocol including **USB3.0 Super Speed (5GT/s), PCIe Gen1/Gen2 (2.5GT/s and 5GT/s)** … Data rate configurable to 2.5G/5G … Support **100MHz differential reference clock** input or output (optional with SSC) in PCIe Mode … Support Spread-Spectrum clock (SSC) … Support **Beacon** signal generation and detection in PCIE Mode … Support **LFPS** generation and detection in USB3.0 Mode … Support L1 sub-state power management".
- **PCIe max payload 128 bytes matters**: with 128-byte TLPs, expect the *usable* PCIe throughput to sit at the lower end (≈350 MB/s), and note the CM4's sibling caveat — `rpi_cm4-datasheet.txt:228`: "The on-board PCIe Host controller doesn't support **64-bit accesses** from the ARM, they must be split up into two 32-bit accesses."

### B.2 Is USB3 DRD supported, and how is the role decided?

**Yes, but only via ID/VBUS — not via Type-C CC, and not via HNP.**

TRM Part2 §6.3 (`:44320-44330`): "USB3OTG can act as **static xHCI host controller, static device controller, USB3.0/2.0 OTG A device or B device basing on ID of USB2.0 PHY**."

TRM Part2 §6.6.3 OTG programming model (`:46820-46830`), verbatim:

> "When detect ID change event (see USBPHY_GRF) or VBUS change event (see USBPHY_GRF) after disconnect, it means a USB2.0/3.0 OTG A device or B device may connect, then check status of ID (see USBPHY_GRF). **If ID==0, it will work as A device**, then follow host programming flow; **if ID==1, it will work as B device**, then it follows device programming flow. **Note: USB3OTG doesn't support host/device mode swapping through HNP and RSP.**"

Hardware hooks — VERIFIED, `research/power/rockchip_dts/rk3562.dtsi:2629-2656`: `u2phy_otg: otg-port` has `interrupt-names = "otg-bvalid", "otg-id", "linestate"` (GIC_SPI 153/154/155). These are the ID and VBUS-detect edges the TRM refers to; they reach DWC3 through `extcon = <&u2phy>`.

Modes must be selected in GRF, per TRM §6.6.2 (`:46805-46812`): "USB3.0 PHY is combo with PCIE, so you must set some GRF to set USB mode (see PIPEPHY_GRF). Set `GRF_PIPEPHY_PIPE_CON0[3:2]` to `2'b01`; Set `GRF_PIPEPHY_PIPE_CON3[14:13]` to `2'b01`; Set `GRF_PIPEPHY_PIPE_CON2[1]` to `1'b1` to select USB mode. Set `GRF_PIPEPHY_PIPE_CON2[12]` and `[15]` to `1'b0`." Register descriptions at `RK3562_TRM_V1.0_Part1.txt:24901-24920`.

**Linux consequence (VERIFIED, kernel sources):**

- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/dwc3/drd.c:550-552` — `if (ROLE_SWITCH && device_property_read_bool(dwc->dev, "usb-role-switch")) return dwc3_setup_role_switch(dwc);`. So **adding `usb-role-switch;` to `&usbdrd_dwc3` is how a Type-C controller drives the role**; `dwc3_role_switch.allow_userspace_control = true` means `/sys/class/usb_role` can also override.
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/dwc3/core.c` — when `usb-role-switch` is present, `dwc3_get_extcon()` returns NULL: it is **mutually exclusive** with `extcon = <&u2phy>`, and `extcon` is marked deprecated in `snps,dwc3-common.yaml`.
- The shipping Rockchip EVBs take the *old* path and, importantly, **cap the OTG port at USB2**: `rk3562-evb2-ddr4-v10.dtsi:494-508` and `rk3562-toybrick.dtsi:523-536` both set `maximum-speed = "high-speed"; phys = <&u2phy_otg>;` (single-PHY list), overriding the SoC dtsi's two-PHY list. **If the user's BSP is derived from the EVB dtsi, USB3 will silently not come up** — this is a real, easy-to-miss risk.
- The board's own `rk3562-project.dtsi` (read in full, 3 893 B) contains **no** `usbdrd`, `pcie2x1`, `combphy` or `u2phy` overrides at all. Today the port's behaviour is therefore decided purely by straps on the PCB.

### B.3 Board-level current state (VERIFIED from `kicad-cli sch export netlist`)

- All six Multi-PHY balls are **unconnected**: AB26/AB27 (SSRX), AD26/AD27 (SSTX), **AC26/AC27 (REFCLK)**; AG24 (CLKREQN_M0) and AF23 are free too. No copper to rip up — this is a "fill in the blanks" change, not a redesign.
- The Multi-PHY's own supplies are **already connected and already exist**: ball `1K14 MULTI_PHY_AVDD_0V9` → `VDDA_0V9`, ball `1K15 MULTI_PHY_AVDD_1V8` → `VCCA_1V8`. **Powering the PHY for USB3 or PCIe needs no new rail** — only a decoupling review.
- Sheet 08's own text says it plainly: *"RK3562 USB / PCIe (USB 2.0 only - no PCIe on this board)"*, *"USB3 SS pairs and PCIe refclk are no-connect: one Multi-PHY, and this board takes the USB 2.0 side of the choice"*, and *"ID tied low: fixed B-device (peripheral). The port can never source 5 V back into the charger."* — with `R803 = 0 Ω` from `USB_OTG_ID` to GND implementing that.

---

## C. Giving the user a USB2/USB3 choice with PCIe on the other branch

### C.1 The three candidate mechanisms, judged

| Approach | Works? | Verdict |
|---|---|---|
| **(i) Runtime mux on the SuperSpeed pair** (PI3DBS12212, HD3SS3220 mux, etc.) | **No** | The mux can steer *copper*, but the SoC side cannot switch: VERIFIED, `phy-rockchip-naneng-combphy.c` has **no `.set_mode`** in `rockchip_combphy_ops`, and `rockchip_combphy_xlate()` only logs `"phy type select %d overwriting type %d"` and overwrites. Whichever consumer probes first owns the PHY until reboot. A runtime mux would give you a connector that flips between a USB3 controller and a PCIe link **only across reboots**, with a fragile DT/overlay dance. ❌ |
| **(ii) 0 Ω / DNP BOM variant: populate either the USB3 path or the PCIe path** | **Yes** | Same four SuperSpeed pairs, two destinations, one set of 0 Ω links populated. No firmware, no overlay, no ambiguity. ✅ **recommended** |
| **(iii) Type-C receptacle that can carry either** | **Yes, and it composes with (ii)** | A 24-pin receptacle exposes TX1/RX1/TX2/RX2; in the PCIe build the same physical pins carry PCIe TX/RX. The receptacle does not care which protocol rides it. ✅ |

### C.2 Why (ii) is cheap: the pin budget

Verified ball map (`research/rk3562/ball_map.json`, dump via `pcieballs.py`):

| Function | Ball | Today | Usable for PCIe? |
|---|---|---|---|
| PCIE20 RXDP/RXDN (= USB30 SSRXP/N) | AB26 / AB27 | free | ✅ |
| PCIE20 TXDP/TXDN (= USB30 SSTXP/N) | AD26 / AD27 | free | ✅ |
| PCIE20_REFCLKP/N | AC26 / AC27 | free | ✅ (dedicated PCIe pins) |
| PCIE20_CLKREQN_M0 / GPIO0_A6 | AG24 | free | ✅ |
| **PCIE20_PERSTN_M0** / I2C2_SCL_M0 / GPIO0_B5 | **AF16** | **`DSI_RESET_N`** | ❌ collision |
| **PCIE20_WAKEN_M0** / I2C2_SDA_M0 / GPIO0_B6 | **AE15** | **`DSI_TE`** (touch IRQ) | ❌ collision |
| PCIE20_BUTTONRSTN / CLK_32K_IN | AF21 | `CLK_32K_IN` | ❌ (32 kHz needed by PMIC/RTC) |
| **PCIE20_PERSTN_M1** / GPIO3_B0 | **1M2** | free | ✅ **use this** |
| **PCIE20_WAKEN_M1** / GPIO3_A7 | **L2** | free | ✅ **use this** |
| PCIE20_CLKREQN_M1 / GPIO3_A6 | J1 | `PDM_CLK` | ❌ (mic in use) |
| PWR_CTRL0 / TSADC_SHUT_M1 / GPIO0_A2 | AF23 | free | ⚠️ spare GPIO only — **not a PCIe pin** |

> ⚠️ **Correction to the task brief.** The brief states "`AF23` (PCIE20_PERSTN_M0 is on GPIO0_A2 pins)". **That is wrong.** AF23 is `PWR_CTRL0/TSADC_SHUT_M1/GPIO0_A2_d` with **no PCIe function at all** (datasheet line 1337; ball_map agrees). `PCIE20_PERSTN_M0` is on **AF16**, and AF16 is already used by `DSI_RESET_N`. Only the **M1** alternates (1M2 for PERST#, L2 for WAKE#) are free. This is corroborated by Tronlong's own SOM connector sheet (`research/rk3562/raw/.../P03_SOM CONNECTOR.SchDoc`), which brings out exactly those M1 pins to the carrier board.

**Design consequence:** the PCIe branch must take `PERST#` from **1M2**, `WAKE#` from **L2**, `CLKREQ#` from **AG24**, and drive them as **GPIOs in the board DTS** (`reset-gpios`, etc.) — VERIFIED: the `pcie2x1` node in `rk3562.dtsi:2257-2305` has **no pinctrl entries** for those sidebands, and the Rockchip EVBs wire reset through `reset-gpios = <&gpio3 RK_PB0 GPIO_ACTIVE_HIGH>`. No pinmux change needed, only correct GPIO numbering.

### C.3 Parts for the steering, ESD, and the connector

| Function | Part | LCSC | Stock | USD @100 | Note |
|---|---|---|---|---|---|
| CC role + SS orientation 2:1 mux (the linchpin) | **TI HD3SS3220IRNHR** | **C701817** | 697 | **1.1248** | see §D.2; mainline driver |
| SS 2:1 mux only (if you go FUSB302B route) | **Diodes PI3DBS12212AZBEX** | **C526705** | 1 114 | **0.968** | 2-lane 2:1, "up to 10 Gbps" class |
| ESD for one USB3/PCIe port (2 pairs = 4 lines) | **TI TPD4E05U06DQAR** | **C138714** | 34 215 | **0.0673** | **VERIFIED datasheet**: "1, 4, 6 Channel ESD Protection Device for **Super-Speed (Up to 6 Gbps)**", IEC 61000-4-2 L4, **Cio 0.42–0.5 pF** |
| …cheap alternative | ULC0524P | C2835428 | 282 050 | 0.027 @100 | 4-ch; capacitance not datasheet-verified |
| PCIe x1 connector (socketed) — **mini-PCIe 52-pin** | Hanbo PCI-E-H52-52P | C3039346 | 397 | 0.4495 @100 | 30×26.8 mm — **too big for 42×42** |
| PCIe x1 connector (socketed) — **M.2 B-key** | HOAUC HYCW11B-05NGFF-320B | **C41430834** | 852 | **0.2941** | "NGFF M.2 **B KEY** 3.2H 0.5PH, 67P SMD right-angle"; B-key carries PCIe x2 + USB2 + SATA — x1 fits fine |
| PCIe x1 via FPC (space-constrained) | JUSHUO AFC01-S16FCA-00 (16-pin, 0.5 mm) | C262665 | 52 980 | 0.0821 @50 | pinout is yours to define: GND, TXp/TXn, RXp/RXn, CLKp/CLKn, PERST#, CLKREQ#, WAKE#, 3V3×2, GND×2, 2 spare |

**Mechanical reality check (INFERRED, but hard to argue with):** a 52-pin mini-PCIe socket is 30 × 26.8 mm and an M.2 B-key socket needs ~22 × 6 mm *plus* a 30 mm card overhanging the edge. On a 42 × 42 mm board that is a large fraction of the area, and the PCIe diff pairs must be 90 Ω with < 0.1 mm intra-pair skew (VERIFIED guidance, `rpi_cm4-datasheet.txt:242`: "should be routed as 90Ω differential pairs … only the signals within a Pair need to be length matched ideally to better than 0.1mm"; and `:230-234`: "The CM4 has on-board AC coupling capacitors for CLK and PCIe_TX … the PCIe_RX signals need external coupling capacitors close to the driving source"). **If the board must stay 42×42 mm, expose PCIe on a 16-pin 0.5 mm FPC and ship a small adapter — that is what the space allows.** Offer the M.2 B-key only if the enclosure can grow.

**AC-coupling detail (VERIFIED, same CM4 section):** if you wire SoC → **IC**, TX/RX pairs must be **swapped** (TX→RX); if you wire SoC → **connector**, they are labelled host-side and **no swap** is needed. Get this wrong and the link trains but never enumerates.

### C.4 Area and BOM cost of the choice mechanism

- **Copper**: 4 diff pairs (8 nets) + 1 refclk pair + 3 sidebands, routed **once** from the SoC and branched to two destinations. On 8-layer HDI with In1/In2 free in that region this is roughly 25–35 mm of 90 Ω routing per branch plus 2 vias/pair. **INFERRED**: comfortably inside the remaining space; the hard constraint is the connector, not the traces.
- **0 Ω links**: 8 × 0402 per branch (~USD 0.01). Trivial.
- **Split the branches before the AC caps** so the caps are common, or duplicate them (4 × 100 nF 0201, ~USD 0.02).

---

## D. Type-C receptacle and CC/PD for USB3 + charging at the same time

### D.1 The receptacle

The board's current part is a **16-pin** USB2-only receptacle (`J401 TYPE-C-31-M-12`, C165948). It physically has no SuperSpeed pins, so it **cannot** carry USB3. Verified alternatives:

| Part | LCSC | Pins | Mount | Stock | USD @1 / @30 / @100 | Note |
|---|---|---|---|---|---|---|
| **TYPE-C-31-M-05** | **C845581** | **24** | SMD right-angle | **3 012** | 0.6838 / 0.4922 / **0.4278** | ✅ **recommended** — SMD, right-angle, 24P |
| TYPE-C-31-M-04 | C129018 | 24 | through-hole | 3 197 | 0.7367 / 0.5319 / 0.4658 | alternative if THT tabs wanted |
| TYPE-C-31-M-06 | C129019 | 24 | SMD | 833 | 0.8879 / 0.6321 / 0.548 | thinner stock |
| *(current)* TYPE-C-31-M-12 | C165948 | 16 | SMD | 385 570 | 0.1888 / — / 0.1490 @50 | USB2 only — must be replaced for USB3 |

**Cost of going 24-pin: ≈ +0.28 USD/board** (C845581 0.4278 @100 − C165948 0.1490; note C165948 has **no 100-piece rung** — its ladders are 5/50/150/1000, so the nearest rung is 50 pcs at 0.1490).

24-pin pin map (VERIFIED, from `research/io/findings.md` §2.5 and the C129018 drawing metadata): adds `A2 SSTXp1 · A3 SSTXn1 · A10 SSRXn2 · A11 SSRXp2 · B2 SSTXp2 · B3 SSTXn2 · B10 SSRXn1 · B11 SSRXp1` and keeps `A6/A7` + `B6/B7` for D+/D− (so USB2 stays orientation-free).

### D.2 Is HUSB238 adequate? **No — it blocks host mode.**

**VERIFIED from its own datasheet** (`research/io/datasheets/C7471904_Hynetek_HUSB238_002DD.txt`, Rev 2.5, page 1):

> "HUSB238 是一款高度集成的 USB Power Delivery（PD）**受电端**控制芯片（**PD Sink**），支持高达 100W 的快充功率。"

Title block: "USB Type-C **PD Sink** 控制芯片". There is no source/DRP capability anywhere in the feature list (fast-charge protocols, BC1.2, I2C, OVP/UVP/OTP, dead-battery). A sink presents `Rd` on CC and can never present `Rp`, so **with HUSB238 fitted the port is permanently a UFP**: no host, no hub. That is precisely the failure the task warned about, and it is confirmed.

You cannot simply run two CC controllers in parallel: two `Rd`s = 2.55 kΩ, which is out of spec and confuses sources. **HUSB238 and a DRP controller are mutually exclusive on the same CC pins.**

### D.3 The replacement: HD3SS3220 (recommended)

**VERIFIED** from the TI datasheet (`%TEMP%\usb3pcie\C701817_HD3SS3220IRNHR.txt`, TI ZHCSFC4A) and from the in-tree driver `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/typec/hd3ss3220.c`:

- Integrated **USB SuperSpeed 2:1 mux + Type-C DRP port controller**; "USB 3.1 G1 and G2 up to 10 Gbps"; modes **DFP / UFP / DRP**; Try.SRC / Try.SNK; CC1/CC2 attach + cable-orientation + role detection.
- **"supports up to 15 W power output with 3 A current advertisement and detection"** — i.e. 5 V/3 A Type-C current mode, no PD BMC. That is the honest charging ceiling with this part.
- Key pins: `CC1`(2)/`CC2`(1); **`PORT`(4)** tri-level H=DFP / NC=DRP / L=UFP; **`CURRENT_MODE`(3)** tri-level 900 mA / 1.5 A / 3 A; `DIR`(11) open-drain orientation (200 kΩ pull-up); `ENn_MUX`(12); **`ID`(27)** "asserted low when CC pin detected device attachment when port is a source (DFP), or dual-role (DRP) acting as source" ← **this is what drives SoC ball 1P15 `USB30_OTG0_ID`**; `ENn_CC`(29); `ADDR`(22) tri-level (NC = GPIO mode, H = I2C 0x67, L = I2C 0x47); `VDD5`(30, 5 V) + `VCC33`(8, 3.3 V); `VBUS_DET` with one **900 kΩ** resistor to VBUS.
- Driver: "TI HD3SS3220 Type-C DRP Port Controller Driver", `typec_cap.type = TYPEC_PORT_DRP; typec_cap.data = TYPEC_PORT_DRD;`, registers a `usb_role_switch`, reads reg `0x09` (`AS_DFP`→`USB_ROLE_HOST`), and supports a `vbus` regulator + optional `id` GPIO. **Timing gotcha:** `HD3SS3220_TVDD5V_PG_US 2000` — VDD5 must be stable 2 ms before VCC33 ramps, or the I2C bus is dragged down.
- DT shape: `hd3ss3220@67 { compatible = "ti,hd3ss3220"; reg = <0x67>; vdd5-supply = …; vcc33-supply = …; connector { compatible = "usb-c-connector"; power-role = "dual"; try-power-role = "sink"; data-role = "dual"; typec-power-opmode = "default"; } }` plus `usb-role-switch;` on `&usbdrd_dwc3`.

### D.4 The charging-versus-PD trade-off — state it plainly

| Option | Chips | Charge ceiling | Host? | Pre-boot charging? | USD @100 | Firmware |
|---|---|---|---|---|---|---|
| **Keep HUSB238** (today) | HUSB238 | 100 W PD | **❌ never** | ✅ | 0 | none |
| **HD3SS3220** (recommended) | HD3SS3220 | **15 W** (5 V/3 A CC mode) | ✅ | ✅ | 1.12 | none |
| **FUSB302B + tcpm** (if PD is mandatory) | FUSB302B (C132291) + PI3DBS12212 (C526705) | 100 W PD | ✅ | ❌ **only after Linux boots** | 0.5294 + 0.968 = **1.4974** | PD stack in rootfs |

`FUSB302B` is **DRP-capable** — VERIFIED from its datasheet (`C132291_onsemi_FUSB302BMPX.txt`): "Dual-Role Functionality with Autonomous DRP", "implement a DRP/SRC/SNK USB Type-C connector", and "In autonomous toggle the FUSB302B … a fixed DRP toggle between presenting as a SRC and …". LCSC **C132291** `FUSB302BMPX`, WFQFN-14 (2.5×2.5), stock 41 031, **0.5294 @100**. It has **no integrated SS mux**, hence the extra PI3DBS12212. In-tree `drivers/usb/typec/tcpm/fusb302.c` exists, so the software path is proven — but PD negotiation happening only after boot is a real UX regression on a battery device. (A cheaper CC-only alternative if you do not need PD messaging at all: **C2836598 `TUSB320LIRWBR`**, stock 4 235, **0.5321 @100** — but it also lacks the SS mux.)

**Recommendation: HD3SS3220, accept 15 W.** For a single-cell, 42 × 42 mm device, 5 V/3 A is already at or above the BQ25895's comfortable input and above 1C for most small cells; PD's 9–12 V buys nothing the cell can absorb. If the user insists on PD, take the FUSB302B row and budget the firmware work.

---

## E. Making the port a host (so hubs work)

"Support USB hubs" has two separate meanings — answer both:

### E.1 The board is the host (this is what requirement (2) means)

Four things are needed, and **three of them are missing today**:

| Requirement | Today | Action |
|---|---|---|
| **5 V VBUS source ≥ 1 A** | **❌ absent.** BQ25895 `OTG` (pin 8) is **not connected**; `CHG_PMID` (pin 23) feeds only 4 × 10 µF and goes nowhere. There is **no 5 V net on the board at all.** | Route `PMID` → current-limited switch → Type-C `VBUS`. Drive `OTG` high (and set `OTG_CONFIG`). |
| **Role detection that can say "host"** | **❌ impossible.** `R803` 0 Ω ties `USB_OTG_ID` to GND = permanent B-device; HUSB238 is sink-only. | Remove `R803`; drive `1P15` from HD3SS3220 `ID` (open-drain). |
| **CC advertisement of source** | ❌ (same root cause) | HD3SS3220 `PORT` = NC (DRP) or H (DFP); `CURRENT_MODE` for 900 mA/1.5 A/3 A. |
| Host driver / DT | ✅ DWC3 supports it | `usb-role-switch;` on `&usbdrd_dwc3`, **and remove/raise the EVB's `maximum-speed = "high-speed"`** if the BSP inherited it. |

**VBUS switch parts — VERIFIED intro strings and prices (the current-limited 5 V switch must handle the hub's inrush):**

| Part | LCSC | Stock | USD @1 / @100 | Verified description | Verdict |
|---|---|---|---|---|---|
| **TPS2561DRCR** | **C140303** | 3 898 | 1.10 / **0.6906** | "2 **2.8A** Active High High Side Switch" | ✅ **recommended** — 2.8 A, adjustable limit, two channels (one for the port, one spare/fault flag) |
| TPS2557DRBR | C130056 | 784 | 1.1611 @1 / 0.7327 @100 | "1 Active High **5A** High Side Switch" | ✅ if you want full 3 A + margin |
| TPS22975NDSGR | C2149871 | 3 845 | 0.46 / 0.36 | "Load Switch 1 Channel **6A**" | ⚠️ no current limit — needs a sense resistor |
| SY6280AAC | C55136 | 121 430 | 0.0704 @50 | "1 **2A** Active High High Side Switch" | ⚠️ cheapest, but 2 A caps a hub |
| AP2553W6-7 | C212302 | 56 585 | 0.1732 @50 | "1 Active High **2.1A**" | ⚠️ marginal |
| TPS2553DDBVR | C521201 | 5 555 | 0.1464 @50 | "**1.5A** High Side Switch" | ❌ too small for a hub |
| TPS2065DBVR | C133792 | 6 845 | 0.2577 @50 | "1 Active High **1A**" | ❌ too small |
| AO3401A + sense (discrete) | C347476 | 1 063 480 | 0.0321 @20 | P-MOSFET | ✅ only route that comfortably does 3 A |

**BQ25895 boost facts — VERIFIED** (`research/io/datasheets/C80200_TI_BQ25895RTWR.txt`): pin 8 `OTG` = "Boost mode enable pin. The boost mode is activated when `OTG_CONFIG`=1, OTG pin is high, and no input source is detected at VBUS"; §8.2.5 "supports boost converter operation to deliver power from the battery to other portable devices **through PMID pin** … maximum output current up to **3.1 A**"; conditions include "VBUS less than BAT+VSLEEP" (so it stops sourcing the moment a charger appears — good, no back-drive); pin 23 PMID "minimum capacitance required on PMID to PGND is **40 µF for up-to 2.4 A** output and 60 µF for up-to 3.1 A". The board already has **4 × 10 µF on PMID**, which meets the 2.4 A figure — so the bulk capacitance is already there and the fix really is "route the node".

If the user wants a **separate** 5 V boost instead of borrowing PMID: `TPS61088RHLR` C87357 (stock 1 695, **0.955 @100**) or `SY7088DGC` C178240 (26 305, **0.3047 @50**); and to OR PMID with the charger's VBUS onto one node, `TPS2121RUXR` C485916 (23 880, **0.5701 @100**).

### E.2 The board is a hub *downstream* (plugging a hub in and using its ports)

Nothing extra is needed: a hub plugged into a correctly-sourcing host port just works. **Do not** add an on-board hub chip for this requirement. For reference, Rockchip's own TL3562-EVM does add one — the EVB sheet `P09_USB HOST_USB OTG.SchDoc` contains a **CH334H** 4-port USB2 hub plus `GL852GT` — but that is to gain *ports*, not to gain *hub compatibility*. On a 42×42 mm board that is 4 mm × 4 mm of silicon plus 5 V port power you do not have.

---

## F. Small items — exact LCSC parts, stock and price

All rows **VERIFIED** through the LCSC detail endpoint in this session. Prices are ladder values (`@1 / @100` unless noted).

### F.1 Small-form-factor GPIO header

| Part | LCSC | Stock | USD | Verified description |
|---|---|---|---|---|
| **PZ127-2-10-S** (2×10, **1.27 mm**, SMD) | **C3975193** | 1 365 | **0.1932 @5 / 0.1526 @50** | "2x10P 间距:1.27mm 方针 立贴" |
| PZ127-2-8-S (2×8, 1.27 mm, SMD) | C3975191 | 2 465 | 0.1186 @50 | 2×8P 1.27 mm vertical SMD |
| PZ127-2-4-S (2×4, 1.27 mm, SMD) | C3975187 | 5 460 | 0.0607 @100 | 2×4P 1.27 mm |
| BX-PZ2.0-1-10 (1×10, **2.00 mm**, THT) | C49326155 | 1 525 | 0.0735 @50 | 2.0 mm pin header |
| BX-PZ2.0-2-4 (2×4, 2.00 mm, THT) | C49326158 | 1 775 | 0.0695 @50 | 2.0 mm pin header |

**Recommendation:** **C3975193** (2×10 @ 1.27 mm SMD) as the "small-form-factor GPIO" — 20 pins is 14 usable GPIOs + 3V3 + GND, it matches `docs/brief.md`'s "Prefer low-profile connectors and pads over full-size headers", and it costs 0.15 USD. Use the **2.00 mm THT** family only if the user wants to plug Dupont leads. Note the free GPIO bank: **54 GPIO-capable balls are free**, including the entire parallel-LCD/RGMII bank (AA1…V2, D1…U1, N1…P3, R1…T3) — unused here because this board drives DSI, not a parallel panel. That bank is the natural home for the header (≈30 pins available without touching anything).

### F.2 Touchscreen connector — **already present, no new part needed**

**VERIFIED** from the netlist and `09_display.kicad_sch`: the existing **30-pin MIPI DSI FPC (J901, AFC01-S30FCA-00, LCSC C262671)** already carries everything a capacitive touch panel needs:

| J901 pin | Net | Goes to |
|---|---|---|
| 24 | `DSI_RESET_N` | SoC ball **AF16** (`GPIO0_B5`) |
| 25 | `DSI_TE` | SoC ball **AE15** (`GPIO0_B6`) — serves as touch **IRQ** |
| 26 | `DSI_PWM` | backlight PWM |
| 27 | `DSI_SDA` | SoC ball **1L1** (`I2C3_SDA_M0`), 4.7 kΩ pull-up (R902) |
| 28 | `DSI_SCL` | SoC ball **1M1** (`I2C3_SCL_M0`), 4.7 kΩ pull-up (R903) |
| 29, 30 | `VCC_3V3` | panel + touch 3V3 |
| 3, 4 | `DSI_3V3_BL` (via R901 0 Ω) | backlight rail |

So requirement (6)'s touchscreen connector is **already satisfied**: touch I2C + INT + RESET + backlight + 3V3 all ride the one 30-pin FPC. **The real gap is documentation, not hardware** — `reports/final-report.md:280` states "Sheet 09 (DSI) has no vendor reference. **The 30-pin FPC pinout is ours**." The panel therefore must be built/cabled to this pinout.

If the user later wants a **standard off-the-shelf** panel (most small DSI panels use a separate 6–12 pin touch FPC), the parts are:

| Part | LCSC | Stock | USD @100 | Description |
|---|---|---|---|---|
| AFC01-S12FCA-00 (12-pin 0.5 mm FPC) | **C262661** | 171 350 | 0.0697 @50 | SMD right-angle, P=0.5 mm |
| AFC01-S16FCA-00 (16-pin 0.5 mm FPC) | C262665 | 52 980 | 0.0821 @50 | SMD right-angle |

…which would move touch to `DSI_SCL`/`DSI_SDA`/`DSI_TE`/`DSI_RESET_N` + 3V3/GND (6 pins) and free 4 pins on J901. That is a **board respin**, not a variant — do it only if a standard panel is a hard requirement.

### F.3 Power button and MaskROM/recovery

- **Power button: already correct.** `SW401 = TS-1187A-B-A-B` (XKB, SMD 4-pin 5.1×5.1×1.5 mm, **C318884**, stock 332 440, **USD 0.0198 @20**) on `PMIC_PWRON`, with the RK809's 100 kΩ pull-up (verified in `03_pmic.kicad_sch`: "PWRON has a 100k pull-up: the key shorts it to GND"). No change needed. If a pad-only power button is preferred, `C2826549` `BWCD-L5.0W2.0H2.5` pogo pad (stock 41 335, 0.0609 @50).
- **MaskROM/recovery: the strap exists, the button does not.** Verified: `RECOVERY_N` = SoC ball **F26** (`SARADC0_IN1`) + **R116 = 10 kΩ to GND** → today permanently "eMMC boot". The board's own sheet text documents the other state: *"10k to GND = eMMC boot; **0R to 1V8 = maskrom**"* and *"ground SARADC0_IN1 to force maskrom / USB download"* (note the two texts are slightly inconsistent in wording; the first is the design intent per R116's fit). Also verified: `SARADC0_BOOT` is a **separate** ball (D26) — boot-mode strap is a documented SoC feature, not a board trick.
- **Recommended implementation:** keep **R116 10 kΩ to GND as the default (eMMC boot)**, and add a **recessed tactile switch from `RECOVERY_N` to 1V8** through a 1 kΩ series resistor, plus a 2-pad 1.27 mm strap pad for factory use. Same switch part as the power button (**C318884**, 0.0198). ⚠️ Note the polarity: maskrom requires the pin **high**, so the button sources 1V8 — do **not** wire a button to GND, which would do nothing because R116 already grounds the net.

### F.4 4-pin 1.27 mm debug UART header

| Part | LCSC | Stock | USD | Verified description |
|---|---|---|---|---|
| **PZ127-1-04-Z** (1×4, 1.27 mm, THT) | **C5372827** | 6 570 | **0.0523 @10 / 0.0414 @100** | "1x4P 间距:1.27mm 方针 直插" |
| PZ127-1-06-Z (1×6) | C5372829 | 885 | 0.0625 @50 | 1×6 for UART + extra signals |

**Pinout (proposed):** `1 = 3V3, 2 = UART0_TX_M0, 3 = UART0_RX_M0, 4 = GND`. Today the UART exists only as **test pads** — verified: `12_gpio.kicad_sch` holds just `TP101/TP102/TP103` with `UART0_TX_M0` (ball AE20) on TP101 and `UART0_RX_M0` (ball AF20) on TP102. Adding the header is a 2-part change (header + 2 × 0 Ω or direct).

### F.5 ESD protection for USB3 SuperSpeed

**Recommended: TI TPD4E05U06DQAR, LCSC C138714** — **0.0673 USD @ 50**, stock 34 215, USON-10 (1×2.5 mm). **VERIFIED from its datasheet:** "TPDxE05U06 **1, 4, 6 Channel ESD Protection Device for Super-Speed (Up to 6 Gbps)**", IEC 61000-4-2 Level 4, **IO capacitance 0.42–0.5 pF**, low clamping. One 4-channel part protects **both** SuperSpeed pairs (TX + RX) of one port — exactly the unit of work here. Budget **one per port**: 1 for the USB3 branch, 1 more if a PCIe connector is populated (`C138714` again, or `ULC0524P` C2835428 at 0.03 as the cheap option).

⚠️ **Do not** reuse the existing `USBLC6-2SC6` (C2827654) for SuperSpeed — it is a USB 2.0 part on this board (`08_usb.kicad_sch` describes it as "USB 2.0 ESD array, 6 V standoff") and its capacitance is far too high for 5 Gbps. Keep it where it is, on D+/D−.

---

## G. Recommended architecture, BOM delta, and risks

### G.1 The one-paragraph recommendation

Keep a **single 24-pin USB-C receptacle** (C845581) as the only user connector; wire its D+/D− to the SoC OTG USB2 pins (AF26/AF27) through the existing TS3USB221 so USB2 host/device and BQ25895 BC1.2 detection both survive in every variant; put an **HD3SS3220** (C701817) on CC1/CC2 as a DRP controller with `try-power-role = "sink"`, delete **R803** (which today hard-codes a permanent B-device), and let the HD3SS3220's `ID` pin drive SoC ball **1P15**; its 2:1 SuperSpeed mux serves the receptacle in the **USB3 build** and is `ENn_MUX`-disabled in the **PCIe build**, where the same four SuperSpeed pairs plus `PCIE20_REFCLK` are instead routed by 0 Ω links to a PCIe x1 connector (M.2 B-key C41430834, or a 16-pin 0.5 mm FPC if the 42×42 mm envelope must hold); take `PERST#` from **1M2**, `WAKE#` from **L2** and `CLKREQ#` from **AG24** because the M0 sidebands collide with the DSI touch reset/IRQ; close the BQ25895 boost path (route `PMID`, drive `OTG`) through a **TPS2561** (C140303) 2.8 A switch to make host VBUS real; and add the small items — 2×10 1.27 mm GPIO header (C3975193), 4-pin 1.27 mm UART header (C5372827), a recessed recovery button with 1 kΩ to 1V8 (C318884), and one TPD4E05U06 (C138714) per SuperSpeed port. Touch needs nothing new. **Skip USB4 entirely; treat a uPD720202 as an optional future PCIe-branch accessory, not as part of this board.**

### G.2 BOM delta, computed from `bom/bom-priced.csv` (baseline "Components USD 86.24", `bom/BOM.md:93`)

**USB3 build (recommended):**

| Change | LCSC | Unit USD @≤100 | Δ |
|---|---|---|---|
| 16-pin → 24-pin receptacle (C165948 → C845581) | — | 0.4278 − 0.1490 | **+0.2788** |
| Remove HUSB238 (replaced by DRP) | C7471904 | −0.3535 | **−0.3535** |
| Add HD3SS3220 DRP CC + SS mux | C701817 | 1.1248 | **+1.1248** |
| Add TPS2561 host VBUS switch | C140303 | 0.6906 | **+0.6906** |
| Add TPD4E05U06 for SS pairs | C138714 | 0.0673 | **+0.0673** |
| 0 Ω links, AC caps, 900 kΩ VBUS_DET, RC | — | est. | **+0.1000** |
| Add 2×10 1.27 mm GPIO header | C3975193 | 0.1526 | **+0.1526** |
| Add 4-pin 1.27 mm UART header | C5372827 | 0.0414 | **+0.0414** |
| Add recovery button (same part as SW401) | C318884 | 0.0198 | **+0.0198** |
| **Total** | | | **+2.1218** |
| **New total** | | | **≈ 88.36 USD** (+2.46 %) |

**PCIe build (same PCB, different population):** the above minus nothing, plus the PCIe branch:

| Change | LCSC | Unit USD @≤100 | Δ |
|---|---|---|---|
| USB3-build total (shared base) | — | — | +2.1218 |
| *(no SS ESD needed in this build)* | C138714 | −0.0673 | −0.0673 |
| Add M.2 B-key socket | C41430834 | 0.2941 | **+0.2941** |
| Add PCIe AC caps + 0 Ω links | — | est. | **+0.1500** |
| **Total** | | | **+2.4986** |
| **New total** | | | **≈ 88.74 USD** (+2.90 %) |

*(If a 16-pin FPC replaces the M.2 socket: 2.1218 − 0.0673 − 0.2941 + 0.0800 + 0.1500 = **+1.9904**, ≈ **88.23 USD**, +2.31 %.)*

Not in the BOM, but real: **PCB area** for the second connector branch, and **≈ 0.15 W** extra idle for the HD3SS3220 + switch. The 5 V host path is the genuine thermal item — 2.8 A at 5 V is 14 W of *pass-through*, dissipated in the load, but the TPS2561's Rds(on) and the PMID boost's efficiency now enter the thermal budget for the first time.

### G.3 Top three risks

1. **The Multi-PHY is configured exactly once per boot, and the EVB DTS may quietly cap you at USB2.** The kernel driver has no `.set_mode`; a second consumer only prints `"phy type select %d overwriting type %d"`. Combined with the EVB dtsi's `maximum-speed = "high-speed"` (present in **both** `rk3562-evb2-ddr4-v10.dtsi` and `rk3562-toybrick.dtsi`), it is entirely possible to ship a board whose USB3 or PCIe connector is electrically perfect and functionally dead. **Mitigation:** two board DTS files (or one overlay pair), each `status = "okay"` for exactly one consumer, and a bring-up test that measures actual link speed (`lsusb -t` shows 5000M, or `lspci -vv` shows 5.0 GT/s) rather than "it enumerated".
2. **Losing HUSB238 costs PD fast charge, and the replacement has no PD at all.** HD3SS3220 tops out at 5 V/3 A = 15 W and does zero PD messaging. If a 9 V/12 V contract turns out to be a requirement, the design must move to FUSB302B + PI3DBS12212 + a `tcpm` stack (+1.5 USD and firmware), and then fast charge only starts **after Linux boots** — which for a battery device that may be deeply discharged is a real regression versus today's autonomous HUSB238.
3. **Host VBUS is a new power domain on a board that has none.** Today there is no 5 V net anywhere; the BQ25895's boost output reaches only four capacitors and its enable pin is floating. Closing that path means 2.8 A-class current on a 42×42 mm 8-layer HDI: inrush into a hub, back-drive protection when a charger and a hub are both present (the BQ25895's `VBUS < BAT+VSLEEP` condition helps but must be verified), PMID capacitor ripple, and EMI from a boost running next to Wi-Fi/HaLow antennas. Budget a bench bring-up of the sourcing path on its own before integrating.

**Secondary risks worth naming:** (a) a socketed PCIe connector probably does not fit 42×42 mm — expect an FPC; (b) `PERST#`/`WAKE#` must come from the M1 pins because M0 collides with the DSI touch reset/IRQ (and the brief's AF23 attribution is wrong); (c) TX/RX **must be swapped** if PCIe is wired directly to an IC rather than to a label-consistent connector.

---

## H. Evidence index

**Local files read this session (VERIFIED)**

- `D:\CodeProjects\small-board\research\rk3562\RK3562_datasheet_LCSC.txt` — Multi-PHY, USB3 DRD, PCIe 2.1, ball names (lines 789–810, 1097–1160, 1333–1337, 1730, 1782, 1999).
- `D:\CodeProjects\small-board\research\rk3562\RK3562_TRM_V1.0_Part1.txt` — GRF_PIPEPHY registers (24901–24920, 25052–25329).
- `D:\CodeProjects\small-board\research\rk3562\RK3562_TRM_V1.0_Part2.txt` — §6.3 (44320–44330), §6.6.2 (46805–46812), §6.6.3 (46820–46830), §7.1 (46839), §10.1.1 (81622–81640).
- `D:\CodeProjects\small-board\research\rk3562\ball_map.json` (478 balls) and `pin_pairs.json`.
- `D:\CodeProjects\small-board\research\rk3562\findings.md` (PCIe 1-lane RC-only note at :165; AF23/PWR_CTRL0 collision note at :212).
- `D:\CodeProjects\small-board\research\power\rockchip_dts\rk3562.dtsi` — `usbdrd_dwc3` (923–958), `pcie2x1` (2257–2305), `combphy_pu` (2657–2671), `u2phy` (2629–2656).
- `...\rk3562-evb2-ddr4-v10.dtsi` (87–110 VBUS regulators, 470–478 phy supplies, 494–508 `maximum-speed`), `rk3562-toybrick.dtsi:523-536`, `rk3562-test1-ddr3-v10.dtsi:406-413`, `rk3562-evb.dtsi:492-531` (touch on i2c2, pwm-backlight, adc-keys), `rk3562-project.dtsi` (full).
- `D:\CodeProjects\small-board\kicad\small-board\*.kicad_sch` (13 sheets) + netlist exported with `kicad-cli sch export netlist`.
- `D:\CodeProjects\small-board\research\io\datasheets\` — `C7471904_Hynetek_HUSB238_002DD.txt`, `C80200_TI_BQ25895RTWR.txt`, `rpi_cm4-datasheet.txt`, `C132291_onsemi_FUSB302BMPX.txt`.
- `D:\CodeProjects\small-board\bom\bom-priced.csv`, `bom\BOM.md`, `docs\brief.md`.
- `D:\CodeProjects\small-board\research\rk3562\raw\ccagoni\RK3562-main\RK3562\` — `P03_SOM CONNECTOR.SchDoc`, `P09_USB HOST_USB OTG.SchDoc`, `P15_4G_5G_NVME.SchDoc` (OLE string scan).

**Remote sources fetched (VERIFIED)**

- `https://docs.rs-online.com/04cd/0900766b814f5802.pdf` — Renesas uPD720201/202 datasheet R19DS0047EJ0500 Rev 5.00.
- `https://www.asmedia.com.tw/products-list/d8cyq6FXzaUH8XJa.html` — USB4 host (ASM4242).
- `https://www.asmedia.com.tw/products-list/C64ZX59yu4sY1GW5.html` — USB4 device (ASM2464PD/PDX).
- `https://en.wikipedia.org/wiki/USB4` — protocol lineage.
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/dwc3/drd.c`
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/dwc3/core.c`
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/typec/hd3ss3220.c`
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/phy/rockchip/phy-rockchip-naneng-combphy.c`
- `https://raw.githubusercontent.com/torvalds/linux/master/drivers/usb/host/xhci-pci-renesas.c`
- LCSC part data: `https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=<C…>` for every C-number quoted (stock, package, price ladder, description). Note this is LCSC *retail*; JLCPCB's own part library may differ slightly.

**Explicit UNKNOWNs**

- **M.2 B-key and mini-PCIe pin counts are LCSC-metadata-only.** Their drawing PDFs (`C41430834.pdf`, `C3039346.pdf`, `C129018.pdf`) are **image-only — zero extractable text**, so ball count, keying and height are *not* datasheet-verified. Verify the mechanical drawing by eye before committing a footprint. (The HOAUC description string does say "67P … Right Angle" and JLCPCB's type field says "NGFF M.2 B KEY 3.2H 0.5PH".)
- **Mouser/Digi-Key pricing** for the PCIe→USB controllers was not checked; LCSC/JLCPCB only.
- **The exact maskrom strap polarity** rests on the board's own schematic note ("0R to 1V8 = maskrom"), not on a Rockchip boot-ROM document — I found no MASKROM text in TRM Part 1 or the datasheet. Confirm against the RK3562 boot flow before taping out a recovery button.
- **Whether the uPD720202 trains at Gen2 on the RK3562's Gen2 x1 link** is expected (VERIFIED: both are Gen2 x1) but not tested on hardware.
- **Thermal/EMI impact** of a 2.8 A 5 V boost next to the HaLow/Wi-Fi antennas is not analysed — flagged as a risk, not measured.