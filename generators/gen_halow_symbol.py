"""Generate the Heltec HT-HC01 V2 (Morse Micro MM6108) module symbol.

Why hand-built: the module is not carried by LCSC, so easyeda2kicad has nothing
to fetch, and the vendor publishes only a PDF pin table. The pad list below is
transcribed from `research/halow/datasheets/Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf`
pages 7-9 (Rev 1.0, Dec 2025), cross-checked against the pin numbering that the
reference-design netlist prints (`GND 1 ... ANT38`).

Layout choice: one unit, pins split by function, power on the left and the
host interfaces on the right, which is how the vendor's own reference schematic
draws it. `PAD_n` is the pin NUMBER because that is what a stamp-hole module's
land pattern numbers its pads; the pin NAME carries the signal.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "kicad", "parts", "HT-HC01-V2.kicad_sym")

PART = "HT-HC01-V2"
GRID = 1.27

# (pad, name, type, group)
#   group "pwr" -> left column, "sig" -> right column
PADS = [
    (1, "GND", "power_in", "pwr"),
    (2, "GND", "power_in", "pwr"),
    (3, "GND", "power_in", "pwr"),
    (4, "MM_JTAG_TCK", "input", "sig"),
    (5, "MM_JTAG_TDI", "input", "sig"),
    (6, "NC", "no_connect", "sig"),
    (7, "MM_JTAG_TMS", "input", "sig"),
    (8, "MM_JTAG_TRST_N", "input", "sig"),
    (9, "MM_JTAG_TDO", "output", "sig"),
    (10, "NC", "no_connect", "sig"),
    (11, "NC", "no_connect", "sig"),
    (12, "GND", "power_in", "pwr"),
    (13, "MM_GPIO_9", "bidirectional", "sig"),
    (14, "MM_GPIO_8", "bidirectional", "sig"),
    (15, "MM_GPIO_7", "bidirectional", "sig"),
    (16, "MM_SDIO_D1", "bidirectional", "sig"),
    (17, "MM_SDIO_D0", "bidirectional", "sig"),
    (18, "MM_SDIO_CLK", "bidirectional", "sig"),
    (19, "MM_VDD_IO", "power_in", "pwr"),
    (20, "GND", "power_in", "pwr"),
    (21, "MM_SDIO_CMD", "bidirectional", "sig"),
    (22, "MM_SDIO_D3", "bidirectional", "sig"),
    (23, "MM_SDIO_D2", "bidirectional", "sig"),
    (24, "MM_GPIO_6", "bidirectional", "sig"),
    (25, "VBAT", "power_in", "pwr"),
    (26, "GND", "power_in", "pwr"),
    (27, "MM_GPIO_5", "bidirectional", "sig"),
    (28, "MM_GPIO_4", "bidirectional", "sig"),
    (29, "MM_GPIO_3", "bidirectional", "sig"),
    (30, "MM_GPIO_2", "bidirectional", "sig"),
    (31, "GND", "power_in", "pwr"),
    (32, "VDD_FEM", "power_in", "pwr"),
    (33, "MM_GPIO_1", "bidirectional", "sig"),
    (34, "MM_GPIO_0", "output", "sig"),
    (35, "RESET_N", "input", "sig"),
    (36, "WAKE", "input", "sig"),
    (37, "GND", "power_in", "pwr"),
    (38, "ANT_1", "passive", "sig"),
]


def snap(v):
    return math.ceil(v / GRID) * GRID


def build():
    left = [p for p in PADS if p[3] == "pwr"]
    right = [p for p in PADS if p[3] == "sig"]
    rows = max(len(left), len(right))
    pitch = 2.54
    height = snap((rows + 1) * pitch)
    # name the body after the widest pin name so nothing overflows the box
    longest = max(len(p[1]) for p in PADS)
    half_w = snap(max(17.78, (longest * 1.05 + 6) / 2))
    cy = height / 2

    lines = []
    a = lines.append
    a(f'\t(symbol "{PART}"')
    a('\t\t(exclude_from_sim no)')
    a('\t\t(in_bom yes)')
    a('\t\t(on_board yes)')
    a(f'\t\t(property "Reference" "U" (at {-half_w:.2f} {cy + 2.54:.2f} 0)')
    a('\t\t\t(effects (font (size 1.27 1.27)) (justify left))')
    a('\t\t)')
    a(f'\t\t(property "Value" "{PART}" (at {-half_w:.2f} {-cy - 2.54:.2f} 0)')
    a('\t\t\t(effects (font (size 1.27 1.27)) (justify left))')
    a('\t\t)')
    a('\t\t(property "Footprint" "HT-HC01:HT-HC01-V2" '
      '(at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))')
    a('\t\t(property "Datasheet" '
      '"https://resource.heltec.cn/download/HT-HC01" (at 0 0 0) '
      '(effects (font (size 1.27 1.27)) (hide yes)))')
    a('\t\t(property "LCSC" "" (at 0 0 0) '
      '(effects (font (size 1.27 1.27)) (hide yes)))')
    a('\t\t(property "Description" '
      '"Morse Micro MM6108 802.11ah (Wi-Fi HaLow) module, 38-pad stamp hole" '
      '(at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))')

    # -- common graphics (unit 0) --------------------------------------------
    a('\t\t(symbol "HT-HC01-V2_0_1"')
    a(f'\t\t\t(rectangle (start {-half_w:.2f} {cy:.2f}) '
      f'(end {half_w:.2f} {-cy:.2f})')
    a('\t\t\t\t(stroke (width 0.254) (type default))')
    a('\t\t\t\t(fill (type background))')
    a('\t\t\t)')
    a('\t\t)')

    # -- unit 1 --------------------------------------------------------------
    a('\t\t(symbol "HT-HC01-V2_1_1"')
    for i, (pad, name, etype, group) in enumerate(left):
        y = snap(cy - pitch * (i + 1))
        a(f'\t\t\t(pin {etype} line (at {-half_w - 2.54:.2f} {y:.2f} 0) '
          f'(length 2.54)')
        a(f'\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\t\t\t\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\t\t\t)')
    for i, (pad, name, etype, group) in enumerate(right):
        y = snap(cy - pitch * (i + 1))
        a(f'\t\t\t(pin {etype} line (at {half_w + 2.54:.2f} {y:.2f} 180) '
          f'(length 2.54)')
        a(f'\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\t\t\t\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\t\t\t)')
    a('\t\t)')
    a('\t)')

    head = [
        '(kicad_symbol_lib',
        '\t(version 20241209)',
        '\t(generator "small-board/gen_halow_symbol.py")',
        '\t(generator_version "9.0")',
    ]
    return "\n".join(head + lines) + "\n"


def main():
    txt = build()
    assert txt.count("(pin ") == len(PADS), txt.count("(pin ")
    open(OUT, "w", encoding="utf-8", newline="\n").write(txt)
    print("wrote", OUT, len(txt), "bytes,", len(PADS), "pads")
    return 0


if __name__ == "__main__":
    sys.exit(main())
