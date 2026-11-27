# IMU + Compass sourcing — RK3562 small-board

Scope: pick a 6-axis IMU and a 3-axis magnetometer for the existing RK3562 board, both on I2C,
both in stock at LCSC in quantity ≥ 1000, both cheap. Nothing outside this file was modified.

All LCSC rows below come from `research/io/tools/jlc.ps1` → `Search-Jlc`, i.e. the JLCPCB mirror of the
LCSC catalogue, read on 2026-11-27/28. `Stock` is reproduced **exactly as the API printed it**. Prices are
USD for qty 1 and qty 100. Confidence tags: `[VERIFIED]` = read in a returned row or a datasheet I opened;
`[INFERRED]` = deduced, with the premise stated; `[UNCONFIRMED]` = could not establish.

**Reading the tables:** `Stock`, `USD1`, `USD100` and `Package` are `[VERIFIED]` for every row — they come straight
from the returned API rows. The `I2C addr` and `Supply V` columns are only `[VERIFIED]` for the nine parts whose
datasheets I actually opened: **LSM6DSO, LSM6DSL, QMI8658B, QMI8658A, ICM-42670-L, BMI270, BMM150, MMC5603NJ,
AK09918C**. For every other row those two columns are **`[UNCONFIRMED]`** — typical family values I did not verify,
listed only so the reader can see why a part was rejected. Do not route a board against an unverified column.

**Beware the assembly-placeholder rows.** For several MPNs the catalogue returns a *second* row with **stock 0** and a
nonsense price such as **$0.04 / $0.02** (e.g. `QMI8658B-A / JLCPCB Assembly`, `BST-BMM150`, and a bare row for
`MMC5603NJ`). Those are JLCPCB assembly-service entries, **not the part** — do not read them as a cheap price or as
evidence of a stock-out. The row quoted in every table below is the one whose `Type` is a normal component row and
carries the real stock figure. `[VERIFIED]` — observed in the raw `Search-Jlc` output for C5380158, C171681, C404328.

---

## Recommendation

Buy **`C5122483` (ST LSM6DSOETR3, LGA-14 2.5 × 3.0 mm, stock 17,229, $1.77 @1 / $1.01 @100)** as the IMU and
**`C171681` (Bosch BMM150, WLCSP-12 1.56 × 1.56 mm, stock 16,196, $1.30 @1 / $0.85 @100)** as the compass, on the
free **I2C1** bus at balls `AE17`/`AF18`, with the IMU at **0x6A** (`SDO/SA0` → GND) and the compass at **0x10**
(`CSB` → GND, `SDO` → GND, `PS` → VDDIO). Both parts run from `VCC_3V3` (IMU: VDD 1.71–3.6 V, VDD_IO 1.62–3.6 V;
BMM150: VDD 1.62–3.6 V, VDDIO 1.2–3.6 V), both fit the ≤ 3 × 3 mm preference, and addresses do not collide.
**Total: $3.07 at qty 1, $1.86 at qty 100.** `[VERIFIED]` for every number in this paragraph (stock/prices from
two independent `Search-Jlc` reads; pin and address facts from the two datasheets cited in §3).

The reason this pair wins over the strictly cheaper pair (`C5380158` QMI8658B + `C404328` MMC5603NJ, **$1.79 @1 /
$1.18 @100**) is driver support, not price: **both chosen parts have mainline Linux drivers** (`st_lsm6dsx` and
`bmc150_magn`), and **neither cheap alternative does** — `drivers/iio/imu/` in mainline has no `qmi8658` directory,
and `drivers/iio/magnetometer/` has no MMC5603 driver. `[VERIFIED]` — see §5. On an RK3562 board that difference is
worth $1.28 at qty 1. If firmware effort is free and BOM is not, §2 gives the cheap pair with its full numbers.

---

## 1. Table of every candidate examined

### 1a. 6-axis IMUs

