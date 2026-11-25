"""Generate the RK3562 schematic symbol: one part, split into functional units.

Rockchip's own EVB schematics draw the SoC as a stack of functional blocks
(DDR, storage, display, ...), not as one 478-pin rectangle, because one
rectangle is unusable. This generator reproduces that convention, and every pin
keeps its real BGA ball designator so the symbol stays cross-referenceable
against the datasheet.

Pin names are the datasheet primary function (stripped of Rockchip's _d/_u/_z
drive-strength suffixes). Board net names are applied later with wires and
labels, which is how real schematics separate "what the chip calls it" from
"what the board calls it".
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_sch as K

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BALLS = os.path.join(ROOT, "research", "rk3562", "ball_map.json")
NAMES = os.path.join(ROOT, "research", "rk3562", "pin_names.json")
OUT_SYM = os.path.join(ROOT, "kicad", "parts", "small-board.kicad_sym")

LIBNAME = "small-board"
PART = "RK3562"

G = 2.54                      # pin pitch (2 x 1.27 grid)
MARGIN = 2.54                 # body margin above the first / below the last pin
TOP_TITLE = 2.54              # extra room for the unit title inside the body
GRID = 1.27                   # KiCad schematic grid

# --- unit assignment -------------------------------------------------------
# (unit id, display title, which balls, left/right split rule)
UNITS = [
    ("PWR", "POWER"),
    ("GND", "GROUND"),
    ("DDR", "DDR3L"),
    ("MEM", "eMMC / SD"),
    ("USB", "USB / PCIe"),
    ("DSI", "MIPI DSI"),
    ("CSI", "MIPI CSI"),
    ("AUD", "AUDIO"),
    ("SYS", "SYSTEM"),
    ("GPIO", "SPARE GPIO"),
]

# ball_map classes that belong to each signal unit
CLS_UNIT = {
    "DDR": "DDR",
    "EMMC": "MEM", "SDIO": "MEM",
    "USB": "USB", "PCIE": "USB", "USB3": "USB",
    "MIPI_DSI": "DSI",
    "MIPI_CSI": "CSI",
    "AUDIO": "AUD",
    "DEBUG": "SYS", "I2C": "SYS", "CLK": "SYS", "PMU": "SYS",
    "SPI": "SYS", "PWM": "SYS", "OTHER": "SYS",
    "VIDEO": "GPIO", "VIDEO_OUT": "GPIO",
}

SUFFIX = re.compile(r"_(d|u|z|pu|pd|dpu)$")


def clean(name: str) -> str:
    """Strip Rockchip's drive-strength suffix: GPIO0_A2_d -> GPIO0_A2."""
    return SUFFIX.sub("", name)


def etype(name: str, cls: str) -> str:
    if cls == "GND":
        return "power_in"
    if name.startswith("DDR_RZQ"):
        return "passive"
    if name.startswith("SARADC"):
        return "input"
    if name.startswith(("OSC_", "REF_CLK", "CLK_32K")):
        return "input"
    return "bidirectional"


def load():
    balls = json.load(open(BALLS, encoding="utf-8"))
    names = json.load(open(NAMES, encoding="utf-8"))
    reasons = names["reasons"]
    del reasons
    chosen = names["names"]
    return balls, chosen


def bucket(balls, chosen):
    """Assign every ball to one unit, and decide its display name."""
    out = {u: [] for u, _ in UNITS}
    for b in balls:
        ball = b["ball"]
        name = clean(chosen[ball])
        cls = b["cls"]
        if cls == "GND":
            unit = "GND"
        elif _is_power_rail(chosen[ball]):
            unit = "PWR"
        else:
            unit = CLS_UNIT.get(cls, "SYS")
        out[unit].append({
            "ball": ball, "name": name, "cls": cls,
            "etype": etype(name, cls),
            "x": b["x"], "y": b["y"],
        })
    return out


RAIL = re.compile(r"^(VDD_|VCCIO|AVDD|DDRPHY_VDD|USB_AVDD|MIPI_CSI_RX\d*_AVDD|"
                  r"SARADC\d*_AVDD|PMU_VDD|PMUIO|SYSPLL_AVDD|PMUPLL_AVDD|"
                  r"OTP_VCC|MULTI_PHY_AVDD)")


def _is_power_rail(name: str) -> bool:
    return bool(RAIL.match(name))


# --- ordering inside a unit ------------------------------------------------
DDR_ORDER = ["DDR3_A", "DDR3_BA", "DDR3_CKE", "DDR3_CS", "DDR3_ODT",
             "DDR3_RASN", "DDR3_CASN", "DDR3_WEN", "DDR3_RESETN",
             "DDR3_CLKP", "DDR3_CLKN", "DDR3_DQ", "DDR3_DQS", "DDR3_DM",
             "DDR_RZQ", "DDR_VREFOUT"]


