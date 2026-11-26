"""Rewrite the DSN's flat clearance so the router searches at the board's real rule.

WHY
---
`ExportSpecctraDSN` writes KiCad's board-level minimum clearance, not the
netclass, and it writes it as a single flat rule:

    (rule (width 200) (clearance 200) (clearance 50 (type smd_smd)))

200 here is 0.2 mm. Our design rule is 0.09 mm (Default/Fine/DDR 0.08-0.09),
because a 0.5 mm BGA field has 0.26 mm between pads and nothing wider can
exist there. At 0.2 mm the router rejects geometry the board actually allows.

Measured on freerouting, this same edit moved escaped pins from 341/1447
(23.6%) to 437/1447 (30.2%) and cut unrouted-at-autoroute-start from 654 to
616 -- i.e. it is worth doing even though it does not by itself make the BGA
escape possible.

The `(clearance 50 (type smd_smd))` sub-rule is left alone; it is a pad-to-pad
relaxation that is already tighter than the global value.
"""
import re
import sys

TARGET_UM = 90


def main(argv):
    src, dst = argv[1], argv[2]
    text = open(src, encoding="utf-8", errors="replace").read()

    n = 0

    def repl(m):
        nonlocal n
        n += 1
        return "(width 200)       (clearance %d)" % TARGET_UM

    out = re.sub(r"\(width 200\)\s+\(clearance 200\)", repl, text)
    # Two sites carry this pattern and BOTH are operative: the board-level
    # (rule ...) inside (structure ...), and the identical rule inside each
    # (class ...) block, which is the per-net rule that routing actually uses.
    if n < 1:
        raise SystemExit("found no flat (clearance 200) rule to tighten")
    print("tightened %d rule site(s)" % n)

    open(dst, "w", encoding="utf-8", newline="\n").write(out)
    print("clearance 200 -> %d um in %d rule(s)" % (TARGET_UM, n))
    print("%s -> %s (%d bytes)" % (src, dst, len(out)))


if __name__ == "__main__":
    main(sys.argv)