| Part | LCSC | Package | Stock | USD1 | USD100 | I2C addr | Supply V | Why / why not |
|---|---|---|---|---|---|---|---|---|
| **LSM6DSOETR3** | **C5122483** | LGA-14 (2.5×3) | **17,229** | **1.77** | **1.01** | 0x6A (SA0=0) / 0x6B (SA0=1) | VDD 1.71–3.6; VDD_IO 1.62–3.6 | **CHOSEN.** Mainline `st_lsm6dsx` binds `st,lsm6dso`. Meets every constraint. `[VERIFIED]` |
| QMI8658B | C5380158 | LGA-14 (2.5×3) | 7,309 | 1.50 | 0.95 | 0x6A (SA0 high/float) / 0x6B (SA0 low) | 1.71–3.6 both rails | Cheapest good 6-axis. **No mainline driver.** Pin 10 `RESV` must not be tied low. `[VERIFIED]` |
| ICM-42670-L | C49073546 | LGA-14 (2.5×3) | 6,417 | 1.15 | 1.15 | 0x68 (AP_AD0=0) / 0x69 (AP_AD0=1) | VDD 1.71–3.6; VDDIO 1.71–3.6 | **Cheapest at qty 1 of any part in this table ($1.15), but no mainline driver** — `inv_icm42600` covers 42600/02/05/22/31/86/88 only, and `inv_icm42607` covers 42607/42607P. 42670 is absent from both. At qty100 it is $1.15, i.e. dearer than QMI8658B's $0.95. `[VERIFIED]` |
| LSM6DS3TR-C | C967633 | LGA-14 | 160 | 1.32 | 0.86 | 0x6A/0x6B | 1.71–3.6 | **Stock 160 < 1000 — procurement failure.** Mainline driver exists (`st,lsm6ds3tr-c`). `[VERIFIED]` |
| LSM6DS3TR | C95230 | LGA-14 | 487 | 2.05 | 1.40 | 0x6A/0x6B | 1.71–3.6 | **Stock 487 < 1000.** `[VERIFIED]` |
| LSM6DSLTR | C126672 | LGA-14 (2.5×3) | 20,000 | 2.56 | 1.77 | 0x6A/0x6B | 1.71–3.6 | In stock and driver-backed, but **75% dearer than LSM6DSOETR3 at qty100** ($1.77 vs $1.01) for the same class of part. Rejected on price only. `[VERIFIED]` |
| LSM6DSOTR | C2655100 | LGA-14 (2.5×3) | 21,657 | 3.95 | 2.54 | 0x6A/0x6B | 1.71–3.6 | The suffix-`TR` tray/reel variant is **2.5× the price of C5122483** for the same die. Rejected on price. `[VERIFIED]` |
| LSM6DSOXTR | C481766 | LGA-14 | 10,422 | 3.64 | 2.59 | 0x6A/0x6B | 1.71–3.6 | Driver `st,lsm6dsox` ✓, but 2.6× the price. Rejected. `[VERIFIED]` |
| LSM6DSO32TR | C1864162 | LGA-14 | 661 | — | — | 0x6A/0x6B | 1.71–3.6 | **Stock 661 < 1000.** `[VERIFIED]` |
| LSM6DSO32XTR | C3663738 | LGA-14 | 349 | — | — | 0x6A/0x6B | 1.71–3.6 | **Stock 349 < 1000.** `[VERIFIED]` |
| LSM6DSOWTR | C2829074 | LGA-14 | 74 | 2.28 | 1.60 | 0x6A/0x6B | 1.71–3.6 | **Stock 74 < 1000.** `[VERIFIED]` |
| LSM6DSTTR | C5267393 | — | **0** | — | — | 0x6A/0x6B | 1.71–3.6 | **Stock 0 — rejected.** `[VERIFIED]` |
| LSM6DSVDTR | C46570983 | LGA-14 | 5,256 | 1.75 | 1.16 | 0x6A/0x6B | 1.71–3.6 | Driver `st,lsm6dsv` ✓ and price is close to the pick, but `st,lsm6dsv` was added late; LSM6DSO is the lower-risk bind. Viable alternate. `[VERIFIED]` price, `[INFERRED]` risk |
| LSM6DSVQTR | C17496470 | field `-` (unpublished) | 12,030 | 2.41 | 1.61 | 0x6A/0x6B | 1.71–3.6 | Package not published in the row → cannot confirm ≤3×3. Rejected as unverifiable. `[UNCONFIRMED]` package |
| LSM6DSVTR | C5267399 | LGA-14 | 5,086 | 6.01 | 4.40 | 0x6A/0x6B | 1.71–3.6 | 4.4× the price. Rejected. `[VERIFIED]` |
| ISM330DHCXTR | C2655101 | LGA-14 (2.5×3) | 7,558 | 5.45 | 3.57 | 0x6A/0x6B | 1.71–3.6 | Driver `st,ism330dhcx` ✓ but industrial-grade and 3.5× the price. Rejected. `[VERIFIED]` |
| BMI270 | C2836813 | LGA-14 (2.5×3) | 16,749 | 2.39 | 1.33 | 0x68 (SDO→GND) / 0x69 (SDO→VDDIO) | VDD 1.71–3.6; VDDIO 1.2–3.6 | Strong candidate, mainline `bmi270` ✓, but **requires an 8 kB config blob burst-written on every power-up** (`request_firmware` → `fw_name`), so it needs a firmware file in the rootfs. Pricier than the pick and adds an init dependency. Rejected on that combination. `[VERIFIED]` |
| BMI160 | C94021 | LGA-14 (2.5×3) | **0** | 3.94 | 3.42 | 0x68/0x69 | 1.71–3.6 | **Stock 0 — rejected.** `[VERIFIED]` |
| BMI088 | C194919 | LGA-16 (**3×4.5**) | 15,003 | 6.04 | 4.09 | 0x18/0x19 (accel), 0x68/0x69 (gyro) | 1.71–3.6 | **Exceeds the 3×3 mm preference** and is 4× the price. Rejected. `[VERIFIED]` |
| ICM-42688-P | C1850418 | LGA-14 | 2,908 | 26.73 | 25.40 | 0x68/0x69 | 1.71–3.6 | **$25.40 at qty100 — absurd for this board.** Rejected. `[VERIFIED]` |
| ICM-42688-P (HXY) | C46550687 | LGA-14 | 2,225 | 3.57 | 2.48 | 0x68/0x69 | 1.71–3.6 | Re-spin by a third party; `st`/`inv` driver binds `icm42688` ✓ but 2.5× price. Rejected. `[VERIFIED]` |
| ICM-42688-P (TOKMAS) | C54308212 | LGA-14 | 5,366 | 2.79 | 1.96 | 0x68/0x69 | 1.71–3.6 | Second-source re-spin; again 2× the pick. Rejected. `[VERIFIED]` |
| ICM-42670-P | C3288646 | LGA-14 (2.5×3) | 846 | 2.16 | 1.57 | 0x68/0x69 | 1.71–3.6 | **Stock 846 < 1000**, and no mainline driver for 42670. Rejected. `[VERIFIED]` |
| QMI8658A | C3021082 | LGA-14 | 8,108 | 1.99 | 1.40 | 0x6A (SA0=1) / 0x6B (SA0=0) | 1.71–3.6 | Dearer than QMI8658B for the same family. No mainline driver. Rejected. `[VERIFIED]` |
| QMI8658C | C2842151 | LGA-14 | **0** | — | — | 0x6A/0x6B | 1.71–3.6 | **Stock 0 — rejected.** `[VERIFIED]` |
| SH3001 | — | — | **none stocked** | — | — | — | — | **No LCSC entry with stock > 0 at all** on multiple spellings. Cannot be sourced. Rejected. `[VERIFIED]` (absence of a stocked row) |
| MPU-6500 | C50278 | QFN-24 | 74 | 5.34 | 3.84 | — `[UNCONFIRMED]` | — `[UNCONFIRMED]` | **Stock 74** and expensive. Rejected. `[VERIFIED]` stock/price |

