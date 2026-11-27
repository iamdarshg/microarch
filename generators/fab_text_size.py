"""Size the F.Fab value text on small passives so the assembly drawing is legible.

THE DEFECT, measured rather than guessed. Every library passive carries its Value
field on F.Fab at **1.000 mm** height. A 0402's fab body is 1.0 x 0.5 mm, so the
string cannot fit: on the rendered top assembly drawing each 0402 shows a white
body box with two characters in the middle ("10", "41", "22") instead of "10uF",
"40.2R 1pct", "22R". The assembly drawing is a shipped deliverable and the document
a hand assembler works from, so this is a real defect, not a cosmetic quibble.

Two wrong turns worth recording, because both looked plausible:
  * I first read those marks as clipped *designators*. They are not: extracting the
    SVG showed the designators are all present (167 text elements, 120 well-formed
    R/C refs on the top side) and the `Reference` field on a 0402 is already
    0.26 mm - small enough to fit.
  * I then measured "the fab body" over every fab graphic item and got 2.1 x 1.35 mm
    for a 0402, because the Value string is itself a fab item. Text and fields must
    be excluded from the body measurement or the fit silently decides nothing needs
    changing (0 texts resized, twice).

THE RULE, per part, using the character advance measured from the plotted SVG
(R225: textLength 1.071 for 4 chars at font-size 0.347 => 0.772 em per character):

    width  ~= ADVANCE * len(value) * size      must be <= 90 % of the body's long side
    height  =  size                             must be <= 80 % of the body's short side

Keep the library size when it already fits, so large parts are untouched.

    python -X utf8 generators/fab_text_size.py [--dry]
"""
import sys

import pcbnew

MM = 1000000.0
BOARD = r"kicad/small-board/small-board.kicad_pcb"
FAB_LAYERS = (pcbnew.F_Fab, pcbnew.B_Fab)
SIZE_MAX = 0.500
SIZE_MIN = 0.150
WIDTH_FILL = 0.90
HEIGHT_FILL = 0.80
# 0.772 em per character, measured from the SVG rather than assumed: the 0.60
# first guess under-estimated width by 30 % and would have chosen a size that
# still overflowed.
ADVANCE = 0.772


def fab_body_extent(fp):
    """Drawn fab-outline extent in mm. Text and fields are NOT body."""
    xs, ys = [], []
    for it in fp.GraphicalItems():
        if it.GetLayer() not in FAB_LAYERS:
            continue
        # Footprint text is PCB_TEXT_T in KiCad 9 (there is no PCB_FP_TEXT_T any
        # more), and the Reference/Value fields are PCB_FIELD_T. Both must be
        # skipped: a field's bounding box is several mm wide at 1 mm height.
        if it.Type() in (pcbnew.PCB_TEXT_T, pcbnew.PCB_FIELD_T):
            continue
        try:
            bb = it.GetBoundingBox()
        except AttributeError:
            continue
        if bb.GetWidth() <= 0 or bb.GetHeight() <= 0:
            continue
        xs += [bb.GetLeft() / MM, bb.GetRight() / MM]
        ys += [bb.GetTop() / MM, bb.GetBottom() / MM]
    if not xs:
        return None
    return (max(xs) - min(xs), max(ys) - min(ys))


def fit_size(long_mm, short_mm, nchars):
    by_width = (WIDTH_FILL * long_mm) / (ADVANCE * max(nchars, 1))
    by_height = HEIGHT_FILL * short_mm
    return max(SIZE_MIN, min(SIZE_MAX, by_width, by_height))


def main(argv):
    dry = "--dry" in argv
    b = pcbnew.LoadBoard(BOARD)
    measured = resized = 0
    histogram = {}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if not ref or ref[0] not in "RCL":
            continue
        ext = fab_body_extent(fp)
        if ext is None:
            continue
        measured += 1
        want = fit_size(ext[0], ext[1], len(fp.GetValue()))
        for fld in fp.GetFields():
            if fld.GetLayer() not in FAB_LAYERS:
                continue
            if not fld.GetText():
                continue
            cur = fld.GetTextSize().x / MM
            if cur <= want + 1e-6:
                continue
            fld.SetTextSize(pcbnew.VECTOR2I(int(round(want * MM)), int(round(want * MM))))
            fld.SetTextThickness(int(round(min(0.15 * want, 0.04) * MM)))
            resized += 1
            key = round(want, 3)
            histogram[key] = histogram.get(key, 0) + 1
    print("passives with a measurable fab body: %d" % measured)
    print("fab value texts resized: %d" % resized)
    for k in sorted(histogram):
        print("   -> %.3f mm  x%d" % (k, histogram[k]))
    if dry or not resized:
        return 0
    b.Save(BOARD)

    check = pcbnew.LoadBoard(BOARD)
    for ref in ("C101", "R225", "U601"):
        fp = check.FindFootprintByReference(ref)
        if fp is None:
            continue
        ext = fab_body_extent(fp)
        for fld in fp.GetFields():
            if fld.GetLayer() in FAB_LAYERS and fld.GetText():
                print("verify %-5s value %-12r %.3f mm (body %.2f x %.2f)"
                      % (ref, fld.GetText(), fld.GetTextSize().x / MM, ext[0], ext[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))