"""Extract minimal syntax samples of each schematic element from KiCad demos.

Prints the first N lines starting at the first occurrence of each token, so the
emitter can be written against real KiCad 9 output instead of guesswork.
"""
import glob
import re
import sys

DEMOS = r"C:\Program Files\KiCad\9.0\share\kicad\demos"
FILES = glob.glob(DEMOS + r"\**\*.kicad_sch", recursive=True)

TOKENS = [
    r"^\t\(junction",
    r"^\t\(no_connect",
    r"^\t\(bus_entry",
    r"^\t\(bus\b",
    r"^\t\(wire",
    r"^\t\(label ",
    r"^\t\(global_label ",
    r"^\t\(hierarchical_label ",
    r"^\t\(text ",
    r"^\t\(sheet\b",
    r"^\t\(symbol_instance",
    r"^\t\(path ",
    r"^\t\(sheet_instances",
    r"^\t\(symbol_instances",
    r"^\t\t\(pin \w",
]


def sample(path, pat, n=24):
    lines = open(path, encoding="utf-8").read().split("\n")
    for i, ln in enumerate(lines):
        if re.match(pat, ln):
            return "\n".join(lines[i:i + n])
    return None


def main():
    seen = set()
    for pat in TOKENS:
        for f in FILES:
            s = sample(f, pat)
            if s:
                print("=" * 70)
                print(f"### {pat}   ({f.split(chr(92))[-1]})")
                print(s)
                print()
                break
    # also: a full lib_symbols block for a simple 2-pin device
    for f in FILES:
        txt = open(f, encoding="utf-8").read()
        m = re.search(r'\t\t\(symbol "Device:C"\n.*?\n\t\t\)\n', txt, re.S)
        if m:
            print("=" * 70)
            print("### lib_symbols Device:C definition")
            print(m.group(0)[:3000])
            break


if __name__ == "__main__":
    main()