### 1b. 3-axis magnetometers / compasses

| Part | LCSC | Package | Stock | USD1 | USD100 | I2C addr | Supply V | Why / why not |
|---|---|---|---|---|---|---|---|---|
| **BMM150** | **C171681** | WLCSP-12 (1.56×1.56) | **16,196** | **1.30** | **0.85** | **0x10** (CSB→GND, SDO→GND) | VDD 1.62–3.6; VDDIO 1.2–3.6 | **CHOSEN.** Mainline `bmc150_magn` binds `bosch,bmm150`. No clash with 0x6A. `[VERIFIED]` |
| MMC5603NJ | C404328 | WLP-4 (0.8×0.8) | 17,941 (earlier read 17,953) | 0.29 | 0.23 | 0x30 | 1.62–3.6 (single supply) | **Cheapest by 4.5×** ($1.30 vs $0.29 at qty1), and the smallest. **No mainline driver** in `drivers/iio/magnetometer/` (no `mmc5603.c`; Makefile lists `mmc5633`, `mmc5983`, not 5603). Best cost-down option — see §2. `[VERIFIED]` |
| AK09918C | C2655004 | WLCSP-4 (0.8×0.8) | 1,981 | 0.39 | 0.31 | 0x0C | **1.65–1.95 V only** | **Wrong voltage class.** Operating VDD is 1.65/1.8/1.95 V and **absolute-max VDD is only 2.5 V**, so it cannot run from `VCC_3V3` at all and must sit on `VCC_1V8`. `[INFERRED]` that 3.3 V I2C pull-ups would then exceed the pin abs-max (the datasheet gives no separate VDDIO). Rejected on voltage. `[VERIFIED]` voltages |
| AK09940A | C6794828 | — | **0** | 6.98 | 4.89 | — | — | **Stock 0 — rejected.** `[VERIFIED]` |
| AK09940 | C2654986 | — | **0** | 4.79 | — | — | — | **Stock 0 — rejected.** `[VERIFIED]` |
| LIS3MDLTR | C478483 | LGA-12 (2×2) | **0** | 5.87 | 4.00 | 0x1C/0x1E | 1.9–3.6 | **Stock 0 — rejected.** `[VERIFIED]` |
| LIS2MDLTR | C919695 | LGA-12 (2×2) | **0** | 5.05 | 3.42 | 0x1E | 1.71–3.6 | **Stock 0 — rejected.** `[VERIFIED]` |
| MMC5983MA | C404329 | LGA-16 (3×3) | 34 | 1.98 | 1.41 | 0x30/0x31 | 2.5–3.6 | **Stock 34**, mainline `mmc5983` ✓ but unusable stock. Rejected. `[VERIFIED]` |
| MMC5633NJL | C3716174 | WLP-4 (0.9×0.9) | **25** | 0.94 | 0.88 | 0x30 (family) | — | **Stock 25 — rejected**, despite a mainline `mmc5633` driver. `[VERIFIED]` |
| QMC5883P | C2847467 | LGA-16 (3×3) | 1,287 | 1.58 | 1.14 | 0x0D/0x2C (vendor-defined) | 2.5–3.6 | In stock and mainline `qmc5883l` exists, but **dearer than BMM150 at qty100** and a 3×3 LGA-16 with a non-standard register map. Rejected on price. `[VERIFIED]` price; `[INFERRED]` register risk |
| QMC5883L | C976032 | LGA-16 | **0** | — | — | 0x0D | — | **Stock 0 — rejected.** `[VERIFIED]` |
| HMC5883L-TR | C15640 | LPCC-16 | **0** | 1.31 | 0.98 | 0x1E | 2.16–3.6 | **Stock 0 and end-of-life confirmed** by Honeywell's own PCN ("Honeywell is discontinuing part numbers HMC5883L and HMC5983 … in 2016"). Rejected as obsolete. `[VERIFIED]` |