def sort_key(unit, p):
    name = p["name"]
    if unit == "DDR":
        for i, pref in enumerate(DDR_ORDER):
            if name.startswith(pref):
                # numeric suffix so DQ2 sorts before DQ10
                m = re.search(r"(\d+)([PN]?)$", name)
                n = int(m.group(1)) if m else 0
                return (i, n, name)
        return (99, 0, name)
    if unit == "PWR":
        # group by rail then by the trailing index
        base = re.sub(r"_\d+$", "", name)
        m = re.search(r"_(\d+)$", name)
        return (base, int(m.group(1)) if m else 0, p["ball"])
    if unit == "GND":
        return (p["y"], p["x"])
    # signals: natural string order with numbers compared numerically
    return tuple(_nat(name))


def _nat(s):
    for tok in re.split(r"(\d+)", s):
        yield (0, int(tok)) if tok.isdigit() else (1, tok)


# --- geometry + emission ---------------------------------------------------
def emit_pin(p, x, y, angle, length=2.54):
    return (
        f'\t\t\t\t(pin {p["etype"]} line\n'
        f'\t\t\t\t\t(at {K.fmt(x)} {K.fmt(y)} {angle})\n'
        f'\t\t\t\t\t(length {K.fmt(length)})\n'
        f'\t\t\t\t\t(name "{p["name"]}"\n'
        f'\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t\t(size 1.27 1.27)\n'
        f'\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n'
        f'\t\t\t\t\t(number "{p["ball"]}"\n'
        f'\t\t\t\t\t\t(effects\n\t\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t\t(size 1.016 1.016)\n'
        f'\t\t\t\t\t\t\t)\n\t\t\t\t\t\t)\n\t\t\t\t\t)\n'
        f'\t\t\t\t)'
    )


def unit_block(unit_no, title, pins):
    """Build one `(symbol "RK3562_<unit_no>_1" ...)` block.

    KiCad's unit-block naming is `<PART>_<unit_number>_<bodystyle>`, verified
    against the ECC83 demo (`ECC83_1_0`, `ECC83_1_1`, `ECC83_2_1`, ...). The
    unit *number* is positional, so a unit cannot carry its own name -- the
    human-readable title goes in a `text` element inside the body instead.
    """
    n = len(pins)
    # split evenly; big units get wider bodies rather than taller ones where it
    # helps, but a single column per side is the readable default
    left = pins[:math.ceil(n / 2)]
    right = pins[math.ceil(n / 2):]
    rows = max(len(left), len(right))
    # The unit title is drawn INSIDE the body at top-left, so the first pin must
    # clear it by one pitch. Without the extra TOP_TITLE the title printed on
    # top of the first pin name (sheet 08: "USB / PCIe" over PCIE20_CLKREQN_M0).
    height = max(rows * G + 2 * MARGIN + TOP_TITLE, 20)
    # Body geometry must land on the 1.27 mm grid, or no wire can attach to a
    # pin: the wire snaps to the grid and the pin does not move.
    height = math.ceil(height / (2 * GRID)) * (2 * GRID)

    # body width: wide enough for the longest pin name on either side
    # HALF width must fit one full column of the longest pin name plus a small
    # centre gap: names are drawn inward from both edges, so two columns share
    # the body. Using the total-width formula here made both columns overlap.
    longest = max((len(p["name"]) for p in pins), default=8)
    half_w = max(20.0, longest * 1.05 + 5.0)
    half_w = math.ceil(half_w / GRID) * GRID

    def ypos(i):
        return height / 2 - MARGIN - TOP_TITLE - i * G

    body = []
    body.append(
        f'\t\t(symbol "{PART}_{unit_no}_1"\n'
        f'\t\t\t(rectangle\n'
        f'\t\t\t\t(start {K.fmt(-half_w)} {K.fmt(-height / 2)})\n'
        f'\t\t\t\t(end {K.fmt(half_w)} {K.fmt(height / 2)})\n'
        f'\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n\t\t\t\t)\n'
        f'\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n'
        f'\t\t\t)\n'
        f'\t\t\t(text "{title}"\n'
        f'\t\t\t\t(at {K.fmt(-half_w + 1.27)} {K.fmt(height / 2 - 1.27)} 0)\n'
        f'\t\t\t\t(effects\n\t\t\t\t\t(font\n\t\t\t\t\t\t(size 1.27 1.27)\n'
        f'\t\t\t\t\t\t(bold yes)\n\t\t\t\t\t)\n\t\t\t\t\t(justify left bottom)\n'
        f'\t\t\t\t)\n\t\t\t)'
    )
    for i, p in enumerate(left):
        body.append(emit_pin(p, -(half_w + 2.54), ypos(i), 0))
    for i, p in enumerate(right):
        body.append(emit_pin(p, half_w + 2.54, ypos(i), 180))
    body.append("\t\t)")
    return "\n".join(body), (half_w, height)


