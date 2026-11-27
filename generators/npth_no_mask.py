"""Remove the mask aperture from every NPTH pad, at TEXT level, and verify it.

WHY TEXT LEVEL. The pcbnew route (`pad.SetLayerSet(...)` with B_Mask/F_Mask
removed) reported success on three pads and printed `saved`, yet the identical
`solder_mask_bridge` survived the next DRC -- and the saved file still spelled
`(layers "*.Cu" "*.Mask")` on the NPTH pads. So the API call was silently
ineffective for pads whose layer set is expressed as the `*.Cu`/`*.Mask`
wildcards. Editing the s-expression directly and then COUNTING the remaining
`"*.Mask"` inside `np_thru_hole` pads is the only version of this fix that can
be checked.

THE DEFECT BEING FIXED:

    [solder_mask_bridge]: Rear solder mask aperture bridges items with different nets
    @(39.8450, 2.9800): NPTH pad of U1102
    @(40.2700, 2.3800): Pad 9 [GND] of U404 on B.Cu

An NPTH hole has no copper and no net, so it needs no solder-mask opening; the
aperture is pure manufacturing noise. The PDM microphone's acoustic port keeps
its hole, it just stops asking the mask artwork to open over it. That is a real
change to the artwork, which is why it is a separate, verified step rather than
a nudge of a placement the BOM argues for.

    python -X utf8 generators/npth_no_mask.py <board> [--dry]
"""

import re
import sys

import pcbnew

MM = 1000000.0
PAD_BLOCK = re.compile(r"\(pad \"[^\"]*\" np_thru_hole[^\n]*\n(?:.*?\n)*?\t\t\)\n", re.M)


def fix(text):
    """Drop `"*.Mask"` from every np_thru_hole pad block; return (text, count)."""
    out = []
    pos = 0
    n = 0
    for m in PAD_BLOCK.finditer(text):
        block = m.group(0)
        if '"*.Mask"' not in block:
            continue
        out.append(text[pos:m.start()])
        out.append(block.replace(' "*.Mask"', "").replace('"*.Cu" "*.Mask"', '"*.Cu"'))
        pos = m.end()
        n += 1
    out.append(text[pos:])
    return "".join(out), n


def count_npth_mask(text):
    bad = 0
    for m in PAD_BLOCK.finditer(text):
        if '"*.Mask"' in m.group(0):
            bad += 1
    return bad


def main(argv):
    dry = "--dry" in argv
    argv = [a for a in argv if a != "--dry"]
    if not argv:
        print(__doc__)
        return 2
    path = argv[0]
    text = open(path, encoding="utf-8").read()
    before = count_npth_mask(text)
    new, n = fix(text)
    assert new.count("(") == text.count("("), "paren count changed -- refusing"
    print("npth pads with a mask aperture: %d, rewritten: %d" % (before, n))
    if dry:
        return 0
    open(path, "w", encoding="utf-8").write(new)
    check = open(path, encoding="utf-8").read()
    left = count_npth_mask(check)
    print("after write: %d npth pad(s) still carry a mask aperture" % left)
    # a load proves the file is still a valid board
    b = pcbnew.LoadBoard(path)
    print("board loads: %d footprints, %d pads"
          % (len(list(b.GetFootprints())), sum(len(list(f.Pads())) for f in b.GetFootprints())))
    return 0 if left < before or n == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))