### 1c. 9-axis alternatives (task asked for the numbers)

| Part | LCSC | Package | Stock | USD1 | USD100 | Why not |
|---|---|---|---|---|---|---|
| ICM-20948 | C726001 | QFN-24 (3×3) | **62** | 20.90 | 16.72 | **Stock 62** fails the ≥1000 floor, and $16.72 at qty100 is **9×** the chosen pair. Rejected. `[VERIFIED]` stock/price |
| BNO085 | C5189642 | LGA-28 (3.8×5.2) | **0** | 16.17 | 15.65 | **Stock 0**, and 3.8×5.2 exceeds 3×3. Rejected. `[VERIFIED]` |
| LSM9DS1TR | C2655096 | LGA-24 (3×3.5) | **17** | 15.77 | 11.32 | **Stock 17** fails the floor. Rejected. `[VERIFIED]` |
| MPU-9250 | C71459 | QFN-24-EP (3×3) | **0** | 19.60 | 16.05 | **Stock 0 and obsolete.** Rejected. `[VERIFIED]` |

**No 9-axis part is either stocked or cheaper.** Every one is ≥ 6× the two-part total at qty100 and every one
fails the ≥ 1000 stock floor. Separately, the task's own caveat applies with force here: a compass inside the IMU
package cannot be moved away from the board's buck inductors, which is exactly what §4 forbids. `[VERIFIED]` numbers;
`[INFERRED]` the placement argument.

---

## 2. The cost-down alternative, with its real numbers

If firmware effort is cheaper than BOM (high volume, or a driver already exists in the tree):

| | Part | LCSC | Stock | USD1 | USD100 |
|---|---|---|---|---|---|
| IMU | QMI8658B | C5380158 | 7,309 | 1.50 | 0.95 |
| Mag | MMC5603NJ | C404328 | 17,941 | 0.29 | 0.23 |
| **Total** | | | | **1.79** | **1.18** |

That is **$1.28 cheaper at qty 1 and $0.68 cheaper at qty 100** than the recommendation, i.e. 42% / 37% less.
All four figures `[VERIFIED]`. What it costs you: both parts need a driver written or ported — `qmi8658` is absent
from `drivers/iio/imu/` (Makefile contains only `bmi160/`, `bmi270/`, `bmi323/`, `inv_icm42600/`, `inv_icm42607/`,
`inv_icm45600/`, `st_lsm6dsx/`, `st_lsm9ds0/`) and MMC5603 is absent from `drivers/iio/magnetometer/`. `[VERIFIED]`

Two extra cautions if this path is taken: the MMC5603NJ is a **0.8 × 0.8 mm 4-ball WLP**, which is a genuinely
awkward hand-rework/reflow part on a prototype (`[INFERRED]` from the package row), and LCSC's own web page for
QMI8658B shows "7,051 in stock" while the API says **7,309** — I report the API figure and flag the discrepancy.
`[VERIFIED]` both readings.

---

## 3. Pin-level facts for the two chosen parts

### 3a. IMU — ST LSM6DSOETR3 (`C5122483`), LGA-14 2.5 × 3.0 × 0.83 mm

Datasheet actually read: **DS12140 Rev 2**, downloaded from
`https://datasheet.lcsc.com/datasheet/pdf/9b8183d12f183970849d8eecce406049.pdf?productCode=C2655100`
(local `research/io/datasheets/C2655100_ST_LSM6DSOTR.pdf`, 172 pp). Note this is the `C2655100` file — the die is
the same LSM6DSO; only the ordering code/tap­ing differs. `[VERIFIED]`

