"""Generate fp-lib-table (and a real .kicad_pro) for the project.

Why the project file matters: a bare .kicad_pro with `"sheets": []` makes
kicad-cli treat each .kicad_sch as a standalone document, so it never loads the
project's sym-lib-table -- ERC then reports "The current configuration does not
include the symbol library 'ddr'" for every instance even though the table is
present and correct. Listing the sheets fixes the root cause; fp-lib-table fixes
the matching `footprint_link_issues`.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "kicad", "small-board")
PARTS = os.path.join(ROOT, "kicad", "parts")
PROJECT = "small-board"

# Sheet order is the reading order of the design: power first, then the SoC and
# its high-speed interfaces, then the peripherals.
SHEETS = [
    "13_powerin.kicad_sch",
    "03_pmic.kicad_sch",
    "01_soc.kicad_sch",
    "02_ddr.kicad_sch",
    "05_emmc.kicad_sch",
    "06_wifi.kicad_sch",
    "07_halow.kicad_sch",
    "08_usb.kicad_sch",
    "09_display.kicad_sch",
    "10_camera.kicad_sch",
    "11_audio.kicad_sch",
    "12_gpio.kicad_sch",
    "04_charger.kicad_sch",
]


def lib_dirs():
    """(name, path) for every .pretty under kicad/parts."""
    out = []
    for entry in sorted(os.listdir(PARTS)):
        p = os.path.join(PARTS, entry)
        if entry.endswith(".pretty") and os.path.isdir(p):
            out.append((entry[: -len(".pretty")], p))
    return out


def write_fp_table():
    lines = ["(fp_lib_table"]
    for name, path in lib_dirs():
        uri = "${KIPRJMOD}/../parts/" + os.path.basename(path)
        lines.append('  (lib (name "%s")(type "KiCad")(uri "%s")'
                     '(options "")(descr ""))' % (name, uri))
    lines.append(")")
    dest = os.path.join(OUT, "fp-lib-table")
    with open(dest, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote %s (%d libs)" % (dest, len(lib_dirs())))


def write_project():
    dest = os.path.join(OUT, PROJECT + ".kicad_pro")
    pro = {
        "meta": {"filename": PROJECT + ".kicad_pro", "version": 1},
        "sheets": [[s, ""] for s in SHEETS],
        "board": {},
        "libraries": {"pinned_footprint_libs": [],
                      "pinned_symbol_libs": []},
        "schematic": {
            "legacy_lib_dir": "../parts",
            "legacy_lib_list": [],
            "page_layout_descr_file": "",
        },
        "pcbnew": {"page_layout_descr_file": ""},
    }
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(pro, fh, indent=2)
        fh.write("\n")
    print("wrote %s (%d sheets)" % (dest, len(SHEETS)))


def main():
    os.makedirs(OUT, exist_ok=True)
    write_fp_table()
    write_project()
    return 0


if __name__ == "__main__":
    sys.exit(main())