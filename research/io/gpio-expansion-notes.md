# Sheet 12 — GPIO expansion, debug UART header, MaskROM button

Working notes for `generators/sheet_12_gpio.py` (owner: gpio-sheet agent).
Sheet output: `kicad/small-board/12_gpio.kicad_sch`, A2, title
*"GPIO - expansion header nets, debug UART header, recovery button"*.

Everything below is generated — `python generators/sheet_12_gpio.py` rewrites the
`.kicad_sch`. No file in `kicad/` was hand-edited.

---

## 1. Why this sheet changed

The sheet used to place RK3562 unit 12 (the 28-ball parallel RGB / `VO_LCDC` bus,
unused because the panel is MIPI DSI), steal ball `N2` for the backlight PWM, and
put three test pads on the UART0 console. The old docstring argued *"test pads,
not a header"*.

That doctrine is superseded by the user's request for real connectors:

> "a small form factor gpio connector, a touchscreen connetcor and a power
> button/pad … Debug UART header Bootloader and kernel debugging Essential /
> Recovery/MaskROM button Recovery from corrupted eMMC Essential"

and the follow-up that scoped the daughterboard:

> "keep touchscreen on mainboard please, only gpio and pcie for daughter"

So this sheet now defines the 16 `EXP_GPIO_*` nets that the FPC `J1201` on sheet
08 carries to the daughterboard, adds a through-hole debug UART header on the
main board, and adds the recovery button. The touchscreen stays on the main board
(sheet 09); the GPIO header itself lives on the daughterboard.

**Why a 1.27 mm THT header and not 0.1 inch.** A 0.1 in 1×4 needs ~5 mm of
height and a housing cut this enclosure does not have; `PZ127-1-04-Z`
(`C5372827`, $0.05, stock 6577) is one 2.6 × 5.8 mm row, and because it is
through-hole the four pads still work as pogo targets with the header left off.

---

## 2. The 16 expansion nets

`EXP_GPIO_A0..A7` and `EXP_GPIO_B0..B7`. Ribbon order within each group is
CLK/CSN0/MOSI/MISO and TX/RX/CTS/RTS, so the group reads like a bus on the
daughter's silkscreen rather than an arbitrary smear.