| Pin | Name | Function | How to connect here |
|---|---|---|---|
| 1 | `SDO/SA0` | SPI SDO / I2C address LSB | **Tie to GND → address 0x6A.** Tie to VDD_IO → 0x6B. Do not leave floating. `[VERIFIED]` |
| 2 | `SDx` | I2C master data (aux) | **Connect to VDDIO or GND** — unused, tie, do not float. `[VERIFIED]` |
| 3 | `SCx` | I2C master clock (aux) | **Connect to VDDIO or GND** — unused, tie. `[VERIFIED]` |
| 4 | `INT1` | Programmable interrupt 1 | Leave open if unused (see note below) |
| 5 | `VDDIO` | I/O supply, **1.62–3.6 V** | `VCC_3V3`; **100 nF** to GND (datasheet footnote 1: "Recommended 100 nF filter capacitor") `[VERIFIED]` |
| 6 | `GND` | Ground | GND |
| 7 | `GND` | Ground | GND |
| 8 | `VDD` | Supply, **1.71–3.6 V** | `VCC_3V3`; **100 nF** to GND `[VERIFIED]` |
| 9 | `INT2` | Interrupt 2 / DEN | Leave open if unused |
| 10 | `OCS_Aux` | Aux SPI enable | **Leave unconnected** `[VERIFIED]` |
| 11 | `SDO_Aux` | Aux SPI data out | **Connect to VDD_IO or leave unconnected** `[VERIFIED]` |
| 12 | `CS` | **I2C/SPI mode select** | **Must be tied HIGH to VDD_IO for I2C.** Datasheet: "To select/exploit the I²C interface, the CS line must be tied high (i.e connected to Vdd_IO)." `[VERIFIED]` |
| 13 | `SCL/SPC` | I2C clock | I2C1_SCL, 4.7 kΩ pull-up to 3.3 V |
| 14 | `SDA/SDI/SDO` | I2C data | I2C1_SDA, 4.7 kΩ pull-up to 3.3 V |

**Address:** `SAD = 110101xb`; `SDO/SA0` to supply → LSb = 1 → **0x6B**; `SDO/SA0` to ground → LSb = 0 → **0x6A**.
**The address is set by a pin** (pin 1), not by a register. `[VERIFIED]`

**Pins that must NOT float** — the datasheet is explicit about two and recommends against a third:
- **`CS` (pin 12) must be tied high.** A floating CS leaves the SPI/I2C mode select undefined. This is the pin to
  get right; it is the single most common wiring error on this part. `[VERIFIED]`
- **`SDx` (pin 2) and `SCx` (pin 3) must be tied** to VDDIO or GND — the pin table says so outright. `[VERIFIED]`
- Datasheet also advises: "To avoid leakage current, it is recommended to not leave the SPI lines floating (also
  when the OIS [interface is not used])." `[VERIFIED]`