# A unit's height is (pins/2)*2.54mm + margin. 80 pins = 40/side = 104 mm, which
# still fits an A4 sheet with room for a title block. The limit exists only to
# keep massive ground banks drawable -- functional units must never be split
# just because they are large (a 76-ball DDR unit belongs on one sheet).
MAXPINS = 80


def split_units(groups):
    """Split oversized units so every block fits an A4 page.

    A KiCad unit has one body rectangle and pins on its perimeter, so a 165-ball
    ground cannot be drawn as a single column: 83 pins/side is 211 mm, taller
    than the sheet. Real large-part symbols (FPGAs, big MCUs) split power and
    ground into numbered units, so GND becomes GROUND 1/3 ... 3/3.
    """
    out = []
    for unit, title in UNITS:
        pins = groups[unit]
        assert pins, f"unit {unit} is empty"
        # Balanced split: k chunks of near-equal size, not one full chunk plus a
        # runt. 60 pins becomes 30/30, not 56/4.
        k = -(-len(pins) // MAXPINS)
        base, extra = divmod(len(pins), k)
        chunks = []
        i = 0
        for n in range(k):
            take = base + (1 if n < extra else 0)
            chunks.append(pins[i:i + take])
            i += take
        for n, chunk in enumerate(chunks, start=1):
            label = title if len(chunks) == 1 else f"{title} {n}/{len(chunks)}"
            suffix = "" if len(chunks) == 1 else str(n)
            out.append((unit + suffix, label, chunk))
    return out


def build():
    balls, chosen = load()
    groups = bucket(balls, chosen)
    for unit, _ in UNITS:
        groups[unit].sort(key=lambda p, u=unit: sort_key(u, p))

    blocks = []
    dims = {}
    for i, (unit, title, pins) in enumerate(split_units(groups), start=1):
        blk, dim = unit_block(i, title, pins)
        blocks.append(blk)
        dims[unit] = (len(pins),) + dim
        print(f"  unit {i:2d} {unit:6s} {len(pins):4d} pins  "
              f"body {dim[0] * 2:.0f} x {dim[1]:.0f} mm")

    total = sum(len(groups[u]) for u, _ in UNITS)
    assert total == 478, f"lost balls: {total}"
    assert sum(len(p) for _, _, p in split_units(groups)) == 478
    print(f"  total {total} pins in {len(blocks)} units")

    head = [
        # A standalone .kicad_sym file names its symbols WITHOUT a library
        # prefix (the demo libraries all look like `(symbol "ECC83"`); only the
        # copies embedded in a schematic's lib_symbols carry "Lib:Name".
        f'\t(symbol "{PART}"',
        "\t\t(pin_names",
        "\t\t\t(offset 0.254)",
        "\t\t)",
        "\t\t(exclude_from_sim no)",
        "\t\t(in_bom yes)",
        "\t\t(on_board yes)",
        '\t\t(property "Reference" "U"',
        "\t\t\t(at 0 5.08 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)",
        "\t\t)",
        f'\t\t(property "Value" "{PART}"',
        "\t\t\t(at 0 2.54 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)",
        "\t\t)",
        '\t\t(property "Footprint" "RK3562:BGA-478_L13.9-W13.9_RK3562"',
        "\t\t\t(at 0 0 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)",
        "\t\t)",
        '\t\t(property "Datasheet" "https://www.rock-chips.com/RK3562"',
        "\t\t\t(at 0 0 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)",
        "\t\t)",
        '\t\t(property "Description" "Rockchip RK3562 quad-core Cortex-A53 SoC, '
        'FCCSP478L 13.9x13.9mm"',
        "\t\t\t(at 0 0 0)",
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n"
        "\t\t\t\t(hide yes)\n\t\t\t)",
        "\t\t)",
    ]
    body = "\n".join(head + blocks + ["\t)"])
    return body, dims


def main():
    body, dims = build()
    os.makedirs(os.path.dirname(OUT_SYM), exist_ok=True)
    text = ("(kicad_symbol_lib\n"
            "\t(version 20241209)\n"
            '\t(generator "kicad_symbol_editor")\n'
            '\t(generator_version "9.0")\n' + body + "\n)\n")
    open(OUT_SYM, "w", encoding="utf-8").write(text)
    print("wrote", OUT_SYM, os.path.getsize(OUT_SYM), "bytes")

    # the same block is what a schematic embeds, so keep a copy for reuse
    emb = os.path.join(ROOT, "kicad", "parts", "rk3562_libsymbols.txt")
    open(emb, "w", encoding="utf-8").write(body + "\n")
    print("wrote", emb)


if __name__ == "__main__":
    main()