| Net | Ball | Unit-12 pin name | GPIO | Alternate functions documented on the page | IO domain | J1201 pin |
|---|---|---|---|---|---|---|
| `EXP_GPIO_A0` | `Y2`  | `VO_LCDC_D15` | `GPIO3_D6` | `SPI1_CLK_M0`, `I2S2_MCLK_M1`, `RGMII_TXCLK_M0` | VCCIO6 (3.3 V) | 17 |
| `EXP_GPIO_A1` | `W2`  | `VO_LCDC_D19` | `GPIO3_D7` | `SPI1_CSN0_M0`, `UART8_CTSN_M1`, `RGMII_RXD2_M0` | VCCIO6 (3.3 V) | 18 |
| `EXP_GPIO_A2` | `AA1` | `VO_LCDC_D22` | `GPIO4_A2` | `SPI1_MOSI_M0`, `UART6_CTSN_M1`, `RGMII_TXD0_M0` | VCCIO6 (3.3 V) | 19 |
| `EXP_GPIO_A3` | `AA2` | `VO_LCDC_D23` | `GPIO4_A3` | `SPI1_MISO_M0`, `UART6_RTSN_M1`, `RGMII_TXD1_M0` | VCCIO6 (3.3 V) | 20 |
| `EXP_GPIO_A4` | `N3`  | `VO_LCDC_DEN` | `GPIO4_B6` | `SPI2_CLK_M0`, `UART3_CTSN_M0`, `I2S1_SDO3_M0` | VCCIO6 (3.3 V) | 22 |
| `EXP_GPIO_A5` | `M3`  | `VO_LCDC_VSYNC` | `GPIO4_B5` | `SPI2_CSN0_M0`, `I2C1_SDA_M1`, `UART9_RTSN_M0` | VCCIO6 (3.3 V) | 23 |
| `EXP_GPIO_A6` | `T3`  | `VO_LCDC_D12` | `GPIO3_D3` | `SPI2_MOSI_M0`, `I2C2_SDA_M1`, `UART7_RTSN_M0` | VCCIO6 (3.3 V) | 24 |
| `EXP_GPIO_A7` | `R2`  | `VO_LCDC_D11` | `GPIO3_D2` | `SPI2_MISO_M0`, `I2C2_SCL_M1`, `UART7_CTSN_M0` | VCCIO6 (3.3 V) | 25 |
| `EXP_GPIO_B0` | `W3`  | `VO_LCDC_D1` | `GPIO4_A5` | `UART1_TX_M1`, `I2C3_SCL_M1`, `PDM_SDI2_M1` | VCCIO6 (3.3 V) | 27 |
| `EXP_GPIO_B1` | `W1`  | `VO_LCDC_D8` | `GPIO4_A6` | `UART1_RX_M1`, `I2C3_SDA_M1`, `PDM_SDI3_M1` | VCCIO6 (3.3 V) | 28 |
| `EXP_GPIO_B2` | `V3`  | `VO_LCDC_D16` | `GPIO4_B0` | `UART1_CTSN_M1`, `UART6_RX_M1`, `PDM_SDI1_M1` | VCCIO6 (3.3 V) | 29 |
| `EXP_GPIO_B3` | `V2`  | `VO_LCDC_D9` | `GPIO4_A7` | `UART1_RTSN_M1`, `UART6_TX_M1`, `PDM_SDI0_M1` | VCCIO6 (3.3 V) | 30 |
| `EXP_GPIO_B4` | `AC1` | `VO_LCDC_D2` | `GPIO4_B2` | `UART9_TX_M0`, `RGMII_MDC_M0` | VCCIO6 (3.3 V) | 32 |
| `EXP_GPIO_B5` | `AC2` | `VO_LCDC_D18` | `GPIO4_B3` | `UART9_RX_M0`, `RGMII_MDIO_M0` | VCCIO6 (3.3 V) | 33 |
| `EXP_GPIO_B6` | `AA3` | `VO_LCDC_D0` | `GPIO4_A4` | `PWM13_M0`, `RGMII_TXEN_M0` | VCCIO6 (3.3 V) | 34 |
| `EXP_GPIO_B7` | `U2`  | `VO_LCDC_D21` | `GPIO4_A1` | `PWM12_M0`, `I2S2_LRCK_M1`, `RGMII_RXCLK_M0` | VCCIO6 (3.3 V) | 35 |

`DSI_PWM` stays on `N2` (`VO_LCDC_D4`) — the panel backlight, consumed on
sheet 09.

### Group layout (this is what the daughter's designer sees)

* **A0..A3 — a complete SPI1 bus** (`CLK`/`CSN0`/`MOSI`/`MISO`, M0 muxing).
* **A4..A7 — a complete SPI2 bus** (`CLK`/`CSN0`/`MOSI`/`MISO`, M0 muxing),
  and A5/A6/A7 additionally carry `I2C1_SDA_M1` / `I2C2_SDA_M1` /
  `I2C2_SCL_M1` so A6+A7 alone can be a second I2C.
* **B0..B3 — a complete UART1 (M1) with hardware flow control**
  (`TX`/`RX`/`CTSN`/`RTSN`). B2/B3 can equally be `UART6` (`RX`/`TX`, M1).
* **B4/B5 — a second UART: `UART9_M0` TX/RX.**
* **B6/B7 — two PWMs: `PWM13_M0` and `PWM12_M0`.**

That gives the daughter two SPIs, two UARTs (one with flow control), one I2C
(minimum, two more available by re-muxing A5/A6/A7) and two PWMs without
touching another net. Everything is a plain 3.3 V GPIO if the daughter does not
mux anything.

### The `_d` suffix