**Decoupling:** 100 nF ceramic on VDD and 100 nF on VDDIO, close to the pins ("Power supply decoupling capacitors
(C1, C2 = 100 nF ceramic)"). `[VERIFIED]`

**No init blob required.** Unlike the BMI270 (which needs an 8 kB config file loaded via `request_firmware` on every
power-up `[VERIFIED]`), the LSM6DSO comes up usable after its own boot. `[VERIFIED]` by absence of any such step in
DS12140.

### 3b. Compass — Bosch BMM150 (`C171681`), WLCSP-12 1.56 × 1.56 × 0.6 mm

Datasheet actually read: **BST-BMM150-DS001-01, Revision 1.0, April 2013**, downloaded from
`https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmm150-ds001.pdf`
(local `research/io/datasheets/C171681_Bosch_BMM150.pdf`, 56 pp), Table 32 "Pin description". `[VERIFIED]`

| Ball | Name | Type | I2C connection |
|---|---|---|---|
| A1 | `PS` | Protocol select | **→ VDDIO** for I²C. (SPI 4W/3W: → GND.) `[VERIFIED]` |
| A3 | `SCK` | Serial clock | → **SCL** (I2C1_SCL) |
| A5 | `CSB` | Chip select | **→ GND for the default address** `[VERIFIED]` |
| B2 | `VDDIO` | I/O supply, **1.2–3.6 V** | `VCC_3V3`; **100 nF** to GND `[VERIFIED]` |
| B4 | `SDI` | Serial data (I²C SDA) | → **SDA** (I2C1_SDA) |
| C1 | `SDO` | SPI data out / address bit | **→ GND for the default address** `[VERIFIED]` |
| C5 | `GND` | Ground | GND |
| D2 | `INT` | Interrupt | **DNC if unused** `[VERIFIED]` |
| D4 | `DRDY` | Data ready | **DNC if unused** `[VERIFIED]` |
| E1 | `GND` | Ground | GND |
| E3 | `GND` | Ground | GND |
| E5 | `VDD` | Supply, **1.62–3.6 V** | `VCC_3V3`; **100 nF** to GND `[VERIFIED]` |

**Address:** with `CSB` → GND and `SDO` → GND the 7-bit address is **0x10** (the five MSBs are hardwired `00100`,
and the two LSBs come from the `CSB`/`SDO` strapping). **The address is set by pins**, not by a register. `[VERIFIED]`

**Decoupling:** 100 nF on VDD and 100 nF on VDDIO — "Note: The recommended value for C1, C2 is 100 nF." `[VERIFIED]`

**Pin that must not float, and a hard prohibition.** `PS` (A1) must be strapped (VDDIO here); `CSB` and `SDO` must be
strapped to GND. Beyond that, this part carries an absolute constraint that the other candidates do not:

> "It is **absolutely prohibited** to keep any interface at a logical high level when VDDIO is switched off. Such a
> configuration will permanently damage the device (i.e. if VDDIO = 0 → [SDI & SDO & SCK & CSB] ≠ high)." `[VERIFIED]`

Practical consequence for this board `[INFERRED]`: if the compass is ever powered down independently while the I2C1
pull-ups remain tied to `VCC_3V3`, the part is destroyed. Therefore **tie BMM150 `VDD` and `VDDIO` to the same rail as
the I2C1 pull-ups (`VCC_3V3`)** and do not give the compass its own switchable regulator. If a compass power-down mode
is ever wanted, the rail must gate the pull-ups too.

**Optional but recommended:** put a series resistor or the footprint for one on `SCL`/`SDA`, and consider a 1.5 kΩ
alternative to 4.7 kΩ if the bus is run near 400 kHz — the pull-ups on the existing buses are 4.7 kΩ at 3.3 V
(`R1002`/`R1003`, `R902`/`R903`), which is the value to copy for consistency. `[VERIFIED]` values; `[INFERRED]` the
recommendation.

---

## 4. Bus and address map

### The brief's bus premise is wrong — verified against the board's own netlist

The brief states I2C5 is free on balls `E1`/`D3`. **It is not.** Those two balls already carry the camera SCCB.
Exported with `kicad-cli sch export netlist --format kicadsexpr` (294 components) and parsed per net:

| Net | Nodes | So the ball is |
|---|---|---|
| `CAM_SCL` | `J1001.20`, `R1002.2`, `U1.E1` | `E1` = **`I2C5_SCL_M0` — camera, taken** `[VERIFIED]` |
| `CAM_SDA` | `J1001.21`, `R1003.2`, `U1.D3` | `D3` = **`I2C5_SDA_M0` — camera, taken** `[VERIFIED]` |
| `DSI_SCL` | `J901.28`, `R903.2`, `U1.1M1` | `1M1` = **`I2C3_SCL_M0` — DSI touch, taken** `[VERIFIED]` |
| `DSI_SDA` | `J901.27`, `R902.2`, `U1.1L1` | `1L1` = **`I2C3_SDA_M0` — DSI touch, taken** `[VERIFIED]` |
| `DSI_RESET_N` | `U1.AF16` | `AF16` = `I2C2_SCL_M0`, **used as plain GPIO** `[VERIFIED]` |
| `DSI_TE` | `U1.AE15` | `AE15` = `I2C2_SDA_M0`, **used as plain GPIO** `[VERIFIED]` |

So **I2C5, I2C3 and I2C2 are all unavailable.** Of the three free-looking candidates in the brief, only I2C1 survives.

### Chosen bus: I2C1 on balls `AE17` / `AF18`

- `AE17` = `I2C1_SCL_M0` / `GPIO0_B3_d`; `AF18` = `I2C1_SDA_M0` / `GPIO0_B4_d`. `[VERIFIED]`
- **These two balls are genuinely unconnected on this board**: a netlist node search for `U1.AE17` and `U1.AF18`
  returns nothing — the strings appear only inside the symbol pin definition, never in a `(net …)` node list.
  390 of the 482 balls are connected; these two are not among them. `[VERIFIED]`
- TRM mux confirmation: `gpio0b3_sel` = `3'h1` selects `I2C1_SCL_M0`, and `gpio0b4_sel` = `3'h1` selects
  `I2C1_SDA_M0` (`RK3562_TRM_V1.0_Part1.txt` lines 22764–22765 and 22819–22820, §5.11 `GPIO0_IOC`, base
  `0xFF080000`). `[VERIFIED]`
- A second mux exists at `M2`/`M3` (`I2C1_SCL_M1`/`I2C1_SDA_M1` on GPIO4_B4/GPIO4_B5), but those balls are not
  available either; use `AE17`/`AF18`. `[VERIFIED]`

**Bus voltage: 3.3 V.** The GPIO0 bank is a PMU-domain pad block. The datasheet (V2.1, p24 Table 3-2) makes
`PMUIO0` **3.3 V only** (2.97/3.3/3.63 V), while the flexible group is `VCCIO1…VCCIO6 + PMUIO1`. The board ties both
`PMUIO0` (`U1.1L12`) and `PMUIO1` (`U1.1L11`) to `VCC3V3_PMU` (an RK809 output, alongside `C125`, `C126`, `C321`,
`U301.31`). `[VERIFIED]` for the rails and balls. `[INFERRED]` that I2C1 therefore sits at 3.3 V — the exact
GPIO0 ↔ PMUIO0 binding is **not published**, and this project already recorded that:
`research/rk3562/findings.md:83` — "Complete per-bank VCCIO→GPIO assignment is NOT published in any document
obtained… `[UNCONFIRMED]`". Both chosen parts tolerate 3.3 V on every rail, so the ambiguity is harmless here.

### Address map

| Device | Bus | Address | Collision check |
|---|---|---|---|
| RK809 PMIC (`U301`) | I2C0 | 0x20 | On I2C0, untouched `[VERIFIED]` (7-bit 0x20, Rockchip RK809 documentation) |
| HUSB238 (`U401`) | I2C0 | 0x08 | On I2C0, untouched — confirms the brief's 0x08 guess `[VERIFIED]` (datasheet line 803) |
| BQ25895 (`U402`) | I2C0 | 0x6A | On I2C0, untouched. **Numerically equal to the IMU address but on a different bus — not a clash.** `[VERIFIED]` (datasheet line 3178: "I2C Slave Address: 6AH") |
| CW2015 fuel gauge (`U404`) | I2C0 | 0x62 | On I2C0, untouched `[VERIFIED]` |
| AP6256 (`U601`) | **no I2C at all** | — | **Cannot clash.** Its nets are SDIO/UART/XTAL/power/ANT only `[VERIFIED]` |
| Camera (`J1001`) | I2C5 | vendor-defined | On I2C5, different bus `[VERIFIED]` |
| DSI touch (`J901`) | I2C3 | vendor-defined | On I2C3, different bus `[VERIFIED]` |
| **LSM6DSO (IMU)** | **I2C1** | **0x6A** (`SDO/SA0`→GND) | Only device at 0x6A **on I2C1** `[VERIFIED]` |
| **BMM150 (compass)** | **I2C1** | **0x10** (`CSB`→GND, `SDO`→GND) | Only device at 0x10 **on I2C1** `[VERIFIED]` |

The two chosen parts are **0x6A and 0x10 on a bus that currently has no other devices at all**, so there is no clash
by construction. If the implementer prefers a globally unique number rather than a per-bus one, tie `SDO/SA0` to
VDD_IO instead of GND and the IMU moves to **0x6B**.

**To add on the schematic:** 4.7 kΩ pull-ups from `I2C1_SCL` and `I2C1_SDA` to `VCC_3V3` (copying `R1002`/`R1003`),
100 nF on each of the four supply pins, and the four straps (`SDO/SA0`→GND, `CS`→VDD_IO, `SDx`→GND, `SCx`→GND;
`PS`→VDDIO, `CSB`→GND, `SDO`→GND).

---

## 5. Why driver support decided it

| Part | Mainline driver | Binding verified |
|---|---|---|
| LSM6DSO | `drivers/iio/imu/st_lsm6dsx/` | `compatible = "st,lsm6dso"` present `[VERIFIED]` |
| BMM150 | `drivers/iio/magnetometer/bmc150_magn_i2c.c` | `compatible = "bosch,bmm150"` present `[VERIFIED]` |
| QMI8658B | **none** | no `qmi8658` in `drivers/iio/imu/Makefile` `[VERIFIED]` |
| MMC5603NJ | **none** | no `mmc5603` in `drivers/iio/magnetometer/Makefile` `[VERIFIED]` |
| ICM-42670-L | **none** | `inv_icm42600` ids are 42600/02/05/22/31/86/88; `inv_icm42607` ids are 42607/42607p — 42670 absent from both `[VERIFIED]` |
| BMI270 | `drivers/iio/imu/bmi270/` | `compatible = "bosch,bmi270"` present, but needs a firmware blob at every boot `[VERIFIED]` |

---

## 6. Mechanical / placement note

**The rule, from MEMSIC's own application note** (*Magnetic Sensor Hardware Design Layout Guideline*, §4 "Safety
Distance", `https://file.elecfans.com/web1/M00/20/C9/oYYBAFmk1rqAZEZoAA9hDm8UOlo758.pdf`, local
`research/io/datasheets/MEMSIC_magnetic_sensor_layout_guideline.pdf`, table at lines 270–285). The applicable rows:

