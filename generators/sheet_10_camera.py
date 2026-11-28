"""Sheet 10 -- MIPI CSI camera FPC.

THE DECISION IT RECORDS

The RK3562 has two 4-lane CSI receivers, `MIPI_CSI_RX0` and `MIPI_CSI_RX1`, each
with two clock lanes. This board fits ONE camera on RX0 and no-connects RX1
entirely, because:

  * the brief asks for "MIPI DSI + CSI FPC", singular;
  * each CSI receiver costs two analog rails (already generated for both, as 0R
    taps) plus four differential pairs of 0.5 mm-pitch escape;
  * a second camera would need a second 22-pin connector, and the board is
    already at 42x42 mm in the stretch case.

Only RX0's CLK0 lane is wired. RX0's second clock lane (`1P7`/`1R7`) and the
whole of RX1 (`AF4/AG4`, `AF3/AG3`, `AE1/AF1`, `AD1/AD2` for the data lanes,
`AF2/AG2` for CLK0, `1P3/1R3` for CLK1) are no-connect, so 10 of the SoC's 24
CSI balls are unused. That is a deliberate scope decision recorded with the
user, not an oversight: the 22-pin RPi pinout carries exactly one receiver, so
a second camera means a second connector, and the brief asks for one CSI FPC.

An earlier revision of this docstring claimed "both of RX0's clock lanes are
wired to the connector's clock pair" while the code below no-connected CLK1.
The prose was wrong, the netlist was right, and a wrong comment is worse than
no comment -- hence this correction rather than a silent edit.

THE CONNECTOR IS GENUINELY STANDARD, UNLIKE THE DISPLAY ONE

This is the Raspberry Pi 22-pin camera FPC pinout, published and widely cloned.
Unlike sheet 09's 30-pin DSI connector -- whose pinout is our own definition --
here the assignment is copied from `pinouts.adoc` in the RPi camera
documentation, so a standard module is expected to work without re-pinning:

    1  GND        9  CAM_CP     17  CAM_IO0
    2  CAM_DN0   10  GND        18  CAM_IO1
    3  CAM_DP0   11  CAM_DN2    19  GND
    4  GND       12  CAM_DP2    20  SCL
    5  CAM_DN1   13  GND        21  SDA
    6  CAM_DP1   14  CAM_DN3    22  3V3
    7  GND       15  CAM_DP3
    8  CAM_CN    16  GND

Caveat kept from sheet 09: the JUSHUO connector is bottom-contact while the RPi
module's Amphenol F32Q is top-contact, so the FPC orientation must be checked
against the real module. That is a mechanical constraint, not an electrical one,
and it is written on the sheet rather than discovered at assembly.

The connector also carries the camera's own 3V3 (through a 0R for hot-plug
isolation) and the two-wire SCCB/I2C control bus. There is no analog rail on the
22-pin pinout, which is why the CSI analog rails come from the SoC side only.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402
from ic_sheet import Part, Res                         # noqa: E402
from sch_idioms import Sheet, snap                     # noqa: E402

PROJECT = "small-board"
SHEET = "10_camera.kicad_sch"
SOC = "small-board:RK3562"
SOC_FP = "RK3562:BGA-478_L13.9-W13.9_RK3562"
FPC = "AFC01-S22FCA:AFC01-S22FCA-00"
FPC_FP = "AFC01-S22FCA:FPC-SMD_P0.5-22P_FGS-XJ-H2.0"
R0402 = "Resistor_SMD:R_0402_1005Metric"

# CSI RX0: four data lanes + clock lane 0. Lane 1 clocks (1P7/1R7) are unused.
CSI0 = {
    "AF9": "CSI_D0P", "AG9": "CSI_D0N",
    "AF8": "CSI_D1P", "AG8": "CSI_D1N",
    "AF6": "CSI_D2P", "AG6": "CSI_D2N",
    "AF5": "CSI_D3P", "AG5": "CSI_D3N",
    "AF7": "CSI_CLK0P", "AG7": "CSI_CLK0N",
}
# CSI RX1 and the second clock lanes of RX0: deliberately unused.
CSI_NC = {
    "AF4": "CSI1_D0P", "AG4": "CSI1_D0N",
    "AF3": "CSI1_D1P", "AG3": "CSI1_D1N",
    "AE1": "CSI1_D2P", "AF1": "CSI1_D2N",
    "AD1": "CSI1_D3P", "AD2": "CSI1_D3N",
    "AF2": "CSI1_CLK0P", "AG2": "CSI1_CLK0N",
    "1P3": "CSI1_CLK1P", "1R3": "CSI1_CLK1N",
    "1P7": "CSI_CLK1P", "1R7": "CSI_CLK1N",
}
# The CSI analog rails (1L8/1M8 for RX0, 1L6/1M7 for RX1) are NOT here: they sit
# in symbol unit 1 alongside the other supply balls, and sheet 01 already labels
# them through `nets.rail_for` -> `MIPI_CSI_0V9` / `MIPI_CSI_1V8`. Listing them
# again here fails loudly with "net for pin '1L8' which does not exist", which is
# the check working as intended.


def vpass(S, kind, ref, value, net_top, net_bot, x, y, footprint=None):
    r = Res(S, kind, ref, value, x, y, rot=0, footprint=footprint)
    r.label("1", net_top)
    r.label("2", net_bot)
    return r


def build(sch):
    S = Sheet(sch, PROJECT)

    # ------------------------------------------------------------ SoC unit 9
    S.section("RK3562 MIPI CSI RX0  (4 lanes + CLK0; RX1 and CLK1 unused)",
              40.0, 52.0, w=200.0)
    soc = Part(S, SOC, "U1", "RK3562", 130.0, 120.0, unit=9,
               footprint=SOC_FP, description="RK3562 MIPI CSI unit")
    soc.global_nets.update(set(CSI0.values()))
    soc.wire(dict(CSI0), nc=tuple(CSI_NC))
    S.text("RX1 and both second clock lanes are no-connect: one camera on RX0.",
           40.0, 168.0, size=1.016, italic=True)
    S.text("The CSI analog rails (0V9, 1V8) are 0R filtered taps of VDDA_0V9 "
           "and VCCA_1V8 on sheet 01.", 40.0, 172.0, size=1.016, italic=True)

    # ------------------------------------------------------- camera connector
    S.section("Camera FPC  (JUSHUO AFC01-S22FCA-00, 22-pin 0.5mm, RPi pinout)",
              40.0, 190.0, w=250.0)
    fpc = Part(S, FPC, "J1001", "22P 0.5mm CSI", 130.0, 258.0,
               footprint=FPC_FP,
               description="22-pin 0.5 mm right-angle FPC, Raspberry Pi camera "
                           "pinout")
    # Published RPi 22-pin camera pinout -- not our invention, unlike sheet 09.
    cam = {
        "1": "GND", "2": "CSI_D0N", "3": "CSI_D0P", "4": "GND",
        "5": "CSI_D1N", "6": "CSI_D1P", "7": "GND",
        "8": "CSI_CLK0N", "9": "CSI_CLK0P", "10": "GND",
        "11": "CSI_D2N", "12": "CSI_D2P", "13": "GND",
        "14": "CSI_D3N", "15": "CSI_D3P", "16": "GND",
        "17": "CAM_IO0", "18": "CAM_IO1", "19": "GND",
        "20": "CAM_SCL", "21": "CAM_SDA", "22": "CAM_3V3",
        # 23/24 are the connector's shell tabs (24 pads on the land pattern).
        "23": "GND", "24": "GND",
    }
    fpc.global_nets.update({"CAM_SCL", "CAM_SDA"})
    # CAM_IO0/CAM_IO1 are the module's 3.3V-rail select straps. They must have a
    # defined state: as bare local nets nothing drove them, and a floating strap
    # input on a camera module is an undefined rail, not a harmless spare pin.
    # 0R to GND selects the internal default and keeps the pads reworkable.
    for _i, _n in enumerate(("CAM_IO0", "CAM_IO1")):
        _r = Res(S, "R", "R100%d" % (4 + _i), "0R", 300.0 + _i * 40.0, 300.0)
        _r.both(_n, "GND")
    fpc.wire(cam)

    # ------------------------------------------------------- supply and I2C
    S.section("Camera supply, SCCB pull-ups, hot-plug isolation", 310.0, 190.0,
              w=170.0)
    vpass(S, "R", "R1001", "0R", "VCC_3V3", "CAM_3V3", 340.0, 222.0,
          footprint=R0402)
    S.text("R1001 isolates the module's bulk capacitance from the 3V3 rail on "
           "hot-plug.", 310.0, 246.0, size=1.016, italic=True)
    vpass(S, "R", "R1002", "4k7", "VCC_3V3", "CAM_SCL", 400.0, 222.0,
          footprint=R0402)
    vpass(S, "R", "R1003", "4k7", "VCC_3V3", "CAM_SDA", 440.0, 222.0,
          footprint=R0402)
    S.text("4k7 SCCB pull-ups to 3V3. The SoC side is I2C5_M0 (GPIO3_C2/C3) on",
           310.0, 246.0, size=1.016, italic=True)
    S.text("sheet 01, which is a VCC_3V3 bank, so the bus is 3.3 V end to end "
           "and needs", 310.0, 250.0, size=1.016, italic=True)
    S.text("no translation.", 310.0, 254.0, size=1.016, italic=True)

    S.section("Unused: parallel LCD / RGB interface", 310.0, 286.0, w=170.0)
    S.text("Symbol unit 12 is the 28-ball VO_LCDC parallel RGB bus. It is not "
           "drawn here", 310.0, 312.0, size=1.016, italic=True)
    S.text("because the display is MIPI DSI (sheet 09) and the two share no "
           "balls -- but", 310.0, 316.0, size=1.016, italic=True)
    S.text("a unit that is never placed leaves 28 unconnected balls, so unit 12 "
           "is placed", 310.0, 320.0, size=1.016, italic=True)
    S.text("on sheet 12 with every pin no-connected and a note saying why.",
           310.0, 324.0, size=1.016, italic=True)

    return S


def main():
    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"/{SHEET}",
                title_block={
                    "title": "MIPI CSI camera FPC (22-pin), SCCB, 3V3",
                    "rev": "A",
                    "company": "",
                    "comment1": "small-board / RK3562 2GiB 8GB",
                    "comment2": "CSI RX0 only; RX1 and CLK1 no-connect",
                },
                paper="A2", root_uuid=root_uuid)
    build(sch)
    sch.assert_no_foreign("10_camera")
    out = os.path.join(ROOT, "kicad", PROJECT, SHEET)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
