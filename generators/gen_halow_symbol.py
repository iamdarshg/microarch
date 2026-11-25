"""Generate the Heltec HT-HC01 V2 (Morse Micro MM6108) module symbol.

Why hand-built: the module is not carried by LCSC, so easyeda2kicad has nothing
to fetch, and the vendor publishes only a PDF pin table. The pad list below is
transcribed from `research/halow/datasheets/Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf`
pages 7-9 (Rev 1.0, Dec 2025), cross-checked against the pin numbering that the
reference-design netlist prints (`GND 1 ... ANT38`).

Layout: one unit. The three real supplies on the left, the host interfaces on
the right, and the EIGHT ground pads as one contiguous run at the bottom of the
left column so that a single spine can collect them (see `Part.spine` in
`ic_sheet.py`). Eight individual ground symbols at 2.54 mm pitch print eight
overlapping triangles; a contiguous run gets one bus, a junction per tap and one
symbol, which is what a human draws.

`PAD_n` is the pin NUMBER because that is what a stamp-hole module's land pattern
numbers its pads; the pin name carries the signal.

Pitch arithmetic is done in whole GRID units (1.27 mm). Going through `snap()` on
a coordinate that is already a grid multiple re-derives it from a float and
`ceil` then lands the pin a half step away, which splayed three net labels over
each other on sheet 07.
"""
import math
import os
import re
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

# Left column order: the three supplies, then the eight grounds as a
# contiguous run at the bottom. `Part.spine()` needs the run to be contiguous
# and to occupy distinct rows.
LEFT_ORDER = [19, 25, 32, 1, 2, 3, 12, 20, 26, 31, 37]

PITCH_U = 2          # 2 * 1.27 mm = 2.54 mm between adjacent pins


def build():
    left = sorted([p for p in PADS if p[3] == "pwr"],
                  key=lambda p: LEFT_ORDER.index(p[0]))
    right = [p for p in PADS if p[3] == "sig"]
    rows = max(len(left), len(right))
    # Half-body height: the pin run is CENTRED, so rows pins occupy
    # (rows-1) pitches and the body adds one pitch of margin above and below.
    # Deriving cy from (rows+1) while also top-aligning the pins left the
    # lower half of the symbol empty on the first render.
    cy_u = (rows - 1) * PITCH_U + 2 * PITCH_U
    cy = cy_u * GRID

    longest = max(len(p[1]) for p in PADS)
    half_w = math.ceil(max(17.78, (longest * 1.05 + 6) / 2) / GRID) * GRID

    def ypos(i):
        # centred: pin 0 sits (rows-1)/2 pitches above the origin
        return ((rows - 1) / 2.0 - i) * PITCH_U * GRID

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
    a('\t\t(property "Footprint" "HT-HC01-V2:HT-HC01-V2" '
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
    # Centre the short column: 11 left pads against 27 right pads would
    # otherwise crowd the top of a tall body and leave the rest empty.
    left_off = (len(right) - len(left)) // 2
    for i, (pad, name, etype, group) in enumerate(left):
        y = ypos(i + left_off)
        a(f'\t\t\t(pin {etype} line (at {-half_w - 2.54:.2f} {y:.2f} 0) '
          f'(length 2.54)')
        a(f'\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))')
        a(f'\t\t\t\t(number "{pad}" (effects (font (size 1.016 1.016))))')
        a('\t\t\t)')
    for i, (pad, name, etype, group) in enumerate(right):
        y = ypos(i)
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
    assert len([p for p in PADS if p[1] == "GND"]) == 8
    # every pin on the 1.27 mm grid, adjacent pins 2.54 mm apart
    # only pin (at ...) lines -- property (at ...) lines are not pins
    ys = [float(m) for m in
          re.findall(r"\(pin \w+ line \(at -?[\d.]+ (-?[\d.]+) \d+\)", txt)]
    assert len(ys) == len(PADS), len(ys)
    for y in ys:
        assert abs(y / GRID - round(y / GRID)) < 1e-6, ("off grid", y)
    nl = len([p for p in PADS if p[3] == "pwr"])
    for run in (ys[:nl], ys[nl:]):
        run = sorted(run)
        gaps = {round(b - a, 2) for a, b in zip(run, run[1:])}
        assert gaps <= {2.54}, gaps
    open(OUT, "w", encoding="utf-8", newline="\n").write(txt)
    print("wrote", OUT, len(txt), "bytes,", len(PADS), "pads")
    return 0


if __name__ == "__main__":
    sys.exit(main())