Every chosen ball's datasheet name ends in `_d`, which per the RK3562 pin-name
convention means **the ball has an internal pull-DOWN**. A daughter that needs a
defined HIGH at reset must add its own pull-up; it cannot rely on the pad. This
is stated on the page so the daughter's designer is not surprised by a floating
input reading low.

### IO domain — why all 16 are 3.3 V, and the caveat

`[INFERRED from TRM per-pin spellings]` — not a datasheet table read:

```
VCCIO1 = GPIO3_A1..B1
VCCIO2 = (no GPIO ball; GMAC only)
VCCIO3 = GPIO1_B5/B6
VCCIO4 = GPIO1_C1..D6
VCCIO5 = GPIO3_B2..C1
VCCIO6 = GPIO3_C5..D6, GPIO4_A1..B6
```

`generators/sheet_01_soc.py:130-137` ties `VCCIO5` and `VCCIO6` to `VCC_3V3`
(through 0 Ω links) and `VCCIO3`/`VCCIO4` to `VCC_1V8`:

```
("VCCIO1","VCC_3V3","GPIO3: I2S0/PDM to 3V3 logic")
("VCCIO2","VCC_3V3","no GPIO ball - GMAC bank, unused")
("VCCIO3","VCC_1V8","GPIO1_A/B: eMMC HS400")
("VCCIO4","VCC_1V8","GPIO1_C/D: Wi-Fi SDIO SDR104")
("VCCIO5","VCC_3V3","GPIO3_B/C spare")
("VCCIO6","VCC_3V3","GPIO3_C/D, GPIO4 spare")
```

All 16 selections are `GPIO3_C5..D7` or `GPIO4_A1..B6`, i.e. inside VCCIO6
(3.3 V) — `GPIO4_A1` (`U2`) and `GPIO4_B6` (`N3`) are the two the note places in
VCCIO6 explicitly. **The page states the inference and says to confirm against
`poc_vccio<n>_vd` in the final bring-up.**

The 11 unit-12 balls left as `no_connect` are `U1`, `N1`, `P2`, `R1`, `AB3`,
`AB2`, `T2`, `Y3`, `M2`, `P3`, `R3` — either 1.8 V-domain-adjacent functions
we do not want on a 3.3 V ribbon (I2S1/TDM and PDM), or clocks we would rather
not hand to a daughter board (`CAM_CLK1_OUT_M1`, `ETH_CLK_25M_OUT_M0`,
`PDM_CLK0/1_M1`), or second copies of UARTs already exposed. 16 + `N2` + 11 = 28.

**No ball is reused from another sheet.** Checked `sheet_09_display.py`,
`sheet_10_camera.py`, `sheet_11_audio.py`, `sheet_01_soc.py`: the only unit-12
ball referenced anywhere else is `N2` (this sheet). One false positive to note —
`sheet_05_emmc.py:70` has `VCCQ = ["C6","M4","N4","P3","P5"]`, which is the
**eMMC device's own BGA ball `P3`**, not SoC ball `P3`. `U1` hits across the
tree are the reference designator, not the ball.

---

## 3. Debug UART header `J1301`

`pz127_1x04:PZ127-1-04-Z` = LCSC `C5372827`, MPN `PZ127-1-04-Z`, 1×4,
**1.27 mm through-hole**.

Footprint passed is `pz127_1x04:HDR-TH_4P-P1.27-V-M` — the real vendored
filename. The LCSC listing spells it `HDR-TH_4P-P1.27-M-LI-1X4P`, which has no
file in `kicad/parts/pz127_1x04.pretty`; because `fp_resolve.resolve()` falls
back to "the vendored library with exactly one footprint", passing the wrong
spelling would have silently resolved to the right file and hidden the mistake.

| Pin | Net | Notes |
|---|---|---|
| 1 | `VCC_3V3` | **3.3 V, not 1.8 V** — see below |
| 2 | `UART0_TX_M0` | SoC ball `AE20` / `GPIO0_D1` |
| 3 | `UART0_RX_M0` | SoC ball `AF20` / `GPIO0_D0` |
| 4 | `GND` | |

