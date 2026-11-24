"""MT41K512M16VRP-107 IT:P (8 Gbit x16 DDR3L TwinDie) 96-ball FBGA ball map.

Transcribed from Micron datasheet figure 2 "96-Ball FBGA - x16 (Top View)",
page 6 of `research/memory/MT41K512M16VRP.pdf` (CCM005-1005363231-10357,
Rev. D 01/20). Rendered crops used for reading:
`research/memory/ddr_ballmap_p6.png` and `ddr_ballmap_p6_bottom.png`.

The package is 16 rows (A..T, skipping I) x 9 columns, but columns 4,5,6 are
depopulated, leaving the 6 columns 1,2,3,7,8,9 that the easyeda2kicad footprint
also contains -- so this table and that land pattern are consistent (96 pads).

This file exists because easyeda2kicad returned a **zero-pin** symbol for
C2831669: the land pattern is usable, the symbol is not, so the symbol must be
built from this map.
"""

# (row, {column: ball_name})
BALLS = {
    "A": {1: "VDDQ",  2: "DQ13", 3: "DQ15", 7: "DQ12", 8: "VDDQ",  9: "VSS"},
    "B": {1: "VSSQ",  2: "VDD",  3: "VSS",  7: "UDQS#", 8: "DQ14", 9: "VSSQ"},
    "C": {1: "VDDQ",  2: "DQ11", 3: "DQ9",  7: "UDQS", 8: "DQ10",  9: "VDDQ"},
    "D": {1: "VSSQ",  2: "VDDQ", 3: "UDM",  7: "DQ8",  8: "VSSQ",  9: "VDD"},
    "E": {1: "VSS",   2: "VSSQ", 3: "DQ0",  7: "LDM",  8: "VSSQ",  9: "VDDQ"},
    "F": {1: "VDDQ",  2: "DQ2",  3: "LDQS", 7: "DQ1",  8: "DQ3",   9: "VSSQ"},
    "G": {1: "VSSQ",  2: "DQ6",  3: "LDQS#", 7: "VDD", 8: "VSS",   9: "VSSQ"},
    "H": {1: "VREFDQ", 2: "VDDQ", 3: "DQ4", 7: "DQ7",  8: "DQ5",   9: "VDDQ"},
    "J": {1: "NC",    2: "VSS",  3: "RAS#", 7: "CK",   8: "VSS",   9: "NC"},
    "K": {1: "ODT",   2: "VDD",  3: "CAS#", 7: "CK#",  8: "VDD",   9: "CKE"},
    "L": {1: "NC",    2: "CS#",  3: "WE#",  7: "A10/AP", 8: "ZQ",  9: "NC"},
    "M": {1: "VSS",   2: "BA0",  3: "BA2",  7: "A15",  8: "VREFCA", 9: "VSS"},
    "N": {1: "VDD",   2: "A3",   3: "A0",   7: "A12/BC#", 8: "BA1", 9: "VDD"},
    "P": {1: "VSS",   2: "A5",   3: "A2",   7: "A1",   8: "A4",    9: "VSS"},
    "R": {1: "VDD",   2: "A7",   3: "A9",   7: "A11",  8: "A6",    9: "VDD"},
    "T": {1: "VSS",   2: "RESET#", 3: "A13", 7: "A14", 8: "A8",    9: "VSS"},
}

ROWS = list(BALLS)


def ball_name(row: str, col: int) -> str:
    return BALLS[row][col]


def all_balls():
    """[(ball, signal), ...] in reading order."""
    out = []
    for r in ROWS:
        for c in sorted(BALLS[r]):
            out.append((f"{r}{c}", BALLS[r][c]))
    return out


if __name__ == "__main__":
    balls = all_balls()
    print(f"{len(balls)} balls")
    from collections import Counter
    sig = [s for _, s in balls]
    print("distinct signals:", len(set(sig)))
    # data bus sanity
    dq = sorted(s for s in sig if s.startswith("DQ"))
    print("DQ count:", len(dq))
    assert len(dq) == 16, dq
    # address bus sanity: A0..A15 plus A10/AP and A12/BC#
    addr = sorted(s for s in sig if s.startswith("A") and s[1:2].isdigit())
    print("address balls:", len(addr), addr)
    for need in ("CK", "CK#", "CKE", "CS#", "ODT", "RAS#", "CAS#", "WE#",
                 "BA0", "BA1", "BA2", "RESET#", "ZQ", "VREFCA", "VREFDQ",
                 "LDQS", "LDQS#", "UDQS", "UDQS#", "LDM", "UDM"):
        assert need in sig, f"missing {need}"
    print("power/ground balls:",
          dict(Counter(s for s in sig if s in ("VDD", "VDDQ", "VSS", "VSSQ"))))
    print("NC balls:", sig.count("NC"))
    assert len(balls) == 96, len(balls)
    print("OK -- 96 balls, all DDR3L signals present")