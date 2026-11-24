"""Generate the MT41K512M16 DDR3L symbol from the transcribed ball map.

easyeda2kicad returned a usable 96-pad land pattern but a **zero-pin** symbol
for C2831669, so the symbol has to be built. Splitting into units the way a
human would: power, address/command, and the two data bytes, so the schematic
can wire one nibble group at a time instead of a 96-pin comb.

Writes `kicad/parts/ddr.kicad_sym` (top-level symbol `MT41K512M16VRP`).
"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "kicad", "parts", "ddr.kicad_sym")
LIBNAME = "ddr"
PART = "MT41K512M16VRP"

G = 2.54          # pin pitch (2 x 1.27 grid)
MARGIN = 2.54
GRID = 1.27       # KiCad schematic grid


def clean(s: str) -> str:
    """Micron writes `CS#`, `A10/AP`; KiCad wants plain names."""
    return (s.replace("#", "N").replace("/", "_").replace(" ", "_")
             .replace("A10_AP", "A10").replace("A12_BCN", "A12"))


def etype(sig: str) -> str:
    if sig in ("VDD", "VDDQ"):
        return "power_in"
    if sig in ("VSS", "VSSQ"):
        return "power_in"
    if sig in ("CK", "CK#", "CKE", "CS#", "ODT", "RAS#", "CAS#", "WE#",
               "RESET#", "BA0", "BA1", "BA2") or sig.startswith("A"):
        return "input"
    if sig in ("ZQ", "VREFCA", "VREFDQ", "NC"):
        return "passive" if sig == "ZQ" else (
            "input" if sig.startswith("VREF") else "no_connect")
    return "bidirectional"      # DQ, DQS, DM


# Units, in the order a human reads the part
UNITS = [
    ("POWER", lambda s: s in ("VDD", "VDDQ", "VSS", "VSSQ")),
    ("ADDR/CMD", lambda s: (s.startswith("A") or s in
                            ("BA0", "BA1", "BA2", "CK", "CK#", "CKE", "CS#",
                             "ODT", "RAS#", "CAS#", "WE#", "RESET#", "ZQ",
                             "VREFCA", "VREFDQ", "NC"))),
    ("DQ 0-7", lambda s: s in ("DQ0", "DQ1", "DQ2", "DQ3", "DQ4", "DQ5",
                               "DQ6", "DQ7", "LDQS", "LDQS#", "LDM")),
    ("DQ 8-15", lambda s: s in ("DQ8", "DQ9", "DQ10", "DQ11", "DQ12", "DQ13",
                                "DQ14", "DQ15", "UDQS", "UDQS#", "UDM")),
]

# reading order inside a unit
ORDER = {
    "POWER": ["VDD", "VDDQ", "VSS", "VSSQ"],
    "ADDR/CMD": ["CK", "CK#", "CKE", "CS#", "ODT", "RAS#", "CAS#", "WE#",
                 "RESET#", "BA0", "BA1", "BA2", "A0", "A1", "A2", "A3", "A4",
                 "A5", "A6", "A7", "A8", "A9", "A10/AP", "A11", "A12/BC#",
                 "A13", "A14", "A15", "ZQ", "VREFCA", "VREFDQ", "NC"],
}


def sort_key(unit, sig):
    if unit in ORDER:
        order = [clean(x) for x in ORDER[unit]]
    else:
        order = []
    name = clean(sig)
    if name in order:
        return (0, order.index(name))
    return (1, _nat(name))


def _nat(s):
    out = []
    for tok in re.split(r"(\d+)", s):
        out.append((0, int(tok)) if tok.isdigit() else (1, tok))
    return out


def emit_pin(p, x, y, angle, length=2.54):
    return (
        f'\t\t\t\t(pin {p["etype"]} line\n'
        f'\t\t\t\t\t(at {K.fmt(x)} {K.fmt(y)} {angle})\n'
        f'\t\t\t\t\t(length {K.fmt(length)})\n'
        f'\t\t\t\t\t(name "{p["name"]}"\n'
        f'\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n'
        f'\t\t\t\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n'
        f'\t\t\t\t\t)\n'
        f'\t\t\t\t\t(number "{p["ball"]}"\n'
        f'\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n'
        f'\t\t\t\t\t\t\t\t(size 1.016 1.016)\n\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n'
        f'\t\t\t\t\t)\n'
        f'\t\t\t\t)'
    )


def unit_block(unit_no, title, pins):
    n = len(pins)
    half = math.ceil(n / 2)
    left, right = pins[:half], pins[half:]
    rows = max(len(left), len(right))
    height = max(rows * G + 2 * MARGIN, 20)
    height = math.ceil(height / (2 * GRID)) * (2 * GRID)
    longest = max((len(p["name"]) for p in pins), default=8)
    # Body width must be a whole number of 1.27 mm grid steps. A width derived
    # straight from the text length (e.g. 22.54 mm = 17.75 * 1.27) puts every
    # pin a quarter grid off, so no wire or power symbol can ever attach: the
    # wire end snaps to the grid and the pin does not move, and the connection
    # vanishes while still looking connected. Ceil to the grid instead.
    half_w = max(20.0, (longest * 1.05 + 6) / 2)
    half_w = math.ceil(half_w / GRID) * GRID

    def ypos(i):
        return height / 2 - MARGIN - i * G

    out = [
        f'\t\t(symbol "{PART}_{unit_no}_1"',
        f'\t\t\t(rectangle',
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


def main():
    from ddr_ballmap import all_balls
    balls = all_balls()

    singles = []
    multis = []
    for ball, sig in balls:
        name = clean(sig)
        if sig in ("VSS", "VSSQ", "VDD", "VDDQ"):
            multis.append({"ball": ball, "name": name, "sig": sig,
                           "etype": etype(sig)})
        else:
            singles.append({"ball": ball, "name": name, "sig": sig,
                            "etype": etype(sig)})

    # Every one of the 96 balls needs its own pin, because KiCad maps symbol pin
    # numbers to footprint pad numbers one-to-one: collapsing the 39 power balls
    # into 4 pins would leave 35 BGA pads unrouted. Real BGA symbols therefore
    # repeat the pin *name* ("VDD" x9) with distinct numbers, which KiCad accepts
    # and which keeps the land pattern fully wired.
    blocks = []
    dims = {}

    pw_order = ["VDD", "VDDQ", "VSS", "VSSQ"]
    pw_pins = []
    for sig in pw_order:
        subset = sorted((p for p in multis if p["sig"] == sig),
                        key=lambda p: _nat(p["ball"]))
        for p in subset:
            pw_pins.append({"name": clean(sig), "ball": p["ball"],
                            "etype": "power_in"})
    blk, dim = unit_block(1, "POWER", pw_pins)
    blocks.append(blk)
    dims[1] = (len(pw_pins),) + dim
    print(f"  unit 1 {'POWER':10s} {len(pw_pins):3d} pins  "
          f"{dim[0]:.0f} x {dim[1]:.0f} mm")

    unit_no = 2
    for title, pred in UNITS[1:]:
        sel = [p for p in singles if pred(p["sig"])]
        if not sel:
            continue
        sel.sort(key=lambda p: sort_key(title, p["sig"]))
        blk, dim = unit_block(unit_no, title, sel)
        blocks.append(blk)
        dims[unit_no] = (len(sel),) + dim
        print(f"  unit {unit_no} {title:10s} {len(sel):3d} pins  "
              f"{dim[0]:.0f} x {dim[1]:.0f} mm")
        unit_no += 1

    total = sum(v[0] for v in dims.values())
    print(f"  total {total} pins in {len(blocks)} units")
    assert total == 96, total

    head = [
        "(kicad_symbol_lib",
        "\t(version 20231120)",
        '\t(generator "small-board/gen_ddr_symbol.py")',
        '\t(generator_version "9.0")',
        f'\t(symbol "{PART}"',
        "\t\t(pin_names\n\t\t\t(offset 1.016)\n\t\t)",
        "\t\t(exclude_from_sim no)",
        "\t\t(in_bom yes)",
        "\t\t(on_board yes)",
        '\t\t(property "Reference" "U"',
        "\t\t\t(at 0 5.08 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t)\n\t\t)",
        f'\t\t(property "Value" "{PART}"',
        "\t\t\t(at 0 -5.08 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t)\n\t\t)",
        '\t\t(property "Footprint" '
        '"MT41K512M16:FBGA-96_L14.0-W8.0-R16-C6-P0.80-TL"',
        "\t\t\t(at 0 -7.62 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)",
        '\t\t(property "Datasheet" '
        '"https://www.lcsc.com/datasheet/C2831669.pdf"',
        "\t\t\t(at 0 -10.16 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)",
        '\t\t(property "Description" '
        '"Micron 8Gb x16 DDR3L-1600 TwinDie, FBGA-96, single rank"',
        "\t\t\t(at 0 -12.7 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)\n\t\t)",
    ]
    tail = ["\t)", ")"]
    text = "\n".join(head + blocks + tail) + "\n"
    open(OUT, "w", encoding="utf-8").write(text)
    print("wrote", OUT, len(text), "bytes")


if __name__ == "__main__":
    main()