`TP103` (GND probe pad, `TestPoint:TestPoint_Pad_1.0x1.0mm`) is kept — a UART
ground clip needs somewhere to land that is not the header's own pin 4.
`TP101`/`TP102` (the old TX/RX pads) are **removed**; the header replaces them.

### Why pin 1 is `VCC_3V3` and not `VCC_1V8`

`UART0_TX_M0`/`UART0_RX_M0` are `GPIO0_D1`/`GPIO0_D0`, which live in the
**PMUIO0** domain. `generators/nets.py:111-112` maps `("PMUIO0", "VCC3V3_PMU")`
and `("PMUIO1", "VCC3V3_PMU")`, and `generators/sheet_01_soc.py` states in a
comment *"GPIO0 is PMUIO0 (3.3 V only)"*. So the console is **3.3 V logic**, and
the page says so explicitly:

> "It is 3.3 V, not 1.8 V: GPIO0 rides PMUIO0, which sheet 01 ties to
> VCC3V3_PMU (nets.py:111), and VCCIO1/5/6 to VCC_3V3. So pin 1 carries
> VCC_3V3 and an ordinary 3.3 V USB-UART adapter (CP2102, CH340, FT232) plugs
> straight in — no level shifter, no 1.8 V adapter needed."

The brief's instruction was "if sheet 01 says PMUIO0 is 3.3 V then use
`VCC_3V3` and say so" — sheet 01 does, so that is what happened. The level-shifter
warning in the brief is therefore **not** applicable and is replaced with the
positive statement above; the header is 3.3 V and an off-the-shelf adapter works.

---

## 4. Recovery / MaskROM button `SW1301`

### Polarity — verified against the code, twice

The RK3562 has no MaskROM pin. Recovery is a boot strap on `SARADC0_IN1`
(ball `F26`), net `RECOVERY_N`.

`generators/sheet_01_soc.py:288-291` draws it as
`S.series_res("RECOVERY_N", "GND", "10k", ref("R"), …)` with
`SYS_OVR = {"F26": "RECOVERY_N"}`. That is `R116 10 kΩ` **to GND**, i.e.
**pulled DOWN** — the normal eMMC-boot default, and maskrom is entered by
sampling the pin **HIGH** at power-up.

⇒ **The button pulls UP.** This matches the brief. The netlist confirms it end
to end: `RECOVERY_N` has `R116.1`, `SW1301.1`, `SW1301.4`, `U1.F26` — four nodes
across sheets 01 and 12.

### Wiring

```
VCC_1V8 ──[ R1301  1kΩ ]── RECOVERY_PU ── SW1301 (pins 2,3) ──┐
                                                              ├── RECOVERY_N ── U1.F26 / R116 10k ── GND
                                        SW1301 (pins 1,4) ────┘
```

* `SW1301` = `TS-1187A:TS-1187A-B-A-B` = LCSC `C318884`, the same part as the
  power button `SW401` on sheet 04, so no new library was needed. Both contacts
  are wired in parallel (1+4 → `RECOVERY_N`, 2+3 → `RECOVERY_PU`) so either
  closing releases the strap.
* `R1301` = 1 kΩ series resistor, `Device:R_Small`, pins `1 = VCC_1V8`,
  `2 = RECOVERY_PU`.
* The two halves are joined **by net name**, not by a drawn wire; the section
  comment in the generator records that.

### Why the 1 kΩ is there (this note was wrong once — corrected)

First draft claimed a bare switch would "short the rail to GND through the
switch (~180 mA)". That is wrong: with only `R116` the pin sinks
1.8 V / 10 kΩ = **0.18 mA**, which the rail does not care about.

The real reason is the **runtime** case: `F26` is also `SARADC0_IN1`, so if the
SoC ever drives that pad low, a bare switch would put the 1.8 V rail directly
onto a driven-low pad. 1 kΩ caps that at 1.8 mA.

