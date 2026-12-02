"""Prove a board edit changed only what was intended: compare copper and pads.

Why this exists: two automated passes (a pad-net fix and a silkscreen removal)
were both supposed to leave copper untouched. Reading the DRC count is not proof
-- it cannot tell "removed a silk line" from "deleted a signal pad". This tool
compares the s-expression directly.

Stripping, not regex-over-lines: a footprint body is multi-line and nested, so
`fp_line` blocks are removed by balanced-paren scanning. A first version used a
single-line regex and reported "0 footprints, 0 segments" -- a pass on an empty
population. That failure mode is now fatal (exit 2), because a checker that
finds nothing has not checked anything.

Kept in the comparison: pad size/shape/net/position, footprint position, angle,
side, layer, and every track/via/outline record.

Usage: python copper_diff.py <a.kicad_pcb> <b.kicad_pcb>
Exit 0 = same outside silkscreen; 1 = a real difference (printed); 2 = the scan
found nothing, so the comparison is meaningless.
"""
import re
import sys

SILK_KW = ("fp_line", "fp_arc", "fp_circle", "fp_rect", "fp_poly", "fp_text")


def strip_blocks(body, keywords):
    """Remove balanced `(keyword ...)` blocks for any keyword in the set."""
    out, i = [], 0
    while i < len(body):
        hit = None
        for kw in keywords:
            marker = "(" + kw + " "
            if body.startswith(marker, i) or body.startswith("(" + kw + "\n", i):
                hit = kw
                break
        if hit is None:
            out.append(body[i])
            i += 1
            continue
        depth, j = 0, i
        while j < len(body):
            c = body[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        i = j + 1                      # skip the whole block, including its paren
        while i < len(body) and body[i] in " \t\r\n":
            i += 1
    return "".join(out)


def footprints(text):
    fps, i = {}, 0
    while True:
        i = text.find('(footprint "', i)
        if i < 0:
            return fps
        depth, j = 0, i
        while j < len(text):
            c = text[j]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        body = text[i:j + 1]
        ref = re.search(r'\(property "Reference" "([^"]*)"', body)
        key = ref.group(1) if ref else "?"
        # drop silkscreen graphics and the reference/value text; keep pads, pose, side
        body = strip_blocks(body, SILK_KW)
        body = re.sub(r"\(hide yes\)", "", body)
        fps[key] = re.sub(r"\s+", " ", body).strip()
        i = j + 1


def main(argv):
    text_a, text_b = (open(p, encoding="utf-8").read() for p in argv[1:3])
    fa, fb = footprints(text_a), footprints(text_b)
    bad = 0
    if not fa or not fb:
        print("ERROR: parsed %d and %d footprints -- the scan is wrong, not the boards"
              % (len(fa), len(fb)))
        return 2
    if set(fa) != set(fb):
        bad += 1
        print("DIFF footprint set: -%s +%s"
              % (sorted(set(fa) - set(fb))[:8], sorted(set(fb) - set(fa))[:8]))
    changed = sorted(r for r in fa if r in fb and fa[r] != fb[r])
    if changed:
        bad += 1
        print("DIFF %d footprint(s) differ outside silkscreen: %s"
              % (len(changed), changed[:10]))
    for key, pat in (("segments", r"\(segment[^\n]*"),
                     ("vias", r"\(via[^\n]*"),
                     ("graphics", r"\(gr_(?:line|arc|rect|circle|poly)[^\n]*")):
        a, b = sorted(re.findall(pat, text_a)), sorted(re.findall(pat, text_b))
        if a != b:
            bad += 1
            print("DIFF %s: %d -> %d" % (key, len(a), len(b)))
    print("footprints %d | segments %d | vias %d"
          % (len(fb), len(re.findall(r"\(segment", text_b)), len(re.findall(r"\(via", text_b))))
    print("RESULT:", "identical outside silkscreen" if not bad else "%d difference(s)" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))