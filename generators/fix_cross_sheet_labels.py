"""Normalise cross-sheet nets to GLOBAL labels -- project-wide, run last.

THE DEFECT THIS FIXES

`generators/test_hier.py` proved that a global label merges a net across child
sheets. It did NOT prove what a LOCAL label does, and the answer (measured in
`test_local_across_sheets.py`) is that a local label is per-sheet:

    global  'SHARED'      -> [('R1','1'), ('R2','1')]      one net, merged
    local   '/A/SHARED'   -> [('R1','1')]                  two nets, split
    local   '/B/SHARED'   -> [('R2','1')]

Every SoC signal is drawn with `S.label()` -- a local label -- because a dense
BGA sheet is labelled, not wired. So `PMIC_SCL` on sheet 01 and `PMIC_SCL` on
sheet 03 were two different nets that merely shared a spelling. Worse, some
nets were global on one sheet and local on another (`BT_UART_TX`: global on 06,
local on 01), which also fails to merge.

WHY IT WAS INVISIBLE

Each sheet was verified by exporting a netlist from THAT SHEET ALONE, where it
is its own root and every local label merges with itself. The split only appears
when the whole project is assembled under one root -- exactly the check nobody
had run yet.

WHAT THIS DOES

Scans every generated sheet, counts which label names appear on more than one
sheet, and rewrites those `(label ...)` blocks into `(global_label ...)` in every
sheet that uses them. Ground and rail names are skipped: they already join
through power symbols (and through global labels the rail table emits), so
converting them would only duplicate what is already global.

Idempotent: a second run finds no local label used on more than one sheet.
Run from the project root:  python -X utf8 generators/fix_cross_sheet_labels.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCH_DIR = os.path.join(ROOT, "kicad", "small-board")

sys.path.insert(0, HERE)
import nets  # noqa: E402


def blocks(text, keyword):
    """Yield (start, end) of every balanced `(keyword ...)` block.

    Line-based regexes cannot do this: the block nests `(effects (font ...))`
    and `(property ...)` inside itself, so a non-greedy match ends early and a
    greedy one eats the next element.
    """
    pat = keyword
    i = 0
    while True:
        i = text.find(pat, i)
        if i < 0:
            return
        # `(label` must not match `(global_label`
        if i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_"):
            i += 1
            continue
        depth = 0
        j = i
        in_str = False
        while j < len(text):
            c = text[j]
            if in_str:
                if c == "\\":
                    j += 2
                    continue
                if c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    yield i, j + 1
                    break
            j += 1
        i = j + 1


LABEL_RE = re.compile(r'\(label "([^"]+)"')


def local_names(text):
    return {m.group(1) for m in LABEL_RE.finditer(text)}


GLABEL_RE = re.compile(r'\(global_label "([^"]+)"')


def global_names(text):
    return {m.group(1) for m in GLABEL_RE.finditer(text)}


def keep_local(name):
    """Names that must NOT be forced global.

    Ground and rails already connect through power symbols -- `GND` on sheet 02
    is the `power:GND` net, and a global label with the same spelling would be a
    redundant second owner. `net_kind` already draws those as power symbols or
    global labels in the first place, so a local label with such a name is a
    stray, not a cross-sheet link.
    """
    # Grounds only. A rail must NOT be excluded: `MIPI_CSI_0V9` legitimately gets
    # a global label from the decoupling bank while another call site spells the
    # same net locally, and leaving the stray local in place is exactly what ERC
    # reports as `same_local_global_label`. Upgrading it is correct because it is
    # the same net -- there is no second net it could be confusing.
    return nets.net_kind(name) == "gnd"


def rewrite(text, names):
    """Turn `(label "X" ...)` into `(global_label "X" ...)` for X in names."""
    out = []
    last = 0
    for a, b in blocks(text, "(label"):
        m = LABEL_RE.match(text[a:b])
        if not m or m.group(1) not in names:
            continue
        body = text[a:b]
        # shape/justify must survive: a global label is drawn as a flag, so it
        # needs a shape. `input` matches what the rail table already emits.
        body = body.replace("(label ", "(global_label ", 1)
        body = body.replace("\n\t\t(at ", "\n\t\t(shape input)\n\t\t(at ", 1)
        out.append(text[last:a])
        out.append(body)
        last = b
    out.append(text[last:])
    return "".join(out)


def main():
    files = sorted(glob.glob(os.path.join(SCH_DIR, "*.kicad_sch")))
    files = [f for f in files if not os.path.basename(f).startswith("small-board")]
    texts = {}
    use = {}
    for f in files:
        with open(f, encoding="utf-8") as fh:
            texts[f] = fh.read()
        for n in local_names(texts[f]):
            use.setdefault(n, set()).add(f)

    # A name needs upgrading if it lives on more than one sheet in ANY form.
    # The first version only looked at names that were LOCAL on >1 sheet, which
    # missed the mixed case: `BT_UART_TX` was a global label on sheet 06 and a
    # local one on sheet 01, so the assembled netlist showed 1 node on U601 and
    # nothing on the SoC. Mixed is the worse case because one side looks right.
    everywhere = {}
    for f in files:
        for n in local_names(texts[f]) | global_names(texts[f]):
            everywhere.setdefault(n, set()).add(f)
    # A name is upgraded wherever it is LOCAL, on EVERY sheet that has it as a
    # global already -- otherwise a second pass finds the leftover local twin and
    # ERC reports `same_local_global_label`. The earlier version keyed on
    # `n in use` (names with a local label somewhere), then rewrote only sheets
    # whose own text had a local label, which is correct; what was missing is that
    # `everywhere` must also count a name that is global on one sheet and local on
    # a sheet regenerated AFTER the fix ran. Running the fixer again after every
    # regeneration is the contract, and this comment is why.
    # A name must be upgraded if it needs to cross a sheet boundary, OR if this
    # very sheet already spells it globally somewhere -- the second case is a net
    # that `Part.global_nets` promotes while an older call site still draws a
    # plain label, and it produces `same_local_global_label` on a single page.
    mixed = set()
    for f in files:
        mixed |= (local_names(texts[f]) & global_names(texts[f]))
    cross = {n for n, fs in everywhere.items()
             if len(fs) > 1 and not keep_local(n)
             and n in use} | {n for n in mixed if not keep_local(n)}
    if not cross:
        print("no cross-sheet local labels: nothing to do")
        return 0

    print(f"{len(cross)} names used as a local label on more than one sheet:")
    for n in sorted(cross):
        print("   ", n, "->", ",".join(sorted(os.path.basename(f)[:2]
                                              for f in use[n])))

    changed = 0
    for f in files:
        t = texts[f]
        mine = cross & local_names(t)
        if not mine:
            continue
        new = rewrite(t, mine)
        if new != t:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(new)
            changed += 1
            print(f"  rewrote {os.path.basename(f)}: {len(mine)} label(s)")
    print(f"sheets rewritten: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