Divider check while the button is held: `1k + 10k` from 1.8 V leaves
**1.64 V** at the pin — still above the 1.8 V-domain `VIH` (≈1.26 V), so the
strap reads HIGH and the 1 kΩ beats the 10 kΩ by 10:1.

### Why `VCC_1V8` and not `VCC_3V3`

`F26` is an analog pad. The die has a dedicated `SARADC0_AVDD_1V8` ball
`1E14` (`research/rk3562/pin_names.json`; `generators/nets.py:120` maps
`("SARADC0_AVDD_1V8", "VCCA_1V8")`), i.e. the SARADC block is a 1.8 V domain.
3.3 V would over-drive the pad even though the digital level looks identical.
The page states this.

### Page procedure

> "hold SW1301, apply power, release. The boot ROM enumerates the USB OTG port
> (sheet 08) as the rockusb / MaskROM device. Releasing before power-up returns
> to normal eMMC boot."

---

## 5. Power button — deliberately not duplicated

`SW401` already exists on sheet 04 on `PMIC_PWRON`
(`generators/sheet_04_power.py:322-325`, `TS-1187A-B-A-B`,
`wire({"1":"PMIC_PWRON","2":"GND","3":"GND","4":"PMIC_PWRON"})`). A note on this
sheet says where it is and that it is a PMIC power-key event (a **power cycle**),
not the maskrom strap — holding it does not put the SoC into download mode,
because the two functions are on different pins.

---

## 6. Netlist evidence (assembled root netlist)

`kicad-cli sch export netlist -o work/root.net kicad/small-board/small-board.kicad_sch`
then `research/io/check_root_netlist.py work/root.net` → **PASS**. All 16 EXP
nets are two-node nets through `J1201` (sheet 08 landed the FPC after this sheet
was first written), with every ball landing where the table above says:

```
EXP_GPIO_A0   J1201 pins 17    all=[('J1201','17'), ('U1','Y2')]
EXP_GPIO_A1   J1201 pins 18    all=[('J1201','18'), ('U1','W2')]
EXP_GPIO_A2   J1201 pins 19    all=[('J1201','19'), ('U1','AA1')]
EXP_GPIO_A3   J1201 pins 20    all=[('J1201','20'), ('U1','AA2')]
EXP_GPIO_A4   J1201 pins 22    all=[('J1201','22'), ('U1','N3')]
EXP_GPIO_A5   J1201 pins 23    all=[('J1201','23'), ('U1','M3')]
EXP_GPIO_A6   J1201 pins 24    all=[('J1201','24'), ('U1','T3')]
EXP_GPIO_A7   J1201 pins 25    all=[('J1201','25'), ('U1','R2')]
EXP_GPIO_B0   J1201 pins 27    all=[('J1201','27'), ('U1','W3')]
EXP_GPIO_B1   J1201 pins 28    all=[('J1201','28'), ('U1','W1')]
EXP_GPIO_B2   J1201 pins 29    all=[('J1201','29'), ('U1','V3')]
EXP_GPIO_B3   J1201 pins 30    all=[('J1201','30'), ('U1','V2')]
EXP_GPIO_B4   J1201 pins 32    all=[('J1201','32'), ('U1','AC1')]
EXP_GPIO_B5   J1201 pins 33    all=[('J1201','33'), ('U1','AC2')]
EXP_GPIO_B6   J1201 pins 34    all=[('J1201','34'), ('U1','AA3')]
EXP_GPIO_B7   J1201 pins 35    all=[('J1201','35'), ('U1','U2')]
```

Other sheet-12 nets:

