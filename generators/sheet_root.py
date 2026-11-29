"""Build the ROOT sheet that assembles all child sheets, then verify the whole
project as ONE netlist.

Why this file matters more than it looks: every sheet so far was verified by
exporting a netlist from that sheet alone. A sheet exported alone is its own
root, so every local label merges with itself and every cross-sheet net looks
fine. `test_local_across_sheets.py` showed the truth -- a local label is
per-sheet, and the split only appears when all sheets sit under one root.

So the root sheet is not paperwork; it is the only configuration in which the
connectivity can be checked at all. `verify_project.py` then runs the assembled
netlist through the checks that a real reviewer would.

Page order follows docs/schematic-architecture.md: power comes first because a
reader follows the rails down into the SoC, then the SoC, memory, storage,
radios, connectors.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import libs                                            # noqa: E402,F401
import kicad_sch as K                                  # noqa: E402

PROJECT = "small-board"
ROOT_SCH = "small-board.kicad_sch"

# (label, filename, page number) -- reading order, not build order.
SHEETS = [
    ("01 SoC - power, clock, system", "01_soc.kicad_sch", "2"),
    ("02 DDR3L - 2 x 8Gbit x16, 32-bit", "02_ddr.kicad_sch", "3"),
    ("03 PMIC - RK809-5 rails and sequencing", "03_pmic.kicad_sch", "4"),
    ("04 Power in - USB-C, charger, 3V3 stage", "04_power.kicad_sch", "5"),
    ("05 eMMC - 8 GB HS400", "05_emmc.kicad_sch", "6"),
    ("06 Wi-Fi 5 + BT 5.4 - AP6256", "06_wifi.kicad_sch", "7"),
    ("07 802.11ah HaLow - HT-HC01", "07_halow.kicad_sch", "8"),
    ("08 USB 2.0 OTG + host, ESD", "08_usb.kicad_sch", "9"),
    ("09 Display - MIPI DSI FPC", "09_display.kicad_sch", "10"),
    ("10 Camera - MIPI CSI FPC", "10_camera.kicad_sch", "11"),
    ("11 Audio - MAX98357A, PDM mic", "11_audio.kicad_sch", "12"),
    ("12 GPIO - debug, test pads, buttons", "12_gpio.kicad_sch", "13"),
    ("13 SoC ground balls - 165 VSS/AVSS", "13_soc_gnd.kicad_sch", "14"),
    ("15 6-axis IMU + magnetometer - I2C1", "15_imu.kicad_sch", "15"),
]

# Two columns of sheet symbols; A2 is 594 x 420 mm and the title block eats the
# bottom-right corner, so the grid stops at y=360.
COL_X = (40.0, 310.0)
ROW_Y0 = 60.0
ROW_DY = 46.0
W, H = 250.0, 36.0


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-existing", action="store_true",
                    help="skip sheets that have not been generated yet")
    a = ap.parse_args()

    root_uuid = K.uid(PROJECT + "|root")
    sch = K.Sch(PROJECT, sheet_path=f"{ROOT_SCH}",
                title_block={
                    "title": "RK3562 small board - root sheet",
                    "rev": "A",
                    "company": "",
                    "comment1": "RK3562 2GiB / 8GB eMMC / Wi-Fi 5 + BT / 802.11ah",
                    "comment2": "All cross-sheet nets are GLOBAL labels",
                    "comment3": "Sheets are listed in reading order",
                },
                paper="A2", root_uuid=root_uuid)

    rows = (len(SHEETS) + 1) // 2
    missing = []
    for i, (label, fn, page) in enumerate(SHEETS):
        path = os.path.join(ROOT, "kicad", PROJECT, fn)
        if not os.path.exists(path):
            missing.append(fn)
            if a.only_existing:
                continue
        col, row = divmod(i, rows)
        x = COL_X[min(col, len(COL_X) - 1)]
        y = ROW_Y0 + row * ROW_DY
        # No hierarchical pins: every cross-sheet net is a global label, which
        # test_local_across_sheets.py proves is the only mechanism that merges.
        sch.sheet(label, fn, x, y, W, H, [], page)

    sch.text("RK3562 small board", 40.0, 44.0, size=3.0, bold=True)
    sch.text("All inter-sheet nets are global labels: a local label is private "
             "to its sheet and does not merge (verified by", 40.0, 52.0,
             size=1.27, italic=True)
    sch.text("generators/test_local_across_sheets.py). Run "
             "generators/verify_project.py on the assembled netlist.",
             40.0, 56.0, size=1.27, italic=True)

    sch.assert_no_foreign("root")
    out = os.path.join(ROOT, "kicad", PROJECT, ROOT_SCH)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(sch.render())
    print("wrote", out)
    if missing:
        print("sheets referenced but not yet generated:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