| Magnetic part | Safety distance | Level |
|---|---|---|
| **100 mA current trace** | **12 mm** | Prefer (Rule 1) |
| 10 mA current trace | 8 mm | Prefer (Rule 1) |
| Loud speaker | 15–20 mm | Prefer (Rules 1&2) |
| Camera | 15 mm | Prefer (Rule 2) |
| SIM card holder / 0603 capacitor | 8 mm (6 mm compromise) | Recommendation |
| Keypad metal dome | 10 mm | Prefer (Rule 2) |

`[VERIFIED]` — these are the note's numbers, transcribed.

**Applied to this board.** The largest disturber is **not** a ferrite bead — it is the **five 0.47 µH buck inductors
`L301`–`L305` (4 A / 4 A / 3 A / 3 A / 4 A)**, plus `L401` (2.2 µH 3 A) and `L402` (1.5 µH 4 A). `[VERIFIED]` values
from the schematic. A 3–4 A switching inductor is **30–40× the current of the note's worst listed row**, so **12 mm is
a floor, not a target** `[INFERRED]` from the 12 mm/100 mA row — do not read the table as saying 12 mm is sufficient
next to a 4 A buck. `FB601` (60 Ω 4 A) and `FB701` (60 Ω 3 A) are ferrite beads in the supply path; they are not
magnetizing parts themselves, but they sit on the same high-current nets, so the 12 mm figure governs the *traces*
through them. `[VERIFIED]` values; `[INFERRED]` the reasoning.

