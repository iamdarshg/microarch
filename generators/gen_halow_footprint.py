"""Generate the Heltec HT-HC01 V2 land pattern.

Geometry is derived from the dimensioned drawing on page 19 of
`research/halow/datasheets/Heltec_HT-HC01_V2_MM6108_Module_Datasheet.pdf`
(rendered to `research/halow/hc01_v2_footprint_zoom.png`), which gives:

    body            18.50 x 14.00 mm
    pad             1.00 x 1.50 mm
    pitch           1.50 mm
    horizontal span 16.50 mm pad-centre to pad-centre  -> 16.50/1.50 + 1 = 12 pads
    vertical span   12.00 mm                            -> 12.00/1.50 + 1 =  9 pads
    inner spans     13.50 mm (= 16.50 - 2*1.50) and 10.50 mm (= 12.00 - 1.50)
                    are the corner-to-corner spans, which is how the drawing
                    makes the ring closure obvious

A ring of 12 + 12 + 9 + 9 counting each corner twice is 42; the corners belong
to the long rows, so the unique total is 12 + 12 + 7 + 7 = 38, which is exactly
the pad count in the pin table (PAD_1..PAD_38). That agreement is the check that
the reading is right.

Numbering direction, established from the pin table clustering rather than
assumed: pads 1..12 are a full long side (12 pads), 13..19 are 7, 20..31 are 12
and 32..38 are 7. So the ring runs 12 / 7 / 12 / 7 -- i.e. one long side, one
short side's interior, the other long side, then the other short side's
interior, clockwise with pad 1 at a corner of the long side. The vendor's own
reference netlist orders the pins the same way, so the assignment is consistent;
the physical pad-1 corner still has to be confirmed against the vendor Altium
`HT-HC01_V2.PcbLib` before the board is ordered, and this note is on the sheet.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "kicad", "parts", "HT-HC01-V2.pretty")

NAME = "HT-HC01-V2"
BODY_W, BODY_H = 18.50, 14.00
PITCH = 1.50
PAD_W, PAD_H = 1.00, 1.50
# pad centres are inset 1.00 mm from the body edge on all four sides
SPAN_X = BODY_W - 2.00          # 16.50
SPAN_Y = BODY_H - 2.00          # 12.00
N_TOP = round(SPAN_X / PITCH) + 1     # 12
N_SIDE = round(SPAN_Y / PITCH) + 1    # 9


def ring():
    """[(pad_number, x, y, side)] for the 38-pad castellated ring."""
    x0, x1 = -SPAN_X / 2, SPAN_X / 2
    y0, y1 = -SPAN_Y / 2, SPAN_Y / 2
    assert (SPAN_X / PITCH).is_integer(), SPAN_X
    assert (SPAN_Y / PITCH).is_integer(), SPAN_Y
    out = []
    n = 0
    # 1..12: top row, left -> right
    for i in range(N_TOP):
        n += 1
        out.append((n, x0 + i * PITCH, y1, "T"))
    # 13..19: right column interior, top -> bottom
    for j in range(1, N_SIDE - 1):
        n += 1
        out.append((n, x1, y1 - j * PITCH, "R"))
    # 20..31: bottom row, right -> left
    for i in range(N_TOP - 1, -1, -1):
        n += 1
        out.append((n, x0 + i * PITCH, y0, "B"))
    # 32..38: left column interior, bottom -> top
    for j in range(N_SIDE - 2, 0, -1):
        n += 1
        out.append((n, x0, y1 - j * PITCH, "L"))
    assert n == 38, n
    return out


def build():
    pads = ring()
    assert len(pads) == 38
    assert len({(round(x, 3), round(y, 3)) for _, x, y, _ in pads}) == 38
    L = []
    a = L.append
    a(f'(footprint "{NAME}"')
    a('\t(version 20241229)')
    a('\t(generator "small-board/gen_halow_footprint.py")')
    a('\t(generator_version "9.0")')
    a('\t(layer "F.Cu")')
    a('\t(descr "Morse Micro MM6108 Wi-Fi HaLow module, 38-pad castellated, '
      '18.5x14x2.6mm (Heltec HT-HC01 V2)")')
    a('\t(tags "module halow mm6108 castellated")')
    a('\t(attr smd)')
    # body on the courtyard, pads stick out 0.5 mm beyond the body outline
    a(f'\t(fp_rect (start {-BODY_W/2:.3f} {-BODY_H/2:.3f}) '
      f'(end {BODY_W/2:.3f} {BODY_H/2:.3f})')
    a('\t\t(stroke (width 0.1) (type default))')
    a('\t\t(fill no)')
    a('\t\t(layer "F.SilkS")')
    a('\t\t(uuid "00000000-0000-0000-0000-0000000000a1")')
    a('\t)')
    a(f'\t(fp_rect (start {-BODY_W/2-0.25:.3f} {-BODY_H/2-0.25:.3f}) '
      f'(end {BODY_W/2+0.25:.3f} {BODY_H/2+0.25:.3f})')
    a('\t\t(stroke (width 0.05) (type default))')
    a('\t\t(fill no)')
    a('\t\t(layer "F.CrtYd")')
    a('\t\t(uuid "00000000-0000-0000-0000-0000000000a2")')
    a('\t)')
    # pin-1 marker: chamfered dot in the corner nearest pad 1
    a(f'\t(fp_circle (center {-BODY_W/2+1.2:.3f} {BODY_H/2-1.2:.3f}) '
      f'(end {-BODY_W/2+1.9:.3f} {BODY_H/2-1.2:.3f})')
    a('\t\t(stroke (width 0.2) (type default))')
    a('\t\t(fill solid)')
    a('\t\t(layer "F.SilkS")')
    a('\t\t(uuid "00000000-0000-0000-0000-0000000000a3")')
    a('\t)')
    # courtyard strips under the pads so reflow wicking is visible in the viewer
    for num, x, y, side in pads:
        layer = "F.Cu"
        # THE PAD GROWS RADIALLY, NOT ALONG THE PITCH. 1.00 x 1.50 with a 1.50
        # pitch leaves ZERO gap between neighbours on the long sides, which DRC
        # reports as shorts between adjacent pads (HALOW_IRQ to HALOW_MISO). The
        # dimensioned drawing gives 1.00 across the pitch and 1.50 radially, so
        # the size rotates with the side: T/B are 1.00 wide x 1.50 tall, L/R are
        # 1.50 wide x 1.00 tall. Gap becomes 0.50 mm everywhere.
        if side in ("T", "B"):
            pw, ph = PAD_W, PAD_H
        else:
            pw, ph = PAD_H, PAD_W
        a(f'\t(pad {num} smd rect (at {x:.3f} {y:.3f} 0) '
          f'(size {pw:.3f} {ph:.3f}) '
          f'(layers "{layer}" "F.Paste" "F.Mask")')
        a(f'\t\t(uuid "00000000-0000-0000-0000-{num:012d}")')
        a('\t)')
    a('\t(model "${KIPRJMOD}/../parts/HT-HC01-V2.3dshapes/HT-HC01-V2.wrl"')
    a('\t\t(offset (xyz 0 0 0))')
    a('\t\t(scale (xyz 1 1 1))')
    a('\t\t(rotate (xyz 0 0 0))')
    a('\t\t(hide)')
    a('\t)')
    a(')')
    return "\n".join(L) + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, NAME + ".kicad_mod")
    txt = build()
    assert txt.count("(pad ") == 38
    open(p, "w", encoding="utf-8", newline="\n").write(txt)
    print("wrote", p, len(txt), "bytes")
    # sanity: report the geometry a reviewer will check
    pads = ring()
    xs = [x for _, x, _, _ in pads]
    ys = [y for _, _, y, _ in pads]
    print(f"span x {min(xs):.2f}..{max(xs):.2f} ({max(xs)-min(xs):.2f} mm)")
    print(f"span y {min(ys):.2f}..{max(ys):.2f} ({max(ys)-min(ys):.2f} mm)")
    counts = {}
    for _, _x, _y, s in pads:
        counts[s] = counts.get(s, 0) + 1
    print("per side:", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
