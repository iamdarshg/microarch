"""Make #PWR and #FLG references unique across the whole project.

THE DEFECT THIS FIXES

Every sheet generator builds its own `K.Sch(...)`, and `Sch._next_pwr()` counts
from zero inside that object. So all thirteen sheets emit `#PWR001`, `#PWR002`,
... independently, and the assembled project has eleven symbols called `#PWR001`.
`kicad-cli sch export netlist` says so exactly once, in one line that is easy to
scroll past:

    Warning: schematic has annotation errors, please use the schematic editor to fix them

Measured before the fix, counting `(property "Reference" "#PWR\\d+")` per sheet:
01_soc 38, 02_ddr 20, 03_pmic 38, 04_power 60, 05_emmc 18, 06_wifi 24,
07_halow 18, 08_usb 7, 09_display 12, 10_camera 11, 11_audio 11, 12_gpio 2,
13_soc_gnd 6 -- 265 symbols sharing 60 distinct names.

WHY A POST-PASS RATHER THAN A FIX IN THE EMITTER

The generators run one at a time and never see each other, so no single one can
know which numbers are already taken. A shared counter would mean writing state
between generator runs, which is exactly the kind of hidden coupling that made
the C331 duplicate-reference defect possible (two components, one ref, spotted
only because the netlist disagreed with the sheet text). Renumbering the emitted
files has the opposite property: it is idempotent, it is verifiable from the
files alone, and re-running it on already-unique files changes nothing
(`generators/test_power_refs.py` asserts both directions).

WHAT IT DOES

Walks the sheets in name order (01 ... 13, then the root), finds every distinct
`#<PREFIX><digits>` token in order of first appearance, and assigns a fresh
project-wide number. Both places a reference is spelled -- the `(property
"Reference" "#PWR001")` block and the short `(reference "#PWR001")` line that
KiCad repeats per symbol -- carry the same token, so one textual substitution per
token covers both.

#PWR and #FLG are numbered in separate sequences, which is what KiCad does; the
`\\b` in the pattern matters: without it, substituting `#PWR001` would also eat
the first four characters of `#PWR0011`.

Run from the project root, LAST (after every sheet generator, and after
`fix_cross_sheet_labels.py` because that one rewrites label blocks but never
touches references):

    python -X utf8 generators/renumber_power_refs.py            # report only
    python -X utf8 generators/renumber_power_refs.py --apply
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS = os.path.join(ROOT, "kicad", "small-board")

PREFIXES = ("#PWR", "#FLG")


def sheet_order(path):
    """01..13 first, then anything else (the root sheet) last."""
    base = os.path.basename(path)
    m = re.match(r"^(\d+)_", base)
    return (0, int(m.group(1)), base) if m else (1, 0, base)


def renumber(text, counters):
    """Rewrite every prefix token in one file, returning (text, changed_count)."""
    changed = 0
    for prefix in PREFIXES:
        pat = re.compile(re.escape(prefix) + r"(\d+)\b")
        seen = {}
        # First pass: collect distinct old numbers in document order.
        for m in pat.finditer(text):
            old = m.group(0)
            if old not in seen:
                counters[prefix] = counters.get(prefix, 0) + 1
                seen[old] = "%s%03d" % (prefix, counters[prefix])
        if not seen:
            continue
        # Second pass: rewrite. Longest old token first, so that if a sheet ever
        # contains #PWR001 and #PWR0001 the longer one is replaced before the
        # shorter one could match inside it.
        for old in sorted(seen, key=len, reverse=True):
            new = seen[old]
            if new == old:
                continue
            sub = re.compile(re.escape(old) + r"(?!\d)")
            text, n = sub.subn(new, text)
            changed += n
    return text, changed


def main(argv):
    apply = "--apply" in argv
    counters = {}
    total = 0
    files = sorted(glob.glob(os.path.join(SHEETS, "*.kicad_sch")), key=sheet_order)
    for path in files:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        out, n = renumber(text, counters)
        total += n
        if n:
            print("%-24s %4d reference token(s) renumbered" % (os.path.basename(path), n))
            if apply:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(out)
    print("")
    print("distinct #PWR names: %d   distinct #FLG names: %d"
          % (counters.get("#PWR", 0), counters.get("#FLG", 0)))
    if not apply:
        print("dry run -- pass --apply to write")
        return 0
    # Verify from the files we just wrote, not from the counters.
    seen = {}
    dups = 0
    for path in files:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for m in re.finditer(r'\(property "Reference" "(#[A-Z]+)(\d+)"', text):
            tok = m.group(0)
            seen[tok] = seen.get(tok, 0) + 1
    for tok, n in seen.items():
        if n > 1:
            dups += 1
            print("STILL DUPLICATE: %s x%d" % (tok, n))
    print("rewrote %d token(s); duplicate power references remaining: %d" % (total, dups))
    return 1 if dups else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))