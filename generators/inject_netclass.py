"""Inject a Default net_class block into a .kicad_pcb so copperline can see the
board's real clearance.

WHY THIS IS NEEDED, measured from copperline's source. `src/kicad.cpp`
`parse_net_classes()` takes the board-wide clearance from a `(net_class "Default"
... (clearance X))` block, and there is NO config key that overrides it --
`RuleResolver::from_config` `src/rules.cpp` L616-735 reads `width_classes`,
`ampacity`, `impedance`, `voltage_table`, `class_pairs`, `pair_rules` and
`via_classes`, but the fallback default comes from `board.defaults.clearance_nm`,
which only the net_class block sets (`Rules::set_default` is only called with
`board.defaults.clearance_nm` at L606/621).

KiCad 9 moved net classes OUT of the board file and INTO the project file, so a
modern `.kicad_pcb` has zero `(net_class)` blocks -- measured: 0 in
`kicad/small-board/small-board.kicad_pcb` while `small-board.kicad_pro` carries
`"clearance": 0.09`. Copperline therefore falls back to its compiled-in
`mm_to_nm(0.15)` (`include/router/rules.h` L418) and reports violations that do
not exist on the board: the audio region finished a complete route
(199/199 terminals, 10/10 tasks) yet exited 5 with four
`clearance ... below 0.150000mm` entries, including one between two GFENCE pads
that this design spaces at 0.09.

Injecting the block is a translation of the project file into the form the parser
reads. It changes no geometry and no rule: 0.09 mm is what `generators/rules.py`
writes into the project file for the Default class.

Placement matters: the block must be a top-level child of `(kicad_pcb ...)`. It is
inserted immediately after the `(setup ...)` block, which is where KiCad has
historically written it.

Usage:
    python -X utf8 generators/inject_netclass.py <board.kicad_pcb> [--clearance 0.09]
    python -X utf8 generators/inject_netclass.py work/regions/*.kicad_pcb
"""
import os
import re
import sys

CLEARANCE = "0.09"
TRACE = "0.09"
VIA_DIA = "0.45"
VIA_DRILL = "0.20"


def inject(text, clearance=CLEARANCE):
    if re.search(r'\(net_class\s+"Default"', text):
        return text, False        # already present, idempotent

    block = (
        '\t(net_class "Default" "Default net class"\n'
        '\t\t(clearance %s)\n'
        '\t\t(trace_width %s)\n'
        '\t\t(via_dia %s)\n'
        '\t\t(via_drill %s)\n'
        '\t\t(uvia_dia 0.3)\n'
        '\t\t(uvia_drill 0.1)\n'
        '\t\t(add_net "GND")\n'
        '\t)\n' % (clearance, TRACE, VIA_DIA, VIA_DRILL)
    )

    # Insert after the (setup ...) block if there is one, else after (layers ...).
    for anchor in ("setup", "layers"):
        m = re.search(r'\n(\t*)\(%s\b' % anchor, text)
        if not m:
            continue
        start = m.start() + 1
        depth = 0
        i = text.index("(", m.start())
        in_str = False
        while i < len(text):
            ch = text[i]
            if in_str:
                if ch == "\\":
                    i += 1
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
            i += 1
        else:
            raise SystemExit("unbalanced block for anchor %r" % anchor)
        return text[:end] + "\n" + block.rstrip("\n") + text[end:], True

    raise SystemExit("no (setup or (layers block found; cannot place net_class")


def main(argv):
    if not argv:
        print("usage: inject_netclass.py <board.kicad_pcb> ...")
        return 2
    clearance = CLEARANCE
    if "--clearance" in argv:
        i = argv.index("--clearance")
        clearance = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    for p in argv:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        out, changed = inject(text, clearance)
        if changed:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(out)
            print("%-34s injected Default clearance %s" % (os.path.basename(p), clearance))
        else:
            print("%-34s already has a Default net class" % os.path.basename(p))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))