The HaLow FEM rail: the schematic notes on `07_halow.kicad_sch` read "VBAT: ferrite 60 ohm / 3 A (**peak 51 mA typ,
400 mA on VDD_FEM**)". Note this is **400 mA**, not the 390 mA quoted in the brief — use 400 mA. `[VERIFIED]` from the
sheet text. That rail is another 4× the note's top row.

**Hard layout rules beyond distance** — MMC5603NJ datasheet "Hardware design consideration" (lines 362–372), which are
general MEMSIC magnetics guidance and apply to the chosen BMM150 equally:

> "Provide adequate separation distance to current carrying traces. **Do not route current carrying traces under the
> sensor or on the other side of the PCB opposite the device.**" `[VERIFIED]`
> "Do not cover the sensor with magnetized material or material that may become magnetized (e.g., shield box, LCD,
> battery, iron bearing material)." `[VERIFIED]`
> "The combined magnetic field to be measured and interference magnetic field should be less than the full scale range
> of the MMC5603NJ (±30 G)." `[VERIFIED]`

**Concrete placement instruction for the implementer:**
1. Place the BMM150 at the board edge furthest from `L301`–`L305`, and **≥ 12 mm** from any trace carrying more than
   100 mA — in practice from every buck switch node and every inductor. `[VERIFIED]` basis, `[INFERRED]` application.
2. **No copper pour, no ground plane cut, and no traces of any kind** on the opposite side of the PCB directly under
   the compass — the MEMSIC rule forbids current-carrying traces there specifically. A local keep-out on both layers
   is the safe implementation. `[VERIFIED]` rule.
3. Keep the compass ≥ 6–8 mm from 0603 passives (the note's "0603 capacitor" row) so the 100 nF/2.2 µF parts do not
   land in the keep-out. `[VERIFIED]` row.
4. Do not place it under a shield can, near the battery, or beside the HaLow antenna feed. `[VERIFIED]` rule.
5. Note the physics limit: a magnetic field falls off as 1/r³ from a dipole, so doubling the distance from an inductor
   cuts its disturbance ~8×. That is why distance, not shielding, is the tool here. `[INFERRED]`

**BMM150 datasheet contains no numeric distance figure of its own** — §10.3 "Application examples and hints" is a
liability disclaimer only (verified: pages 55–56 carry no numbers). The MEMSIC note above is therefore the source of
the number, and it is a different vendor's note. `[VERIFIED]`

---

## 7. What I could not confirm

1. **The exact GPIO0 ↔ PMUIO0 voltage binding.** The per-bank VCCIO→GPIO map is unpublished; only the
   PMUIO0 = 3.3 V-only classification and the board's own rail tie are verified. Both chosen parts tolerate 3.3 V, so
   this does not change the choice. `[UNCONFIRMED]`
2. **LCSC stock is a moving number.** Two reads of MMC5603NJ returned **17,953** then **17,941**; QMI8658B's web page
   says 7,051 while the API says 7,309. All figures here are the API readings on the stated date. `[VERIFIED]` as
   readings; the true current stock must be re-checked at order time.
3. **LSM6DSO datasheet revision for the `-ETR3` ordering code.** I read DS12140 Rev 2 via the `C2655100` listing; the
   silicon is LSM6DSO in both cases, but I did not obtain a document specific to the `ETR3` tape/reel code. `[UNCONFIRMED]`
   for the ordering-code-specific document; the die and pinout are `[VERIFIED]`.
4. **The ICM-42670-L vs ICM-42670-P distinction** beyond ordering info — the `-L` datasheet is DS-000431 Rev 1.1 and
   the `-P` is DS-000451; both are 2.5×3 14-pin. Not pursued further because both were rejected (no driver / stock). `[UNCONFIRMED]`
   for the electrical differences.
5. **No numeric placement distance from Bosch for the BMM150** — as noted in §6. I did not find a Bosch app note with
   a figure, so the MEMSIC number stands in for it. `[UNCONFIRMED]`