```
UART0_TX_M0   nodes=2  [('J1301','2'), ('U1','AE20')]
UART0_RX_M0   nodes=2  [('J1301','3'), ('U1','AF20')]
RECOVERY_N    nodes=4  [('R116','1'), ('SW1301','1'), ('SW1301','4'), ('U1','F26')]
DSI_PWM       nodes=2  [('J901','26'), ('U1','N2')]
GND           J1301 pin 4, TP103 pin 1        (rail, many nodes)
VCC_3V3       J1301 pin 1                     (rail, many nodes)
VCC_1V8       R1301 pin 1                     (rail, many nodes)
/RECOVERY_PU  R1301 pin 2, SW1301 pins 2 and 3 (local to this sheet, 3 nodes)
```

`/RECOVERY_PU` is intentionally sheet-local — it never leaves sheet 12, so a
global label would be noise.

---

## 7. Verification performed

| Check | Command | Result |
|---|---|---|
| generator runs | `python generators/sheet_12_gpio.py` | exit 0, `wrote …12_gpio.kicad_sch` |
| sheet-12 unit test | `python generators/test_sheet12.py` (KiCad python) | `PASS` — 16/16 EXP bound, 22 global names, 11 no-connects, J1301/SW1301/R1301/TP103 present, TP101/TP102 gone, DSI_PWM == `[('U1','N2')]` |
| page geometry | `python research/io/check_page_bounds.py` | `texts: 137  symbols: 7`, 0 outside A2 usable area, 0 same-row text collisions, 0 text-over-symbol collisions, `extent x 40.64..410.00  y 50.80..393.50` |
| assembled netlist | `python research/io/check_root_netlist.py work/root.net` | `PASS` |
| PDF | `kicad-cli sch export pdf -o work/s12.pdf …12_gpio.kicad_sch` | `Plotted … Done.`, A2 |
| ERC (this sheet alone) | `kicad-cli sch erc --severity-all -o work/s12-erc.rpt …12_gpio.kicad_sch` | 36 violations, all classified below |
| ERC (root) | `kicad-cli sch erc --severity-all -o work/root-erc.rpt …small-board.kicad_sch` | 8 violations attributed to this sheet, all `pin_to_pin` warnings |
| project verifier | `python generators/verify_project.py work/root.net` | no finding mentions sheet 12 (all 22+3 remaining items are the sheet-01/04 local-vs-global split and `USB_HOST_DN/DP`) |

**Green gate — full re-run after the final edit.** Nothing here is a stale
result: the generator was re-run, the root netlist re-exported, and every check
re-executed in one pass. `generator=0`, `pdf=0`, `netlist export=0`,
`test_sheet12=PASS`, `check_page_bounds=0`, `check_root_netlist=PASS`,
`verify_project` clean for sheet 12.

