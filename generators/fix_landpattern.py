"""Fix the vendor land patterns that violate the board's own rules.

WHY AT THE FOOTPRINT AND NOT AT THE PLACEMENT: a violation between two pads of
the SAME part cannot be fixed by moving the part. Each one is the vendor drawing
disagreeing with a rule the board needs, so the fix changes the pad, and it is
made in the vendored .kicad_mod so it survives every rebuild -- pcb_api loads
footprints from those files.

TWO DEFECTS, MEASURED ON work/drc_report.json AND THE FOOTPRINT FILES:

1. J401 (USB-C) has two UNNUMBERED 0.60 x 0.60 pads with 0.60 mm drills. The
   drill equals the pad, so there is no annulus at all. DRC reports them twice:
       padstack      "PTH pad hole leaves no copper"
       annular_width "min 0.1000 mm; actual -0.0026 mm"
   They are the connector's mechanical locating pegs: no net, meant to be
   non-plated. Retyping them to np_thru_hole is both the honest description and
   the exemption -- a non-plated hole is not asked for an annulus.

2. U203 (TPS51200) draws four thermal vias as 0.30 mm pads with 0.20 mm drills,
   i.e. a 0.0471 mm annulus against a 0.10 mm rule. Nothing about the regulator
   depends on their size, so the pad goes to 0.40 mm for exactly 0.10 mm.

CHECKED AND DELIBERATELY NOT CHANGED -- J401's pins 1-4 carry 0.80 x 1.50 mm
oval slots in 1.20 x 2.00 mm pads. The naive test min(size) - max(drill) gives
-0.15 mm and looks like a defect, but KiCad compares each axis separately:
x margin (1.20-0.80)/2 = 0.20 mm, y margin (2.00-1.50)/2 = 0.25 mm, both over
the 0.10 mm rule, and DRC names no violation on them. Growing the pad would have
been an unnecessary change to a connector's locating geometry.

A NOTE ON THE PARSER, which cost two runs: KiCad 9 writes pad numbers UNQUOTED
when they are numeric -- `(pad 1 thru_hole oval ...)` -- and writes slots as
`(drill oval 0.8 1.5)`. A matcher written for `(pad "1" ...)` and `(drill 0.8)`
silently finds almost nothing, which reads exactly like "no changes needed".

`--apply` writes the .kicad_mod files; the default is a dry run, because a
vendored file that has been edited once cannot be re-fetched without losing it.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = os.path.join(ROOT, "kicad", "parts")

# (glob, pad number ("" = unnumbered, None = any), old size, new size or None
#  for "retype to NPTH", old drill long-side, why)
JOBS = [
    (os.path.join(PARTS, "TPS51200.pretty", "*.kicad_mod"),
     "", 0.30, 0.40, 0.20,
     "thermal via annulus 0.0471 mm against a 0.10 mm rule"),
    (os.path.join(PARTS, "TYPE-C-31-M-12.pretty", "*.kicad_mod"),
     "", 0.60, None, 0.60,
     "drill equals pad, no annulus: a mechanical locating peg, not plated"),
]


def pad_blocks(text):
    """Yield (start, end, number, body) for every top-level (pad ...) block."""
    out = []
    i = 0
    while True:
        j = text.find("(pad ", i)
        if j < 0:
            return out
        d = 0
        k = j
        while k < len(text):
            if text[k] == "(":
                d += 1
            elif text[k] == ")":
                d -= 1
                if d == 0:
                    break
            k += 1
        m = re.match(r'\(pad\s+(?:"([^"]*)"|([^\s()]+))', text[j:j + 100])
        num = (m.group(1) if m.group(1) is not None else m.group(2)) if m else None
        if num is not None:
            out.append((j, k + 1, num, text[j:k + 1]))
        i = k + 1


def size_of(body):
    m = re.search(r"\(size ([-\d.]+) ([-\d.]+)\)", body)
    return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)


def drill_of(body):
    # Slots are `(drill oval 0.8 1.5)`; round holes are `(drill 0.6)`.
    m = re.search(r"\(drill (?:oval )?([-\d.]+)(?: ([-\d.]+))?\)", body)
    if not m:
        return (0.0, 0.0)
    return (float(m.group(1)), float(m.group(2) or m.group(1)))


def main():
    apply = "--apply" in sys.argv
    total = 0
    for path_glob, num, oldw, neww, olddr, why in JOBS:
        for path in glob.glob(path_glob):
            text = open(path, encoding="utf-8").read()
            changed = 0
            # Reverse order so the slice offsets stay valid while editing.
            for start, end, number, body in reversed(pad_blocks(text)):
                if number != num:
                    continue
                w, h = size_of(body)
                dw, dh = drill_of(body)
                # Match on MEASURED GEOMETRY, not on the pad number alone:
                # J401 has eighteen pads and only two of them are the pegs.
                if abs(w - oldw) > 1e-3 or abs(max(dw, dh) - olddr) > 1e-3:
                    continue
                if neww is None:
                    # ALREADY AN NPTH: leave it. Without this check the matcher
                    # still sees size 0.60 / drill 0.60 on the second run and
                    # reports "2 pad(s) pending" forever, which reads as "the
                    # fix did not stick" when it did.
                    if "np_thru_hole" in body:
                        continue
                    new = body.replace("thru_hole", "np_thru_hole", 1)
                else:
                    # A CIRCULAR PAD IS ROUND: its two size numbers must stay
                    # equal. The first version replaced only the first number,
                    # writing (size 0.4 0.3) on the TPS51200 thermal vias and
                    # turning four round vias into ovals -- a 0.05 mm sliver of
                    # copper on the narrow axis, which is the defect it was
                    # meant to remove.
                    both = abs(w - h) < 1e-6
                    new = re.sub(
                        r"\(size ([-\d.]+) ([-\d.]+)\)",
                        ("(size %g %g)" % (neww, neww)) if both
                        else ("(size %g %g)" % (neww, h)),
                        body, count=1)
                if new == body:
                    continue
                changed += 1
                if apply:
                    text = text[:start] + new + text[end:]
            if changed:
                total += changed
                print("%-5s %-44s %d pad(s)  [%s]"
                      % ("wrote" if apply else "would", os.path.basename(path),
                         changed, why))
                if apply:
                    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("%d pad change(s) %s"
          % (total, "written" if apply else "pending -- rerun with --apply"))
    return 0 if total or apply else 1


if __name__ == "__main__":
    sys.exit(main())