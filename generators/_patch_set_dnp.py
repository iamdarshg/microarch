"""Add Sch.set_dnp(ref): mark an already-placed part do-not-populate.

Why a post-hoc marker instead of a constructor argument: `comp()` already accepts
`dnp=`, but `Res()` -- which is how every passive is placed -- does not forward it,
and threading it through Res.divider/series_res and all their call sites would
touch five files to change one part. A method that flips the flag on the emitted
element keeps the change local and is verifiable from the .kicad_sch itself.

The element text is the unit of replacement, not a global regex: `(dnp no)`
appears once per component, so the replacement is anchored on the part's own
`(reference "...")` inside its own chunk.
"""
import re
import sys

PATH = "generators/kicad_sch.py"
src = open(PATH, encoding="utf-8").read()

ANCHOR = "    # -- power shortcuts ---------------------------------------------------"

NEW = '''    def set_dnp(self, ref):
        """Mark a placed part do-not-populate, by reference.

        `comp()` takes dnp=, but the passive helpers (Res, divider,
        series_res) do not forward it, so the only way to flag one part without
        changing every call site is to edit the element that is already in
        self.parts. Exactly one chunk may match: two chunks with the same
        reference means the sheet has a duplicate ref designator, which is a
        defect in its own right, so that case raises instead of picking one.
        """
        hits = [i for i, chunk in enumerate(self.parts)
                if '"%s"' % ref in chunk and "(dnp no)" in chunk]
        if len(hits) != 1:
            raise AssertionError(
                "set_dnp(%r): %d element(s) carry that reference and a "
                "(dnp no) flag; expected exactly 1" % (ref, len(hits)))
        i = hits[0]
        self.parts[i] = self.parts[i].replace("(dnp no)", "(dnp yes)", 1)

'''

if src.count(ANCHOR) != 1:
    raise SystemExit("anchor not found exactly once (%d)" % src.count(ANCHOR))
src = src.replace(ANCHOR, NEW + ANCHOR)
open(PATH, "w", encoding="utf-8", newline="\n").write(src)
print("patched", PATH)