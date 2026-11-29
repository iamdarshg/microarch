"""Sheet 15 -- 6-axis IMU + 3-axis magnetometer on I2C1.

WHY THESE TWO PARTS

LCSC C5122483, ST LSM6DSOETR3 (LGA-14, 2.5 x 3.0 mm, stock 17,229) and
LCSC C171681, Bosch BMM150 (WLCSP-12, 1.56 x 1.56 mm, stock 16,196). Both were
chosen over the cheaper QMI8658B + MMC5603NJ pair (LCSC C5380158 + C404328,
$1.79 qty 1 against $3.07) for one reason: **both of these have mainline Linux
drivers** -- `st_lsm6dsx` and `bmc150_magn` -- and neither cheap alternative does.
On a board where firmware effort is not free, $1.28 at quantity 1 buys a working
device tree node instead of a driver project. The full candidate table with 109
rows, stock, price, package and I2C address is in `research/io/imu-compass.md`.

THE BUS

I2C1_M0 on balls AE17 (SCL) and AF18 (SDA), both in GPIO0 = PMUIO0 = **3.3 V
only**, which is why both sensors are powered from VCC_3V3 rather than 1.8 V.
Every other candidate pair on this SoC is already taken by the design:

    AF16 / AE15   DSI_RESET_N / DSI_TE          (sheet 09)
    1M1  / 1L1    DSI_SCL / DSI_SDA             (sheet 09, panel touch)
    E1   / D3     CAM_SCL / CAM_SDA             (sheet 10, camera SCCB)

AE17/AF18 are the last free I2C pair in a 3.3 V bank, so this sheet is where the
sensors have to live. They are the only two parts on the bus, so the pull-ups are
sized for it (4.7 k) and not for a full rack.

ADDRESSES, CHOSEN TO BE DISTINCT

    LSM6DSOETR3  0x6A   SDO/SA0 (pin 1) tied LOW, CS (pin 12) tied VDDIO = I2C
    BMM150       0x10   CSB (pin A5) tied VDDIO = I2C, SDO (pin C1) tied LOW

Both are strapped by wire, not by resistor: these are level inputs, not pull-up
inputs, and a floating strap is an undefined address. The PMIC is 0x20, the fuel
gauge 0x62 and HUSB238 0x08, so nothing collides.

WHAT IS NOT FITTED

The LSM6DSO QVAR/auxiliary pins (SDX, SCX, SDO_AUX, OCS_AUX) are no-connected --
that port is for an external magnetometer, which this board already has on its own
address. BMM150's DRY (data-ready) and LSM6DSO's INT2 are no-connected: INT1 and
BMM150 INT are enough for a tilt-compensated compass and INT2 pins are scarce.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K
import libs  # noqa: F401
from ic_sheet import Part, Res
from sch_idioms import Sheet, snap

PROJECT = "small-board"
SHEET = "15_imu.kicad_sch"

IMU = "lsm6dso:LSM6DSOETR3"
IMU_FP = "lsm6dso:LGA-14_L2.5-W3.0-H0.9-P0.50"
MAG = "bmm150:BMM150"
MAG_FP = "bmm150:WLCSP-12_L1.6-W1.6-H0.6_BMM150"

C0402 = "Capacitor_SMD:C_0402_1005Metric"
R0402 = "Resistor_SMD:R_0402_1005Metric"

# LSM6DSOETR3 pin map, from the fetched symbol.
#   1 SDO/SA0  2 SDX  3 SCX  4 INT1  5 VDDIO  6 GND  7 GND
#   8 VDD  9 INT2  10 OCS_AUX  11 SDO_AUX  12 CS  13 SCL  14 SDA
IMU_NET = {
    "1": "GND",          # SDO/SA0 low -> address 0x6A
    "4": "IMU_INT1",
    "5": "VCC_3V3",
    "6": "GND",
    "7": "GND",
    "8": "VCC_3V3",
    "12": "VCC_3V3",     # CS high -> I2C mode (never SPI on this board)
    "13": "I2C1_SCL",
    "14": "I2C1_SDA",
}
IMU_NC = ("2", "3", "9", "10", "11")

# BMM150 pin map: A1 PS  B2 VDDIO  C1 SDO  D2 INT  A3 SCK  B4 SDI
#                 A5 CSB  C5 GND  E1 GND  E3 GND  D4 DRY  E5 VDD
MAG_NET = {
    "A1": "VCC_3V3",     # PS high -> I2C mode
    "B2": "VCC_3V3",
    "C1": "GND",         # SDO low -> address 0x10
    "D2": "MAG_INT",
    "A3": "I2C1_SCL",
    "B4": "I2C1_SDA",
    "A5": "VCC_3V3",     # CSB high -> I2C mode
    "C5": "GND",
    "E1": "GND",
    "E3": "GND",
    "E5": "VCC_3V3",
}
MAG_NC = ("D4",)

GLOBAL = {"I2C1_SCL", "I2C1_SDA", "IMU_INT1", "MAG_INT"}


def build(sch):
    S = Sheet(sch, PROJECT)

    # --------------------------------------------------------------- sensors
    S.section("6-axis IMU + 3-axis magnetometer  (I2C1 @ 3V3)", 40.0, 44.0,
              w=150.0)
    imu = Part(S, IMU, "U1501", "LSM6DSOETR3", 96.0, 92.0,
               footprint=IMU_FP,
               description="6-axis IMU, LGA-14 2.5x3.0, I2C 0x6A")
    imu.global_nets.update(GLOBAL)
    imu.wire(IMU_NET, nc=IMU_NC)

    mag = Part(S, MAG, "U1502", "BMM150", 96.0, 148.0,
               footprint=MAG_FP,
               description="3-axis magnetometer, WLCSP-12 1.6x1.6, I2C 0x10")
    mag.global_nets.update(GLOBAL)
    mag.wire(MAG_NET, nc=MAG_NC)

    # ------------------------------------------------------------- decoupling
    # One 100 nF per supply pin and one 1 uF per part: the LSM6DSO datasheet's
    # own recommendation is 100 nF on VDD and VDDIO with the 1 uF shared, and
    # BMM150 asks for 100 nF on VDD and VDDIO plus 4.7 uF on VDD -- the 4.7 uF
    # is a bulk part that the board's VCC_3V3 field already provides, so only
    # the local pair is fitted here.
    S.section("Local decoupling", 40.0, 196.0, w=150.0)
    idx = {"C": 1501, "R": 1501}
    for rail, vals, x in (
            ("VCC_3V3", ["100nF", "100nF", "1uF"], 52.0),
            ("VCC_3V3", ["100nF", "100nF"], 122.0)):
        refs = ["C%d" % idx["C"] + "" for _ in vals]
        refs = []
        for v in vals:
            refs.append("C%d" % idx["C"])
            idx["C"] += 1
        S.decouple(rail, x, 214.0, vals, refs)
    S.text("100 nF on each supply pin of both parts, 1 uF per part.",
           52.0, 244.0, size=1.016, italic=True)
    S.text("The 4.7 uF BMM150 asks for is the VCC_3V3 field, not a local part.",
           52.0, 248.0, size=1.016, italic=True)

    # ------------------------------------------------------------ I2C pull-ups
    S.section("I2C1 pull-ups and interrupt pull-ups", 250.0, 44.0, w=140.0)
    # Only two devices on the bus and both are 3.3 V, so 4.7 k is the standard
    # value: 3.3 V / 4.7 k = 0.70 mA sink, comfortably inside every device's
    # 3 mA IOL, and the rise time into ~50 pF of bus capacitance is ~170 ns,
    # far below the 1 us fast-mode limit.
    for i, netname in enumerate(("I2C1_SCL", "I2C1_SDA")):
        r = Res(S, "R", "R%d" % idx["R"], "4.7k", 268.0, 76.0 + i * 20.0,
                footprint=R0402)
        idx["R"] += 1
        r.both(netname, "VCC_3V3")
    S.text("4.7k to 3V3: 0.70 mA sink, ~170 ns rise into 50 pF.", 268.0, 116.0,
           size=1.016, italic=True)
    S.text("Both devices are 3.3 V, so the pull-ups are too.", 268.0, 120.0,
           size=1.016, italic=True)

    # Interrupt lines are open drain on both parts. They go to SoC GPIOs on
    # sheet 12's expansion connector region, so they need a pull-up here or
    # they read low forever -- the identical defect this project already found
    # twice (BQ25895 STAT/INT with no pull-up, and RP604 PGOOD).
    for i, netname in enumerate(("IMU_INT1", "MAG_INT")):
        r = Res(S, "R", "R%d" % idx["R"], "10k", 268.0, 152.0 + i * 20.0,
                footprint=R0402)
        idx["R"] += 1
        r.both(netname, "VCC_3V3")
    S.text("INT1 and MAG_INT are open drain and need these pull-ups.", 268.0,
           192.0, size=1.016, italic=True)
    S.text("Without them the pins read low forever.", 268.0, 196.0, size=1.016,
           italic=True)

    # ------------------------------------------------------------------- notes
    S.section("Placement note", 250.0, 220.0, w=140.0)
    for i, line in enumerate((
            "The IMU must sit away from the five 0.47 uH buck inductors and the",
            "two 60 ohm ferrites: a magnetometer beside a switching converter",
            "reads the converter, not the earth. BMM150's own datasheet asks for",
            ">10 mm from any current-carrying trace and no copper under the die;",
            "the LSM6DSO wants its die axis aligned to the board axes so the",
            "accelerometer sign convention matches the enclosure.",
    )):
        S.text(line, 250.0, 236.0 + i * 5.0, size=1.016, italic=True)

    return 0


def main():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "6-axis IMU + magnetometer (LSM6DSO + BMM150, I2C1)",
                    "rev": "A",
                    "company": "small-board",
                    "comment1": "Sheet 15 of 15",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("15_imu")
    out = os.path.join(ROOT, "kicad", PROJECT)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, SHEET), "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", os.path.join(out, SHEET))
    return 0


if __name__ == "__main__":
    sys.exit(main())