"""Generate the KLM8G1GETF eMMC symbol.

easyeda2kicad gave a usable FBGA-153 land pattern but drew the symbol as a single
153-pin comb: with the 120 NC/RFU balls included the body is 130 mm tall on the
sheet, and 120 no-connect crosses dominate the drawing. That is not what a human
would draw, and it makes the 33 real nets hard to read.

So the symbol is split the way a person splits it:

  unit 1  "eMMC 5.1"   33 pins  -- signals, VCC, VCCQ, VDDI, VDDF, VSS
  unit 2  "NC / RFU"  120 pins  -- placed once, all no-connected, 1.27 pitch

Unit 2 keeps every ball so that pin numbers still match the 153 footprint pads
one-for-one (a BGA pad without a pin is unroutable, which is the failure the DDR
symbol taught us). Its smaller pitch keeps the body at ~50 mm instead of 300.

Writes `kicad/parts/emmc.kicad_sym`, top-level symbol `KLM8G1GETF-B041`.
"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "kicad", "parts", "emmc.kicad_sym")
LIBNAME = "emmc"
PART = "KLM8G1GETF-B041"
GRID = 1.27
MARGIN = 2.54


def emit_pin(p, x, y, ang):
    return (
        f'\t\t\t(pin {p["etype"]} line\n'
        f'\t\t\t\t(at {K.fmt(x)} {K.fmt(y)} {ang})\n'
        f'\t\t\t\t(length 2.54)\n'
        f'\t\t\t\t(name "{p["name"]}"\n'
        f'\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
        f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n'
        f'\t\t\t\t)\n'
        f'\t\t\t\t(number "{p["ball"]}"\n'
        f'\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
        f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n'
        f'\t\t\t\t)\n'
        f'\t\t\t)')


def unit_block(unit_no, title, pins, pitch=2.54, side_pitch=None):
    """Lay the pins out in one left column and one right column.

    When there are far more pins than fit readably in two columns the caller
    passes a small `pitch`; the body height follows the pin count, so a 120-pin
    NC unit at 1.27 mm pitch stays about half the height of a 153-pin unit at
    2.54 mm.
    """
    n = len(pins)
    half = math.ceil(n / 2)
    left, right = pins[:half], pins[half:]
    rows = max(len(left), len(right))
    height = max(rows * pitch + 2 * MARGIN, 20)
    height = math.ceil(height / (2 * GRID)) * (2 * GRID)
    longest = max((len(p["name"]) for p in pins), default=8)
    half_w = max(20.0, (longest * 1.05 + 6) / 2)
    # Whole grid steps, or every pin lands a quarter grid off and no wire can
    # ever attach (see gen_ddr_symbol.py for the full failure story).
    half_w = math.ceil(half_w / GRID) * GRID

    def ypos(i):
        return height / 2 - MARGIN - i * pitch

    out = [
        f'\t\t(symbol "{PART}_{unit_no}_1"',
        '\t\t\t(rectangle',
        f'\t\t\t\t(start {K.fmt(-half_w)} {K.fmt(-height / 2)})',
        f'\t\t\t\t(end {K.fmt(half_w)} {K.fmt(height / 2)})',
        '\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)',
        '\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)',
        '\t\t\t)',
        f'\t\t\t(text "{title}"',
        f'\t\t\t\t(at {K.fmt(-half_w + 1.27)} {K.fmt(height / 2 - 1.27)} 0)',
        '\t\t\t\t(effects\n\t\t\t\t\t(font\n\t\t\t\t\t\t(size 1.27 1.27)\n'
        '\t\t\t\t\t\t(bold yes)\n\t\t\t\t\t)\n'
        '\t\t\t\t\t(justify left bottom)\n\t\t\t\t)',
        '\t\t\t)',
    ]
    for i, p in enumerate(left):
        out.append(emit_pin(p, -(half_w + 2.54), ypos(i), 0))
    for i, p in enumerate(right):
        out.append(emit_pin(p, half_w + 2.54, ypos(i), 180))
    out.append("\t\t)")
    return "\n".join(out), (2 * half_w, height)


# ------------------------------------------------------------------ pin list
# ball -> (name, electrical type). Taken from the Samsung KLM8G1GETF-B041
# datasheet pin table; the NC/RFU balls are the complement of the 33 used balls
# in the 153-pad land pattern, so the two sets always sum to 153.
ACTIVE = {
    "M6": ("CLK", "input"),
    "M5": ("CMD", "bidirectional"),
    "A3": ("DAT0", "bidirectional"), "A4": ("DAT1", "bidirectional"),
    "A5": ("DAT2", "bidirectional"), "B2": ("DAT3", "bidirectional"),
    "B3": ("DAT4", "bidirectional"), "B4": ("DAT5", "bidirectional"),
    "B5": ("DAT6", "bidirectional"), "B6": ("DAT7", "bidirectional"),
    "H5": ("DataStrobe", "input"),
    "K5": ("RSTN", "input"),
    "C6": ("VCCQ", "power_in"), "M4": ("VCCQ", "power_in"),
    "N4": ("VCCQ", "power_in"), "P3": ("VCCQ", "power_in"),
    "P5": ("VCCQ", "power_in"),
    "E6": ("VCC", "power_in"), "F5": ("VCC", "power_in"),
    "J10": ("VCC", "power_in"),
    "K9": ("VDDF", "power_in"),
    "C2": ("VDDI", "power_out"),
    "A6": ("VSS", "power_in"), "C4": ("VSS", "power_in"),
    "E7": ("VSS", "power_in"), "G5": ("VSS", "power_in"),
    "H10": ("VSS", "power_in"), "J5": ("VSS", "power_in"),
    "K8": ("VSS", "power_in"), "N2": ("VSS", "power_in"),
    "N5": ("VSS", "power_in"), "P4": ("VSS", "power_in"),
    "P6": ("VSS", "power_in"),
}

# Ordering inside unit 1: data bus first (it is what you route), then control,
# then power rails, then ground.
U1_ORDER = (["A3", "A4", "A5", "B2", "B3", "B4", "B5", "B6"]
            + ["M6", "M5", "H5", "K5"]
            + ["C6", "M4", "N4", "P3", "P5", "E6", "F5", "J10", "K9", "C2"]
            + ["A6", "C4", "E7", "G5", "H10", "J5", "K8", "N2", "N5", "P4",
               "P6"])


def pads():
    """Every pad number in the fetched land pattern, so nothing is left without
    a pin."""
    import glob
    fp = glob.glob(os.path.join(ROOT, "kicad", "parts", "KLM8G1GETF.pretty",
                                "*.kicad_mod"))[0]
    txt = open(fp, encoding="utf-8").read()
    return [m.group(1) for m in
            re.finditer(r'\(pad "?([A-Z]+\d+)"? ', txt)]


def row_key(b):
    m = re.match(r"([A-Z]+)(\d+)", b)
    return (m.group(1), int(m.group(2)))


def main():
    import kicad_sch as K2
    assert len(U1_ORDER) == len(ACTIVE) == 33, (len(U1_ORDER), len(ACTIVE))
    assert set(U1_ORDER) == set(ACTIVE), "U1_ORDER/ACTIVE disagree"

    allpads = pads()
    assert len(allpads) == 153, len(allpads)
    missing = [b for b in ACTIVE if b not in allpads]
    assert not missing, missing

    u1 = [{"ball": b, "name": ACTIVE[b][0], "etype": ACTIVE[b][1]}
          for b in U1_ORDER]
    nc = sorted((b for b in allpads if b not in ACTIVE), key=row_key)
    assert len(nc) == 120, len(nc)
    u2 = [{"ball": b, "name": "NC", "etype": "no_connect"} for b in nc]

    b1, (w1, h1) = unit_block(1, "eMMC 5.1  8GB  HS400", u1, pitch=2.54)
    b2, (w2, h2) = unit_block(2, "NC / RFU - no connect", u2, pitch=1.27)

    head = [
        f'\t(symbol "{PART}"',
        '\t\t(pin_names\n\t\t\t(offset 1.016)\n\t\t)',
        '\t\t(exclude_from_sim no)',
        '\t\t(in_bom yes)',
        '\t\t(on_board yes)',
    ]
    props = [
        ("Reference", "U", 0.0, h1 / 2 + 2.54),
        ("Value", PART, 0.0, -h1 / 2 - 2.54),
        ("Footprint", "KLM8G1GETF:FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041",
         0.0, -h1 / 2 - 5.08),
        ("Datasheet", "", 0.0, -h1 / 2 - 7.62),
        ("Description", "8GB eMMC 5.1, HS400, FBGA-153 11.5x13mm", 0.0,
         -h1 / 2 - 10.16),
    ]
    for i, (name, val, px, py) in enumerate(props):
        head += [
            '\t\t(property "%s" "%s"' % (name, val),
            f'\t\t\t(at {K.fmt(px)} {K.fmt(py)} 0)',
            '\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)',
            '\t\t\t)' if i < 2 else '\t\t\t\t(hide yes)\n\t\t\t)',
            '\t\t)',
        ]
    head += ['\t\t(symbol "%s_0_1"' % PART]
    head += ['\t\t)']

    body = "\n".join(head) + "\n" + b1 + "\n" + b2 + "\n\t)\n"

    out = ('(kicad_symbol_lib\n\t(version 20231120)\n\t(generator "small-board")\n'
           '\t(generator_version "9.0")\n' + body + ')\n')
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write(out)
    print("wrote %s (%d bytes)  u1=%d u2=%d  body1 %.1fx%.1f body2 %.1fx%.1f"
          % (OUT, len(out), len(u1), len(u2), w1, h1, w2, h2))

    # Verify the library parses and every pad has a pin.
    K2.LOCAL_LIBS[LIBNAME] = OUT
    u = K2.pin_units(LIBNAME, PART)
    assert sorted(u) == [1, 2], sorted(u)
    got = set(u[1]) | set(u[2])
    assert got == set(allpads), (sorted(set(allpads) - got)[:5],
                                 sorted(got - set(allpads))[:5])
    print("pin/pad sets match: %d pins over units %s" % (len(got), sorted(u)))


if __name__ == "__main__":
    main()
