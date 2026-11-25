"""Default footprints for two-pin passives, chosen from the value.

WHY THIS EXISTS

78 of the 289 components reached the netlist with an EMPTY footprint: every
capacitor and resistor drawn through `Res(...)` or `Sheet.decouple(...)` omitted
the argument, so a PCB built from that netlist would have 78 parts with nothing
to place. Fixing it at 78 call sites is 78 chances to miss one; fixing it here
means a passive cannot exist without a land pattern.

The mapping is deliberately coarse -- 0402 unless the part is physically too
small to be, which is the rule a person applies when choosing a package from a
value. Anything with an unusual requirement (the 10 mOhm shunt, the ferrites
next to a radio) passes `footprint=` explicitly and never reaches this.
"""

_CAP_0402 = "Capacitor_SMD:C_0402_1005Metric"
_CAP_0603 = "Capacitor_SMD:C_0603_1608Metric"
_CAP_0805 = "Capacitor_SMD:C_0805_2012Metric"
_RES_0402 = "Resistor_SMD:R_0402_1005Metric"
_RES_0805 = "Resistor_SMD:R_0805_2012Metric"
_IND_0603 = "Inductor_SMD:L_0603_1608Metric"
_IND_0805 = "Inductor_SMD:L_0805_2012Metric"
_LED_0603 = "LED_SMD:LED_0603_1608Metric"

# Multipliers keyed by the letter that can appear as a SUFFIX or INFIX.
_MULT = {
    "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3,
    "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9,
    "R": 1.0, "r": 1.0, "": 1.0,
}

# Trailing unit spellings to drop before parsing the number.
_UNIT_TAIL = ("F", "H", "Ohm", "ohm", "Ω", "A", "V", "W", "%")


def value_of(text):
    """Leading value of a schematic value string, in base SI units, or None.

    Handles every spelling that actually appears in this design:
        '10uF' '1uF' '2.2uF' '100nF' '12pF' '27pF' '1nF' '10uF' '22uF'
        '100k' '4k7' '0R' '10k' '68.1k 1%' '40.2 1%' '10m 1%' '240R 1%'
        '0.47uH 4A' '2.2uH 3A' '1.5uH 4A' '60R 4A' '22MHz' '32.768kHz'
        'RED' (-> None)
    '4k7' and '2u2' use the multiplier letter as a decimal point, which is the
    convention this whole design writes values in.
    """
    if not text:
        return None
    tok = text.strip().split()[0]

    # Strip a trailing unit spelling repeatedly: '10uF' -> '10u', '240R' -> '240'.
    changed = True
    while changed:
        changed = False
        for tail in _UNIT_TAIL:
            if tok.endswith(tail) and len(tok) > len(tail):
                tok = tok[: -len(tail)]
                changed = True
                break
    if not tok:
        return None

    # Infix multiplier: a multiplier letter BETWEEN digits is a decimal point.
    for i in range(1, len(tok) - 1):
        c = tok[i]
        if c in _MULT and tok[i - 1].isdigit() and tok[i + 1].isdigit():
            base = float(tok[:i] + "." + tok[i + 1:])
            return base * _MULT[c]

    # Trailing multiplier: '10k' -> 10e3, '10u' -> 10e-6, '10m' -> 10e-3.
    if tok[-1] in _MULT and len(tok) > 1:
        head = tok[:-1]
        try:
            return float(head) * _MULT[tok[-1]]
        except ValueError:
            pass

    try:
        return float(tok)
    except ValueError:
        return None


def for_passive(lib_id, value, ref=""):
    """Footprint for a two-pin part, or None when the caller must decide."""
    libname, part = lib_id.split(":", 1)
    n = value_of(value)
    low = value.lower()

    if part == "C_Small":
        if n is None:
            return _CAP_0402
        # Epsilon matters: 10uF parses to 9.999999999999999e-06 in binary
        # floating point, so a plain `>= 10e-6` sends every 10uF cap to 0603.
        if n >= 10e-6 * (1 - 1e-9):
            return _CAP_0805
        if n >= 1e-6 * (1 - 1e-9):
            return _CAP_0603
        return _CAP_0402

    if part == "R_Small":
        # A shunt or a sub-100 mOhm part is a power resistor, not a 0402.
        if n is not None and 0 < n < 0.1:
            return _RES_0805
        return _RES_0402

    if part == "L_Small":
        # Anything carrying a current rating is a shielded power inductor.
        if "a" in low.replace(" ", "")[-4:] or any(
                s in low for s in ("4a", "3a", "2a")):
            return _IND_0805
        return _IND_0603

    if part == "FerriteBead_Small":
        return _IND_0805

    if part == "LED_Small":
        return _LED_0603

    if part == "Fuse_Small":
        return "Fuse:Fuse_1206_3216Metric"

    return None
