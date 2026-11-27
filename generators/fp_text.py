"""What text does a footprint actually carry, on which layer, at what size?

Written to settle one question: the rendered assembly drawing shows two-character
labels on the passives, and a 2400 dpi crop cannot tell whether those are
truncated designators or the value strings. The SVG's own <text> elements already
prove the designators are intact (167 elements, 120 well-formed R/C references),
so the two-character marks must be something else - this prints what.

    python -X utf8 generators/fp_text.py [ref ...]
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad/small-board/small-board.kicad_pcb"


def main(argv):
    refs = [a for a in argv if a and not a.startswith("-")] or ["C140", "R225", "U601"]
    b = pcbnew.LoadBoard(BOARD)
    for ref in refs:
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            print("%s: not found" % ref)
            continue
        print("== %s at (%.3f, %.3f) on %s, value %r"
              % (ref, fp.GetPosition().x / MM, fp.GetPosition().y / MM,
                 b.GetLayerName(fp.GetLayer()), fp.GetValue()))
        items = []
        for it in fp.GraphicalItems():
            # KiCad 9 renamed the footprint text type: there is no PCB_FP_TEXT_T
            # and no PCB_FP_TEXTBOX_T in this pcbnew build, only PCB_TEXT_T.
            if it.Type() == pcbnew.PCB_TEXT_T:
                items.append(it)
        for it in items:
            t = it.GetText()
            print("   %-12r layer %-10s size %.3f  thickness %.3f  visible %-5s at (%.3f, %.3f)"
                  % (t, b.GetLayerName(it.GetLayer()),
                     it.GetTextSize().x / MM, it.GetTextThickness() / MM,
                     it.IsVisible(),
                     (it.GetPosition().x - fp.GetPosition().x) / MM,
                     (it.GetPosition().y - fp.GetPosition().y) / MM))
        # the fields are separate objects in KiCad 9
        for fld in (fp.Reference(), fp.Value()):
            if fld is None:
                continue
            print("   FIELD %-9r layer %-10s size %.3f visible %s"
                  % (fld.GetText(), b.GetLayerName(fld.GetLayer()),
                     fld.GetTextSize().x / MM, fld.IsVisible()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))