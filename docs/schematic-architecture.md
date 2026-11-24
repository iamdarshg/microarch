# Schematic architecture

## Why this document exists

The brief asks for schematics that look human-authored when opened in KiCad
(m00037). That rules out a flat sheet with 478 SoC pins in a row, and it rules
out auto-router-looking output: net spaghetti, every pin duct-taped to a long
wire, decoupling rows of identical caps with auto-assigned references.

The architecture below is what a person doing this job would actually build, and
it is also the only one that keeps a 478-ball BGA reviewable.

## Sheet structure

Root sheet holds sheet symbols only and the block diagram notes. All
cross-sheet connectivity is by **global label**, verified working
(`generators/test_hier.py`: `SHARED_NET` merges R1.1 and R2.1 across sheets,
private labels stay private).

| # | Sheet | Contents |
|---|-------|----------|
| 1 | `01_soc` | RK3562 power units + de-coupling, all rails, 24 MHz, 32 kHz, nPOR, boot straps |
| 2 | `02_ddr` | 2 × MT41K512M16 DDR3L, VTT termination, address/command + data lanes |
| 3 | `03_pmic` | RK809-5 rails, output networks, sequence, I2C0, PWRON/RESET |
| 4 | `04_charger` | USB-C, HUSB238, BQ25895, cell, CW2015 gauge, OTG path |
| 5 | `05_emmc` | KLM8G1GETF, HS400, DS pull-down, level detail |
| 6 | `06_wifi` | AP6256, 37.4 MHz crystal, SDIO1, BT UART1, antenna |
| 7 | `07_halow` | HT-HC01 V2, SDIO/SPI 0 Ω option, FEM rail, antenna |
| 8 | `08_usb` | USB2 mux, VBUS detect divider, ID, ESD |
| 9 | `09_display` | DSI FPC, backlight, touch I2C |
| 10 | `10_camera` | CSI FPC, RPi-compatible 22-pin, I2C |
| 11 | `11_audio` | MAX98357A, speaker, PDM mic |
| 12 | `12_gpio` | spare GPIO header, LEDs, buttons, test points |
| 13 | `13_powerin` | rails distribution / tie sheet, PWR_FLAGs |

## The idioms, and why each one matters

1. **Stub + label, not wire.** On a BGA, running a wire from ball 1A1 to the
   DRAM would cross the whole sheet. Instead each pin gets a 2.54 mm stub and
   the net name is written on it. This is `Sheet.pin_label()`.
2. **Rails are labels repeated per pin, not a bus.** Each `VDD_CPU_n` ball gets
   its own stub labelled `VDD_CPU`. A drawn rail wire with 6 taps looks wrong
   and breaks when a sheet is edited.
3. **Decoupling caps in tidy rows with their own rail+ground symbols**, one
   label per cap, values mixed 10 µF / 1 µF / 100 nF as the datasheet requires.
4. **Power symbols only where a rail crosses a sheet boundary**, so the reader
   sees the rail physically arrive.
5. **Deliberate reference numbering by block** (R1xx = SoC area, R2xx = DDR,
   R3xx = PMIC, R4xx = charger, R5xx = storage, R6xx = wireless, R7xx = audio,
   R8xx = connectors), which is how humans keep a large BOM navigable.
6. **Notes and tables on the sheet** where a reader needs the constraint stated
   (e.g. "VTT = VDDQ/2 = 0.675 V, keep nets < 50 mm"), not in a separate doc.

## Verification gates

Each sheet must pass, in this order:

1. `check_symbol_grid.py` — every pin on the 1.27 mm grid (574 once were not).
2. `check_part_integrity.py` — symbol pin set == footprint pad set.
3. `kicad-cli sch erc` — zero errors, with a written justification for every
   remaining warning.
4. Netlist round-trip — expected nets exist with the expected pin counts.

## Bugs this architecture already survived

* **Off-grid pins** (574 of them): body width derived from text length put every
  pin a quarter grid off, so no wire could attach. Caught by
  `check_symbol_grid.py` after a multi-unit test failed to netlist.
* **Mirror order**: KiCad mirrors in screen space *after* rotation. Caught by
  netlist round-trip (`test_xform.py`, now 8/8).
* **Global labels across sheets**: assumed, then proven (`test_hier.py`).
* **Multi-unit parts across sheets**: assumed, then proven
  (`test_multiunit.py`).
