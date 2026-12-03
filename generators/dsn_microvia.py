"""Add a laser-microvia class to a Specctra DSN so the router may use it.

WHY

The first routing run never left freerouting's *fanout* stage: 11 passes,
420-460 of ~640 SMD pins fanned out, ~220 permanently unrouted, then the JVM
died at 90 minutes. Cause: KiCad's `ExportSpecctraDSN` writes only through-vias,

    (via "Via[0-7]_200:100_um" "Via[0-7]_450:200_um" "Via[0-7]_250:120_um")

and `Via[0-7]_200:100_um` is a 0.20 mm barrel that must pass through all eight
layers. A 0.5 mm-pitch BGA leaves a 0.26 mm gap between 0.24 mm pads, and a via
needs diameter + 2 x clearance = 0.20 + 2 x 0.08 = 0.36 mm. **No through-via can
escape that ring**, so the router was asked for something the geometry forbids
and it stalled rather than failing.

The board is already an 8-layer HDI stack whose outer prepreg is 0.10 mm, so the
correct fabrication answer is a laser microvia from F.Cu to In1.Cu. Declaring it
here is a *statement about the stackup the board already has*, not a relaxation:
`generators/rules.py` already carries `0.10/0.20` for the `Fine` class, and
`docs/stackup-and-impedance.md` already specifies the 0.10 mm laser microvia.

WHAT THIS DOES

Appends a `Via[0-1]_200:100_um` padstack whose shape exists only on F.Cu and
In1.Cu, and lists it FIRST in the structure's `(via ...)` clause so the router
prefers the small via and falls back to the through-via only where it must.

Idempotent: running it twice does not add the padstack twice.
"""
import io
import os
import re
import sys

VIA_NAME = "Via[0-1]_200:100_um"
PAD = """
    (padstack "%s"
      (shape (circle F.Cu 200))
      (shape (circle In1.Cu 200))
      (attach off)
    )""" % VIA_NAME

# Only the two layers a laser microvia can reach.
COMPONENTS = ("F.Cu", "In1.Cu")


def main(argv):
    path = argv[0] if argv else os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "work", "board.dsn")
    s = io.open(path, encoding="utf-8", errors="replace").read()

    if ('(padstack "%s"' % VIA_NAME) in s:
        print("microvia padstack already present")
        added = False
    else:
        # Anchor on whatever through-via padstack the DSN actually declares.
        # This used to hard-code "Via[0-7]_200:100_um", which stopped existing
        # the moment rules.py stopped declaring an unbuiIdable 16:1 through
        # via -- the script then raised `ValueError: substring not found` on a
        # DSN that was correct. Read the set instead of naming one member.
        cands = re.findall(r'\(padstack "(Via\[[^"]+)"', s)
        if not cands:
            raise SystemExit("no through-via padstack found in the DSN; the "
                             "board declares no via class at all")
        anchor = '(padstack "%s"' % cands[0]
        i = s.index(anchor)
        s = s[:i] + PAD.strip() + "\n    " + s[i:]
        print("added padstack %s (anchored on %s)" % (VIA_NAME, cands[0]))
        added = True

    m = re.search(r'\(via((?:\s+"[^"]+")+)\s*\)', s)
    if not m:
        raise SystemExit("no (via ...) clause found in the DSN structure")
    names = re.findall(r'"([^"]+)"', m.group(1))
    if VIA_NAME not in names:
        names.insert(0, VIA_NAME)
        repl = '(via ' + " ".join('"%s"' % n for n in names) + ')'
        s = s[:m.start()] + repl + s[m.end():]
        print("via list now: %s" % " ".join(names))

    io.open(path, "w", encoding="utf-8", newline="\n").write(s)
    print("wrote %s  %.0f KB" % (os.path.basename(path),
                                 os.path.getsize(path) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))