Project plumbing tests also run green with the KiCad interpreter:
`test_label_attach`, `test_multiunit`, `test_sch_emitter`, `test_xform`,
`test_label_matrix`, `test_local_across_sheets`, `test_rk3562_symbol` (all
exit 0). `test_bom_parts.py` fails, and it is **pre-existing and outside my
scope**: it reads `bom/bom-priced.csv`, which at HEAD (`52eca34`) already lacks
`J1301`/`SW1301`/`J1201`/`U1201`/`U1202`. `git status` shows I changed no file
that test reads. Regenerating the BOM belongs to the BOM owner (the parts are
already in `make_bom.py`'s identity table).

### ERC classification (sheet 12)

All 8 remaining items are `pin_to_pin` **warnings**, and every one is an
unavoidable consequence of using `Unspecified`-type passive part pins:

* `J1301` pin 1 ↔ power symbol `#PWR0298` (`VCC_3V3`) — header pin to power symbol.
* `J1301` pins 2/3 ↔ `U1.AE20/AF20` — header pin (Unspecified) to Bidirectional.
* `J1301` pin 4 ↔ power symbol GND.
* `SW1301` pins 1↔4 and 2↔3 — the two parallel contacts, both Unspecified.
* `SW1301` pin 3 ↔ `R1301` pin 2 (Passive).
* `SW1301` pin 4 ↔ `U1.F26` (`SARADC0_IN1`, Input) — the strap.

The standalone-sheet ERC additionally reports `global_label_dangling` (the nets
do have counterparts on other sheets; ERC on one sheet in isolation cannot see
them), `footprint_link_issues` / `lib_symbol_issues` (`pz127_1x04` and
`TS-1187A` are not in `kicad/small-board/fp-lib-table`, which
`generators/make_tables.py` writes — the assembled project resolves them), and
`missing_unit` / `missing_*_pin` for `U1` (its other units live on other sheets).
None of those appear in the root ERC.

---

## 8. Assumptions and open items

1. **`[INFERRED]` VCCIO domain map.** The `VCCIO1..6 → GPIO range` split comes
   from the TRM's per-pin name spellings, not a datasheet table. All 16 picks sit
   in VCCIO6, which sheet 01 ties to `VCC_3V3`. Confirm against `poc_vccio<n>_vd`
   at bring-up.
2. **`_d` = internal pull-down** is likewise a naming-convention reading. The page
   tells the daughter's designer to assume it; if it is wrong the failure mode is
   a floating input the daughter should be pulling anyway.
3. **Ribbon pin order on `J1201` was chosen by the sheet-08 owner**, not by me.
   I verified the mapping in the netlist and it matches the group layout, but I do
   not own that file; if sheet 08 re-orders the ribbon, the EXP net names still
   follow the balls, so only the physical pin numbers in the table would go stale.
4. **UART0 is 3.3 V**, per `nets.py:111-112` and sheet 01's comment. If PMUIO0 is
   ever re-sourced to 1.8 V, `J1301` pin 1 must change to `VCC_1V8` and the page
   note about adapters must be restored to the level-shifter warning.
5. **TP101/TP102 removed.** Nothing electrically depended on them
   (`generators/verify_project.py:45` lists them only in the `SINGLE_OK`
   allowance; `generators/placement.py:137` lists them in a packing order). The
   BOM regenerates from the schematic, so `bom/*.csv` will drop them on the next
   `make_bom.py` run.

## 9. Cross-sheet defects found while verifying (NOT my scope — reported)

These are outside `sheet_12_gpio.py`; recorded here so the lead has the evidence
in one place.

* **22 nets exist twice in the assembled netlist** — one sheet-local copy
  (`/01 SoC - power, clock, system/<NAME>`) holding only the SoC pin, and one
  global copy holding the peripheral. They never merge: this project's own
  `generators/test_local_across_sheets.py` proves KiCad does not merge
  local↔global across sheets, and only same-sheet local+global bridging works.
  Affected: `BT_UART_CTS/RTS/RX/TX`, `CAM_SCL/SDA`, `DSI_RESET_N`, `DSI_SCL/SDA`,
  `DSI_TE`, `HALOW_BUSY/CSN/IRQ/MISO/MOSI/RESET_N/SCK/WAKE`, `PMIC_CLK32K`,
  `PMIC_SCL`, `PMIC_SDA`, `SYS_RESET_N` (plus `PMIC_PWRON`, `USB_DN`, `USB_DP`
  local on sheet 04). Root cause: `soc_pins.wire_soc_unit()` and
  `Sheet.pin_label()` both emit `S.label()`, and `Part.global_nets` is honoured
  only by `Part.label()`. `generators/verify_project.py` already fails on this.
* `USB_HOST_DN` / `USB_HOST_DP` are single-node on `U1.AE26`/`AE27`.
* `kicad-cli sch export netlist` on the root prints
  `Warning: schematic has annotation errors` — pre-existing, another sheet's
  annotation order.
* `generators/sheet_01_soc.py` page text still said *"1.5 Mbaud, 1V8 levels -
  test pads TP101/TP102 on sheet 12"* (stale: pads replaced by `J1301`, level is
  3.3 V) and *"ground SARADC0_IN1 to force maskrom"* (wrong: the 10 kΩ is
  already a pull-to-GND; grounding it would boot maskrom forever). Both reported
  to the lead, who owns that file.